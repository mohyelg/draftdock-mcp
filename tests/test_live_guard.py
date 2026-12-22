"""Offline negative controls for the same guard used by the live STDIO tests."""

import json
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

pytest.importorskip("pythoncom")

from draftdock_mcp import live_isolated as live  # noqa: E402


class Ownership(unittest.TestCase):
    def setUp(self):
        self.pid = self.enterContext(
            patch.object(live.win32process, "GetWindowThreadProcessId", return_value=(1, 2))
        )
        self.enterContext(patch.object(live.win32gui, "IsWindowVisible", return_value=True))
        self.enterContext(patch.object(live, "identity", side_effect=id))
        self.focus = self.enterContext(
            patch.object(live.win32gui, "GetForegroundWindow", return_value=3)
        )
        self.enterContext(
            patch.object(live.win32com.client, "GetActiveObject", side_effect=AssertionError)
        )
        self.s = s = live.Seat("synthetic.dwg", "test")
        # A private file: installers may hard-link package files, which the guard refuses.
        s.path = live.JOBS / f"guard-{live.uuid.uuid4().hex}.dwg"
        s.path.write_bytes(b"synthetic")
        self.addCleanup(s.path.unlink, missing_ok=True)
        s.thread = threading.current_thread()
        s.monitor = Mock()
        s.proc = SimpleNamespace(pid=2, poll=lambda: None)
        s.hwnd = 3
        s.app = SimpleNamespace(
            HWND=3,
            Visible=True,
            Version="26.0",
            Documents=SimpleNamespace(Count=1),
            GetAcadState=lambda: SimpleNamespace(IsQuiescent=True),
        )
        s.app.ActiveDocument = s.doc = SimpleNamespace(
            Application=s.app, FullName=str(s.path), ReadOnly=False, GetVariable=lambda n: 0
        )
        s.rot = Mock(return_value=s.doc)
        self.assertIs(s.guard(), s.app)

    def rejected(self):
        with self.assertRaises(RuntimeError):
            self.s.guard()
        self.assertTrue(self.s.lost)
        with self.assertRaisesRegex(RuntimeError, "No verified binding"):
            self.s.guard()

    def test_foreground_is_irrelevant(self):
        for h in (3, 4, 0, 3):
            self.focus.return_value = h
            self.assertIs(self.s.guard(), self.s.app)
        self.focus.assert_not_called()

    def test_wrong_pid(self):
        self.pid.return_value = (1, 42)
        self.rejected()

    def test_window_replaced(self):
        self.s.app.HWND = 4
        self.rejected()

    def test_other_document(self):
        self.s.app.ActiveDocument = object()
        self.rejected()

    def test_ambiguous(self):
        self.s.app.Documents.Count = 2
        self.rejected()

    def test_rot_rebound(self):
        self.s.rot.return_value = object()
        self.rejected()

    def test_reconnect(self):
        self.s.thread = threading.Thread()
        self.rejected()

    def test_readonly(self):
        self.s.doc.ReadOnly = True
        self.rejected()

    def test_new_path(self):
        self.s.doc.FullName = "other.dwg"
        self.rejected()

    def test_commands_active_is_busy_not_loss(self):
        self.s.doc.GetVariable = lambda n: 1
        with patch.object(live, "BUSY_WAIT_S", 0.3):
            with self.assertRaises(live.Busy):
                self.s.guard()
        self.assertFalse(self.s.lost)
        self.s.doc.GetVariable = lambda n: 0
        self.assertIs(self.s.guard(), self.s.app)

    def test_rejected_call_is_busy(self):
        busy = live.pythoncom.com_error(-2147418111, "rejected", None, None)
        self.s.rot.side_effect = busy
        with patch.object(live, "BUSY_WAIT_S", 0.3):
            with self.assertRaises(live.Busy):
                self.s.guard()
        self.assertFalse(self.s.lost)

    def test_path_escape(self):
        for name in ("../escape.dwg", "C:/test.dwg", "bad.dwg:stream", "CON.dwg"):
            with self.assertRaises(ValueError):
                live.Seat(name, "test")

    def test_rot_revoked_only_after_save_as(self):
        gone = live.pythoncom.com_error(live.MK_E_UNAVAILABLE, "unavailable", None, None)
        self.s.rot.side_effect = gone
        self.rejected()
        self.setUp()
        self.s.rot.side_effect = gone
        self.s.rot_revoked = True
        self.assertIs(self.s.guard(), self.s.app)
        self.s.rot.side_effect = None
        self.s.rot.return_value = object()  # someone else registered our path
        self.rejected()

    def test_save_as_stays_in_job(self):
        self.s.folder = live.JOBS / "unit_fake_job"
        for target in ("C:/elsewhere/x.dwg", "../../x.dwg", "x.dxf", "sub/../../../x.dwg", "a/b/x.dwg"):
            with self.assertRaises((ValueError, FileExistsError)):
                self.s.save_as(target)

    def test_sources(self):
        for ok in ("plan.dwg", "tpl.dwt", "checkpoint:" + "a" * 32 + "/3"):
            live.Seat.check_source(ok)
        for bad in ("../x.dwg", "x.dxf", "checkpoint:abc/1", "checkpoint:" + "a" * 32 + "/../1"):
            with self.assertRaises(ValueError):
                live.Seat.check_source(bad)


class Tiers(unittest.TestCase):
    def test_partition_matches_inventory(self):
        names = set(json.loads((Path(__file__).with_name("inventory.json")).read_text())["names"])
        parts = [live.BASE_TOOLS, live.ADDED_TOOLS, live.ADVANCED_TOOLS, set(live.REFUSED)]
        self.assertEqual(set().union(*parts), names)
        self.assertEqual(sum(map(len, parts)), len(names))
        self.assertEqual(len(live.BASE_TOOLS), 135)

    def test_escape_and_switching_never_allowed(self):
        for name in ("system_run_lisp", "system_launch", "drawing_open", "document_activate",
                     "transaction_rollback", "entity_trim", "system_preferences_set", "user_select"):
            self.assertNotIn(name, live.allowed_tools(True))
        self.assertTrue(live.ADVANCED_TOOLS.isdisjoint(live.allowed_tools(False)))

    def test_batch_steps(self):
        args = {"steps": [{"tool": "entity_create_line", "args": {}}]}
        self.assertTrue(live.check_batch_args(args, False))
        self.assertEqual(args["on_error"], "stop")
        for tool in ("system_run_command", "system_run_lisp", "cad_batch", "live_finish",
                     "drawing_export_pdf", None):
            with self.assertRaises(RuntimeError):
                live.check_batch_args({"steps": [{"tool": tool}]}, False)
        self.assertTrue(live.check_batch_args({"steps": [{"tool": "drawing_export_pdf"}]}, True))
        with self.assertRaises(ValueError):
            live.check_batch_args({"steps": []}, True)

    def test_sysvars(self):
        self.assertTrue(live.settable("LTSCALE"))
        for name in ("OSMODE", "FILEDIA", "BACKGROUNDPLOT", "CMDACTIVE", "UNKNOWNVAR"):
            self.assertFalse(live.settable(name))


class Slots(unittest.TestCase):
    def test_two_slots_then_refusal(self):
        names = tuple(rf"Local\AutoCAD_MCP_Live_test_{live.uuid.uuid4().hex}_{i}" for i in (1, 2))
        results = []

        def worker(stop):
            try:
                held = live.acquire_slot()
                results.append(held[0])
                stop.wait(5)
            except RuntimeError as exc:
                results.append(str(exc))

        with patch.object(live, "SLOTS", names):
            stops = [threading.Event() for _ in range(3)]
            threads = [threading.Thread(target=worker, args=(e,)) for e in stops]
            for t in threads:
                t.start()
                live.time.sleep(0.2)
            for e in stops:
                e.set()
            for t in threads:
                t.join()
        self.assertEqual(sorted(r for r in results if isinstance(r, int)), [1, 2])
        self.assertTrue(any("busy" in str(r) for r in results))


class Reconnect(unittest.TestCase):
    def setUp(self):
        self.tmp = live.JOBS / ("unit_" + live.uuid.uuid4().hex)
        self.job = live.uuid.uuid4().hex
        self.folder = live.JOBS / self.job
        self.folder.mkdir()
        token = "secret-token"
        live.atomic_json(self.folder / "session.json", dict(
            token_sha256=live.hashlib.sha256(token.encode()).hexdigest(),
            path=str(self.folder / "x.dwg"), launch_path=str(self.folder / "x.dwg"),
            acad_pid=999999, acad_create_time=0, hwnd=1, label="t"))
        live.atomic_json(self.folder / "monitor.json", {"status": "detached"})
        self.token = token

    def tearDown(self):
        live.shutil.rmtree(self.folder)
        live.tempfile.tempdir = None

    def test_wrong_token(self):
        with self.assertRaises(PermissionError):
            live.Seat(None, "t").reconnect(self.job, "nope")

    def test_finished_seat(self):
        live.atomic_json(self.folder / "monitor.json", {"status": "succeeded"})
        with self.assertRaises(RuntimeError):
            live.Seat(None, "t").reconnect(self.job, self.token)

    def test_after_save_as(self):
        data = json.loads((self.folder / "session.json").read_text())
        live.atomic_json(self.folder / "session.json", dict(data, rot_revoked=True))
        with self.assertRaisesRegex(RuntimeError, "Save As"):
            live.Seat(None, "t").reconnect(self.job, self.token)

    def test_dead_process_never_attaches(self):
        seat = live.Seat(None, "t")
        with self.assertRaises(Exception):
            seat.reconnect(self.job, self.token)
        self.assertIsNone(seat.doc)
        self.assertFalse((seat.folder / "monitor.tmp").exists())

    def test_bad_ids(self):
        for job in ("../x", "A" * 32, ""):
            with self.assertRaises(ValueError):
                live.Seat(None, "t").reconnect(job, self.token)


if __name__ == "__main__":
    unittest.main()
