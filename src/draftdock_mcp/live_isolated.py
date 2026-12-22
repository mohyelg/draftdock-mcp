"""Single-client AutoCAD 2027 stdio host (live-isolated v2). Never attach by ProgID.

One server owns at most one visible AutoCAD process that it launched itself on a
private copy of a trusted inbox drawing or template. Every COM call is checked
against that process, window, apartment, sole document, path, ROT identity and
pinned IUnknown. Lifecycle, tiers and limits are documented in docs/DESIGN.md.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import subprocess
import tempfile
import threading
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

import psutil
import pythoncom
import win32api
import win32com.client
import win32con
import win32event
import win32file
import win32gui
import win32job
import win32process
import win32profile
import win32security

from . import paths
from .paths import INBOX, JOBS, OUTBOX

EXE = paths.autocad_folder() / "acad.exe"
SCHEMA = "live-isolated/2"
SOURCE_RE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_. -]{0,100}\.(dwg|dwt)", re.I)
REF_RE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_. -]{0,100}\.(dwg|dxf|png|jpg|jpeg|tif|tiff|bmp)", re.I)
# Tools that read another drawing by path. Live, a .dwg/.dwt path is opened as a
# second AutoCAD document, which breaks the sole-document pin, so only DXF (read
# by ezdxf, never by AutoCAD) is accepted here.
PATH_READERS = {"drawing_scale_check", "drawing_understand", "drawing_diff",
                "drawing_verify_requirements", "pid_project"}
CHECKPOINT_RE = re.compile(r"checkpoint:([0-9a-f]{32})/(\d{1,4})")
LABEL_RE = re.compile(r"[a-zA-Z0-9_. -]{1,60}")
SAVE_NAME_RE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_. -]{0,80}\.dwg", re.I)
SLOTS = (r"Global\DraftDock_MCP_v1_slot1", r"Global\DraftDock_MCP_v1_slot2")
UNBOUND = JOBS / "_unbound_"  # ALLOWED_PATHS before a seat exists: refuses every path
MK_E_UNAVAILABLE = -2147221021
DWG_HEADERS = {b"AC1015", b"AC1018", b"AC1021", b"AC1024", b"AC1027", b"AC1032"}


def desktop_environment():
    # MCP stdio filters out ProgramData, ProgramFiles, windir and other
    # desktop dependencies. Rebuild the Windows environment for CAD only.
    token = win32security.OpenProcessToken(
        win32api.GetCurrentProcess(), win32con.TOKEN_QUERY | win32con.TOKEN_DUPLICATE
    )
    try:
        return win32profile.CreateEnvironmentBlock(token, False)
    finally:
        token.Close()


def identity(doc):
    return doc._oleobj_.QueryInterface(pythoncom.IID_IUnknown)


def refuse(*args, **kwargs):
    raise RuntimeError("Unavailable in live-isolated mode")


def now():
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def atomic_json(path: Path, data: dict):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    for attempt in range(20):
        try:
            tmp.replace(path)
            return
        except PermissionError:
            if attempt == 19:
                raise
            time.sleep(0.025)


def copy_shared(src: Path, dst: Path, attempts: int = 40):
    """Copy a file AutoCAD may hold open for reading; never follow links."""
    for attempt in range(attempts):
        try:
            with src.open("rb") as a, dst.open("xb") as b:
                shutil.copyfileobj(a, b, 1 << 20)
            return
        except PermissionError:
            dst.unlink(missing_ok=True)
            if attempt == attempts - 1:
                raise
            time.sleep(0.1)


def plain_file(p: Path, parent: Path):
    if (
        parent.resolve() != parent
        or p.resolve(strict=True) != p
        or p.parent != parent
        or p.is_symlink()
        or not p.is_file()
        or p.stat().st_nlink != 1
    ):
        raise ValueError("Unsafe path or link")


BUSY_WAIT_S = 15
BUSY_HRESULTS = {-2147418111, -2147417846}  # RPC_E_CALL_REJECTED, RPC_E_SERVERCALL_RETRYLATER


class Busy(RuntimeError):
    """AutoCAD could not answer yet. The call is refused; the binding is kept."""


def is_busy(exc) -> bool:
    if isinstance(exc, Busy):
        return True
    hresult = getattr(exc, "hresult", None)
    if hresult is None and getattr(exc, "args", None) and isinstance(exc.args[0], int):
        hresult = exc.args[0]
    return hresult in BUSY_HRESULTS


class Owned:
    """A reconnect's handle on the AutoCAD process a previous server launched."""

    def __init__(self, pid: int, create_time: float):
        self.pid, self.create_time, self.returncode = pid, create_time, None
        self._p = psutil.Process(pid)

    def poll(self):
        try:
            if self._p.is_running() and abs(self._p.create_time() - self.create_time) < 0.05:
                return None
        except psutil.Error:
            pass
        self.returncode = self.returncode if self.returncode is not None else 1
        return self.returncode

    def wait(self, timeout=None):
        self.returncode = self._p.wait(timeout) or 0
        return self.returncode


# ── Tool tiers ──────────────────────────────────────────────────────────────
# Explicit catalogues. Never inherit new tools, command dispatchers or nested calls.

BASE_TOOLS = set(
    """
drawing_info drawing_properties_get drawing_properties_set drawing_save document_list
analysis_bounding_box analysis_entity_stats analysis_find_in_region analysis_layer_stats
analysis_list_properties analysis_measure_area analysis_measure_distance analysis_measure_entity
analysis_select_by_layer analysis_select_by_type block_create_from_entities block_define block_explode
block_find_references block_get_attributes block_insert block_list block_set_attributes
boundary_from_entities centre_marks construction_clear construction_xline dimension_aligned
dimension_angular dimension_auto dimension_diameter dimension_linear dimension_radius
dimstyle_create dimstyle_list dimstyle_modify dimstyle_set_current
entity_array_polar entity_array_rectangular entity_batch_create entity_batch_modify entity_change_space
entity_copy entity_create_arc entity_create_block_ref entity_create_circle entity_create_ellipse
entity_create_hatch entity_create_line entity_create_mtext entity_create_point entity_create_polyline
entity_create_rectangle entity_create_revcloud entity_create_spline entity_create_table entity_create_text
entity_create_wipeout entity_delete entity_delete_many entity_edit_geometry entity_edit_text entity_get
entity_get_xdata entity_list entity_mirror entity_modify_where entity_move entity_offset entity_rotate
entity_scale entity_select_smart entity_set_properties entity_set_xdata hatch_add_boundary hatch_edit
hatch_material hatch_set_gradient layer_create layer_delete layer_freeze layer_hide layer_isolate
layer_list layer_lock layer_merge layer_modify layer_rename layer_set_current layer_show
layer_state_delete layer_state_list layer_state_restore layer_state_save layer_thaw layer_unlock
layout_copy layout_create layout_delete layout_list layout_rename layout_set_current leader_create_mleader
linetype_list mleaderstyle_create mleaderstyle_list point_from_snap point_intersection point_tangent
selection_filter selection_get selection_polygon selection_window solid_boolean solid_box solid_cylinder
solid_extrude solid_revolve system_get_variable text_find_replace text_set_background textstyle_create
textstyle_list textstyle_set_current ucs_list view_named_list view_named_restore view_named_save
view_zoom_extents view_zoom_window viewport_create viewport_delete viewport_list viewport_lock viewport_set_scale
""".split()
)

# v2 additions to the default tier: in-drawing work through ActiveX members only,
# plus reads. Files they read or write are confined to the job folder.
ADDED_TOOLS = set(
    """
arch_catalogue_insert arch_catalogue_list arch_dimension_chains arch_grid arch_opening
arch_plan_from_spec arch_room arch_rooms_detect arch_schedule arch_stair arch_symbol arch_wall
balloon_add bom_extract bom_table boundary_trace datum_feature gd_frame cad_batch
drawing_apply_iso_layers drawing_apply_standard drawing_critique drawing_preflight drawing_plan
drawing_purge drawing_refine drawing_settings drawing_template_list drawing_topology_check
drawing_understand drawing_verify_requirements drawing_scale_check validation_check
gear_draw_helical_front_view gear_draw_section_aa gear_draw_spur_front_view
keyway_draw_keyed_bore keyway_draw_section linetype_load
mech_dimension_part mech_hole_pattern mech_part_draw mech_part_from_spec mech_part_inspect
mech_part_revise mech_view_add nest_parts std_feature_draw std_part_insert std_part_list
surface_texture weld_symbol section_line page_setup_apply page_setup_list plot_style_list
pid_equipment_list pid_from_spec pid_graph pid_instrument_index pid_line_draw pid_line_list
pid_symbol_insert pid_symbol_list pid_tag_parse revision_add sheet_frame titleblock_apply
titleblock_apply_iso_a3 template_apply_layers template_list system_about system_capabilities
system_status system_variable_describe system_set_variable system_preferences_get ucs_set
view_screenshot view_zoom_and_screenshot
""".split()
)

# Opt-in only (--advanced): files leave the drawing, foreign content comes in,
# or the document is re-pointed. Every path stays inside this job folder.
ADVANCED_TOOLS = set(
    """
drawing_save_as drawing_export_dxf drawing_export_dwg drawing_export_pdf batch_plot
xref_attach xref_manage image_attach data_extract drawing_finalize drawing_deliver
drawing_diff pipe_takeoff cable_takeoff pid_project
""".split()
)

REFUSED = {
    "system_run_command": "arbitrary command line; only the REGEN shim of the same name is offered",
    "system_run_lisp": "arbitrary AutoLISP",
    "system_launch": "would launch or attach another AutoCAD",
    "drawing_open": "document switching breaks the sole-document pin; use live_start(source=)",
    "drawing_new": "document switching breaks the sole-document pin; use a .dwt source",
    "drawing_close": "document switching breaks the sole-document pin; use live_finish",
    "document_activate": "document switching breaks the sole-document pin",
    "document_close": "document switching breaks the sole-document pin; use live_finish",
    "checkpoint_create": "needs the durable journal; use live_checkpoint",
    "checkpoint_list": "needs the durable journal; use live_checkpoint_list",
    "checkpoint_restore": "opens a second document; use live_start(source='checkpoint:<job>/<n>')",
    "transaction_begin": "UNDO marks go through the command line",
    "transaction_commit": "UNDO marks go through the command line",
    "transaction_rollback": "UNDO goes through the command line",
    "drawing_undo": "UNDO goes through the command line",
    "drawing_redo": "REDO goes through the command line",
    "drawing_audit": "AUDIT goes through the command line; live_export audits in a Core Console",
    "drawing_history": "needs the durable journal (off in live-isolated mode)",
    "entity_trim": "corner operations pick through the command line",
    "entity_extend": "corner operations pick through the command line",
    "entity_fillet": "corner operations pick through the command line",
    "entity_chamfer": "corner operations pick through the command line",
    "system_preferences_set": "changes the user's AutoCAD profile (global)",
    "user_pick_point": "interactive input needs window focus",
    "user_select": "interactive input needs window focus",
    "system_prompt_message": "interactive prompt needs window focus",
    "drawing_template_save": "SaveAs to a template re-points the document; use live_export",
    "ucs_restore": "WORLD restore goes through the command line",
}

TOOLS = BASE_TOOLS | ADDED_TOOLS  # the default tier
LIFECYCLE = {
    "live_start",
    "live_reconnect",
    "live_status",
    "live_finish",
    "live_sources",
    "live_checkpoint",
    "live_checkpoint_list",
    "system_run_command",
}
ADVANCED_LIFECYCLE = {"live_export", "live_stage_reference"}
NO_SEAT = {"live_start", "live_reconnect", "live_sources"}


def allowed_tools(advanced: bool) -> set[str]:
    return TOOLS | (ADVANCED_TOOLS if advanced else set())


def tier_of(name: str) -> str:
    if name in BASE_TOOLS:
        return "default (v1)"
    if name in ADDED_TOOLS:
        return "default (v2)"
    if name in ADVANCED_TOOLS:
        return "advanced"
    return "refused"


def refusal_message(name: str, advanced: bool) -> str:
    if name in ADVANCED_TOOLS | ADVANCED_LIFECYCLE and not advanced:
        return f"{name} needs the opt-in advanced tier (--advanced)"
    reason = REFUSED.get(name)
    return f"{name} is unavailable in live-isolated mode" + (f": {reason}" if reason else "")


def check_batch_args(args: dict, advanced: bool) -> bool:
    """Validate cad_batch steps against this tier; force stop-on-error. True = mutating."""
    steps = args.get("steps")
    if not isinstance(steps, list) or not steps:
        raise ValueError("cad_batch needs a non-empty steps list")
    allowed = allowed_tools(advanced)
    for step in steps:
        tool = step.get("tool") if isinstance(step, dict) else None
        if tool not in allowed or tool == "cad_batch":
            raise RuntimeError(f"cad_batch step refused: {refusal_message(str(tool), advanced)}")
    # Live rollback needs UNDO through the command line. Run stop-on-error and take
    # a checkpoint first, so a failed batch can be restored into a new seat.
    if args.get("on_error", "auto") in ("auto", "rollback"):
        args["on_error"] = "stop"
    return not args.get("dry_run")


def second_document_paths(value) -> list[str]:
    """Every .dwg/.dwt string inside a tool's arguments."""
    if isinstance(value, str):
        return [value] if value.lower().rstrip(". ").endswith((".dwg", ".dwt")) else []
    if isinstance(value, dict):
        return [p for v in value.values() for p in second_document_paths(v)]
    if isinstance(value, list):
        return [p for v in value for p in second_document_paths(v)]
    return []


def settable(name) -> bool:
    """Only catalogued, writable, drawing-saved system variables: no registry or session state."""
    from engineering.standards.sysvars import SYSVAR_CATALOG

    var = SYSVAR_CATALOG.get(str(name).upper())
    return var is not None and var.saved_in == "drawing" and not var.read_only


# ── Slots ───────────────────────────────────────────────────────────────────


def acquire_slot():
    """One of two machine-wide visible live slots. Windows frees it if we die."""
    for number, name in enumerate(SLOTS, 1):
        handle = win32event.CreateMutex(None, False, name)
        if win32event.WaitForSingleObject(handle, 0) in (
            win32event.WAIT_OBJECT_0,
            win32event.WAIT_ABANDONED,
        ):
            return number, handle
        handle.Close()
    raise RuntimeError("Both live slots are busy. Finish another live session first")


# ── The seat ────────────────────────────────────────────────────────────────


class Seat:
    def __init__(self, filename=None, label="live", advanced=False):
        if filename is not None:
            self.check_source(filename)
        if not LABEL_RE.fullmatch(label):
            raise ValueError("Invalid public agent label")
        self.default_source = filename
        self.placeholder = None
        self.label = label
        self.advanced = bool(advanced)
        self.folder = JOBS / uuid.uuid4().hex
        self.path = self.folder / (self.folder.name + ".dwg")
        self.source = INBOX / filename if filename else None
        self.source_kind = None
        self.proc = self.lock = self.owner = self.app = self.doc = self.hwnd = self.thread = None
        self.slot = self.slot_handle = None
        self.started = self.lost = self.finished = False
        self.operation = "live_start"
        self.mutex = threading.RLock()
        self.status = "starting"
        self.stopped = threading.Event()
        self.checkpoints, self.outputs = [], []
        self.reconnects = self.operations = 0
        self.last_error = None
        self.saved = None
        self.started_at = None
        self.launch_path = None
        self.token_hash = None
        self.detachable = None
        self.rot_revoked = False
        self.tx = None

    # -- validation -------------------------------------------------------
    @staticmethod
    def check_source(name: str):
        if CHECKPOINT_RE.fullmatch(name):
            return
        if not SOURCE_RE.fullmatch(name) or paths.is_reserved(name):
            raise ValueError("Expected a plain inbox .dwg/.dwt name or checkpoint:<job>/<n>")

    # -- public projection --------------------------------------------------
    def monitor(self, status=None):
        with self.mutex:
            if status:
                self.status = status
            running = self.proc is not None and self.proc.poll() is None
            if self.proc is not None and not running and not self.finished:
                self.lost = True
                self.status = "failed"
            data = dict(
                schema=SCHEMA,
                job_id=self.folder.name,
                mode="live-isolated",
                agent_id=self.label,
                client_name="DraftDock MCP",
                input_path=str(self.source) if self.source else None,
                source_kind=self.source_kind,
                output_path=str(self.path),
                preview_path=None,
                worker_pid=self.proc.pid if running else None,
                server_pid=os.getpid(),
                hwnd=self.hwnd,
                slot=self.slot,
                tier="advanced" if self.advanced else "default",
                tools_available=len(allowed_tools(self.advanced))
                + len(LIFECYCLE)
                + (len(ADVANCED_LIFECYCLE) if self.advanced else 0),
                operation=self.operation,
                operations=self.operations,
                last_error=self.last_error,
                saved=self.saved,
                checkpoints=len(self.checkpoints),
                last_checkpoint=self.checkpoints[-1]["path"] if self.checkpoints else None,
                outputs=[o["path"] for o in self.outputs][-20:],
                reconnects=self.reconnects,
                detachable=self.detachable,
                started_at=self.started_at,
                status=self.status,
                updated_at=now(),
            )
            if self.folder.exists():
                atomic_json(self.folder / "monitor.json", data)
            return data

    def private(self):
        """session.json: what a secure reconnect needs. Holds a token hash, never a token."""
        with self.mutex:
            atomic_json(
                self.folder / "session.json",
                dict(
                    schema=SCHEMA,
                    job_id=self.folder.name,
                    token_sha256=self.token_hash,
                    acad_pid=self.proc.pid if self.proc else None,
                    acad_create_time=getattr(self.proc, "create_time", None),
                    hwnd=self.hwnd,
                    launch_path=str(self.launch_path) if self.launch_path else None,
                    path=str(self.path),
                    source=str(self.source) if self.source else None,
                    source_kind=self.source_kind,
                    label=self.label,
                    checkpoints=self.checkpoints,
                    outputs=self.outputs,
                    reconnects=self.reconnects,
                    started_at=self.started_at,
                    rot_revoked=self.rot_revoked,
                    detachable=self.detachable,
                ),
            )

    def heartbeat(self):
        while not self.stopped.wait(2):
            try:
                self.monitor()
            except Exception:
                pass

    def issue_token(self) -> str:
        token = secrets.token_urlsafe(32)
        self.token_hash = hashlib.sha256(token.encode()).hexdigest()
        self.private()
        return token

    # -- sources ------------------------------------------------------------
    def resolve_source(self, name: str):
        self.check_source(name)
        m = CHECKPOINT_RE.fullmatch(name)
        if m:
            job, n = m.group(1), int(m.group(2))
            p = JOBS / job / "checkpoints" / f"cp-{n:03d}.dwg"
            plain_file(p, JOBS / job / "checkpoints")
            return p, "checkpoint"
        p = INBOX / name
        plain_file(p, INBOX)
        if any(p.with_suffix(s).exists() for s in (".dwl", ".dwl2")):
            raise ValueError("Source has an AutoCAD lock")
        return p, p.suffix.lower()[1:]

    def snapshot(self, name: str):
        src, kind = self.resolve_source(name)
        self.source, self.source_kind = src, kind
        # A drawing is held exclusively for the whole session (one live editor per
        # source). Templates and checkpoints are shared and held only while copied.
        share = 0 if kind == "dwg" else win32file.FILE_SHARE_READ
        try:
            handle = win32file.CreateFile(
                str(src), win32file.GENERIC_READ, share, None, win32file.OPEN_EXISTING, 0, None
            )
        except win32file.error as exc:
            raise RuntimeError("Source busy or unreadable") from exc
        try:
            size = win32file.GetFileSize(handle)
            if not 1024 <= size <= 512 * 1024**2:
                raise ValueError("Invalid DWG size")
            with self.path.open("xb") as out:
                while size:
                    _, chunk = win32file.ReadFile(handle, min(size, 1024**2))
                    if not chunk:
                        raise OSError("Short DWG read")
                    size -= out.write(chunk)
        except Exception:
            handle.Close()
            raise
        if kind == "dwg":
            self.lock = handle
        else:
            handle.Close()
        with self.path.open("rb") as f:
            header = f.read(6)
        # Inbox drawings and templates are AC1032. A checkpoint is our own save, written
        # in whatever format the AutoCAD profile saves (often AC1024 in safe mode).
        if header != b"AC1032" and not (kind == "checkpoint" and header in DWG_HEADERS):
            raise ValueError("Expected a trusted AC1032 drawing or template")

    def rot(self, path=None):
        # GetObject on the ROT itself cannot launch a file or a COM server.
        obj = pythoncom.GetRunningObjectTable().GetObject(
            pythoncom.CreateFileMoniker(str(path or self.path))
        )
        return win32com.client.dynamic.Dispatch(obj.QueryInterface(pythoncom.IID_IDispatch))

    def rot_matches(self, doc):
        try:
            return identity(self.rot()) == identity(doc)
        except pythoncom.com_error as exc:
            # AutoCAD revokes its file moniker on SaveAs and registers none for the new
            # name. After our own verified Save As, "nothing registered under our path"
            # is accepted; anything registered there must still be our document.
            if self.rot_revoked and exc.hresult == MK_E_UNAVAILABLE:
                return True
            raise

    def verify(self, app, doc):
        if (
            not self.proc
            or self.proc.poll() is not None
            or self.thread != threading.current_thread()
        ):
            raise RuntimeError("Process or STA lost")
        h = int(app.HWND)
        if (
            not h
            or (self.hwnd is not None and h != self.hwnd)
            or not win32gui.IsWindowVisible(h)
            or win32process.GetWindowThreadProcessId(h)[1] != self.proc.pid
            or not str(app.Version).startswith(paths.VERSION_PREFIX)
            or not app.Visible
        ):
            raise RuntimeError("Wrong AutoCAD process, window or version")
        if (
            int(app.Documents.Count) != 1
            or identity(app.ActiveDocument) != identity(doc)
            or not self.rot_matches(doc)
            or int(doc.Application.HWND) != h
            or Path(str(doc.FullName)) != self.path
            or self.path.resolve(strict=True) != self.path
            or self.path.stat().st_nlink != 1
            or doc.ReadOnly
        ):
            raise RuntimeError("Lost or ambiguous DWG binding")
        if not app.GetAcadState().IsQuiescent or int(doc.GetVariable("CMDACTIVE")):
            raise Busy("AutoCAD busy")
        return h

    def _bind(self, deadline_s=100):
        deadline = time.monotonic() + deadline_s
        while self.proc.poll() is None:
            try:
                doc = self.rot()
                app = doc.Application
                h = self.verify(app, doc)
                return app, doc, h
            except Exception as exc:
                # A starting AutoCAD rejects calls (busy) for a long time on a loaded
                # machine; that proves nothing either way, so it may wait longer.
                limit = deadline + (140 if is_busy(exc) else 0)
                if time.monotonic() > limit:
                    raise RuntimeError(f"No verified binding: {exc}") from exc
                time.sleep(0.4)
        raise RuntimeError("Owned process exited at startup")

    def _own_folder(self):
        tmp = self.folder / "tmp"
        tmp.mkdir(exist_ok=True)
        tempfile.tempdir = str(tmp)
        os.environ["TEMP"] = os.environ["TMP"] = str(tmp)
        os.environ["ACADMCP_STATE_DIR"] = str(self.folder / "state")
        import config

        config.settings.allowed_paths[:] = [self.folder]
        self.owner = win32file.CreateFile(
            str(self.folder / "owner.lock"),
            win32file.GENERIC_WRITE,
            0,
            None,
            win32file.OPEN_ALWAYS,
            0,
            None,
        )

    # -- lifecycle (all on the STA thread) ---------------------------------
    def start(self, source=None):
        if self.started:
            raise RuntimeError("Single-use seat, start a new client")
        name = source or self.default_source
        if not name:
            raise ValueError("Name a source: live_sources lists the inbox drawings and templates")
        self.check_source(name)
        if not EXE.is_file():
            raise RuntimeError(
                f"{paths.SUPPORTED_NAME} was not found. Run draftdock-mcp --doctor"
            )
        self.started = True
        self.thread = threading.current_thread()
        if JOBS.resolve() != JOBS:
            raise ValueError("Invalid jobs root")
        self.folder.mkdir()
        try:
            self._own_folder()
            self.slot, self.slot_handle = acquire_slot()
            self.snapshot(name)
            si = subprocess.STARTUPINFO()
            si.dwFlags = subprocess.STARTF_USESHOWWINDOW
            si.wShowWindow = 4  # SW_SHOWNOACTIVATE
            self.launch_path = self.path
            launch = dict(
                cwd=self.folder,
                env=desktop_environment(),
                startupinfo=si,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            argv = [str(EXE), str(self.path), "/nologo", "/safemode"]
            try:
                # Outside the client's kill-on-close job when that job allows breakaway
                # (Node/libuv clients do), so a server restart leaves a reconnectable
                # seat. The MCP Python SDK's job does not: AutoCAD stays in it.
                self.proc = subprocess.Popen(
                    argv, creationflags=subprocess.CREATE_BREAKAWAY_FROM_JOB, **launch
                )
            except OSError:
                self.proc = subprocess.Popen(argv, **launch)
            self.detachable = not win32job.IsProcessInJob(int(self.proc._handle), None)
            ps = psutil.Process(self.proc.pid)
            if Path(ps.exe()) != EXE:
                raise RuntimeError("Unexpected AutoCAD binary")
            self.proc.create_time = ps.create_time()
            self.started_at = now()
            self.monitor()
            threading.Thread(target=self.heartbeat, daemon=True).start()
            self.app, self.doc, self.hwnd = self._bind()
            self.operation = "idle"
            self.saved = bool(self.doc.Saved)
            token = self.issue_token()
            return dict(self.monitor("running"), reconnect_token=token)
        except Exception:
            self.lost = True
            self.monitor("failed")
            raise

    def reconnect(self, job_id: str, token: str):
        """Re-own a seat whose previous server is gone and whose AutoCAD still runs."""
        if self.started:
            raise RuntimeError("Single-use seat, start a new client")
        if not re.fullmatch(r"[0-9a-f]{32}", job_id) or not isinstance(token, str):
            raise ValueError("Invalid job id or token")
        folder = JOBS / job_id
        if folder.resolve() != folder or not (folder / "session.json").is_file():
            raise ValueError("Unknown live job")
        self.started = True
        self.thread = threading.current_thread()
        old = json.loads((folder / "session.json").read_text(encoding="utf-8"))
        given = hashlib.sha256(token.encode()).hexdigest()
        if not old.get("token_sha256") or not hmac.compare_digest(given, old["token_sha256"]):
            raise PermissionError("Reconnect token refused")
        if old.get("rot_revoked"):
            raise RuntimeError("Reconnect is unavailable after Save As: no ROT moniker to verify")
        status = json.loads((folder / "monitor.json").read_text(encoding="utf-8")).get("status")
        if status not in ("running", "detached"):
            raise RuntimeError(f"Seat is {status}; only a detached seat can be reconnected")
        self.placeholder = self.folder
        self.folder = folder
        self.path = Path(old["path"])
        self.launch_path = Path(old["launch_path"])
        if self.path.parent.resolve() != folder and self.path.parent.parent != folder:
            raise ValueError("Recorded path left the job folder")
        try:
            self._own_folder()  # fails while the previous server still holds owner.lock
        except win32file.error as exc:
            self.folder = self.placeholder
            raise RuntimeError("Seat still owned by a running server") from exc
        try:
            proc = Owned(int(old["acad_pid"]), float(old["acad_create_time"]))
            ps = proc._p
            if (
                proc.poll() is not None
                or Path(ps.exe()) != EXE
                or str(self.launch_path) not in ps.cmdline()
            ):
                raise RuntimeError("Recorded AutoCAD process is gone or not ours")
            self.proc, self.hwnd = proc, int(old["hwnd"])
            self.label = old["label"]
            self.source = Path(old["source"]) if old.get("source") else None
            self.source_kind = old.get("source_kind")
            self.checkpoints, self.outputs = old.get("checkpoints", []), old.get("outputs", [])
            self.reconnects = int(old.get("reconnects", 0)) + 1
            self.started_at = old.get("started_at")
            self.detachable = old.get("detachable")
            self.rot_revoked = bool(old.get("rot_revoked"))
            self.slot, self.slot_handle = acquire_slot()
            if self.source_kind == "dwg" and self.source and self.source.exists():
                try:
                    self.lock = win32file.CreateFile(
                        str(self.source), win32file.GENERIC_READ, 0, None,
                        win32file.OPEN_EXISTING, 0, None,
                    )
                except win32file.error as exc:
                    raise RuntimeError("Source drawing is busy elsewhere") from exc
            self.app, self.doc, self.hwnd = self._bind(deadline_s=5)
            threading.Thread(target=self.heartbeat, daemon=True).start()
            self.operation = "idle"
            token = self.issue_token()  # the old token stops working here
            return dict(self.monitor("running"), reconnect_token=token)
        except Exception:
            # Leave the seat as it was for a later, valid attempt: never touch AutoCAD
            # and never write the other job's monitor from this failed server.
            self.release()
            self.folder = self.placeholder
            self.doc = None
            self.lost = True
            raise

    def guard(self):
        if self.doc is None or self.lost or self.finished:
            raise RuntimeError("No verified binding. Use live_start once per server")
        deadline = time.monotonic() + BUSY_WAIT_S
        while True:
            try:
                self.verify(self.app, self.doc)
                return self.app
            except Exception as exc:
                if is_busy(exc):
                    # Busy does not contradict ownership: nothing is verified, so this
                    # call is refused, but the seat stays bound for the next one.
                    if time.monotonic() > deadline:
                        raise Busy(f"AutoCAD stayed busy for {BUSY_WAIT_S}s; retry later") from exc
                    pythoncom.PumpWaitingMessages()
                    time.sleep(0.25)
                    continue
                self.lost = True
                self.monitor("failed")
                if self.proc is not None and self.proc.poll() is not None:
                    self.release_slot()  # the window is gone, so its visible slot is free
                raise RuntimeError(f"Binding lost, reconnect disabled: {exc}") from exc

    def save_here(self):
        # AutoCAD can report Saved=False for a moment after Save (seen right after a
        # raster image_attach), so poll briefly and re-save at most twice. A save
        # that never confirms still fails closed.
        for _attempt in range(3):
            self.guard()
            self.doc.Save()
            deadline = time.monotonic() + 3.0
            while True:
                self.guard()
                self.saved = bool(self.doc.Saved)
                if self.saved or time.monotonic() > deadline:
                    break
                time.sleep(0.25)
            if self.saved:
                return
        raise RuntimeError("Save unconfirmed")

    def checkpoint(self, label=None):
        if label is not None and not LABEL_RE.fullmatch(label):
            raise ValueError("Invalid checkpoint label")
        self.save_here()
        folder = self.folder / "checkpoints"
        folder.mkdir(exist_ok=True)
        n = max([0] + [int(p.stem[3:]) for p in folder.glob("cp-*.dwg")]) + 1
        target = folder / f"cp-{n:03d}.dwg"
        copy_shared(self.path, target)
        header = target.read_bytes()[:6]
        if header not in DWG_HEADERS:
            target.unlink()
            raise RuntimeError(f"Checkpoint copy is not a DWG ({header!r})")
        row = dict(
            n=n,
            label=label,
            path=str(target),
            sha256=sha256(target),
            header=header.decode(),
            at=now(),
            restore=f"checkpoint:{self.folder.name}/{n}",
        )
        with self.mutex:
            self.checkpoints.append(row)
        self.private()
        self.monitor()
        return row

    def save_as(self, path):
        """Safe Save As: a new .dwg inside this job folder, then re-pin and re-verify."""
        target = Path(path)
        if not target.is_absolute():
            target = self.folder / "saves" / target
        target = target.resolve()
        if target.parent not in (self.folder, self.folder / "saves") or not SAVE_NAME_RE.fullmatch(
            target.name
        ):
            raise ValueError("Save As target must be a plain .dwg name inside this job folder")
        target.parent.mkdir(exist_ok=True)
        if target.exists() or target == self.path:
            raise FileExistsError("Save As never overwrites")
        self.guard()
        before = identity(self.doc)
        self.doc.SaveAs(str(target), 64)  # ac2018_dwg, AC1032
        with self.mutex:
            self.path = target
            self.rot_revoked = True
        if identity(self.app.ActiveDocument) != before:
            self.lost = True
            raise RuntimeError("Save As changed the active document")
        try:
            self.verify(self.app, self.doc)
        except Exception as exc:
            self.lost = True
            self.monitor("failed")
            raise RuntimeError(f"Save As left an unverifiable binding: {exc}") from exc
        self.saved = bool(self.doc.Saved)
        self.outputs.append(dict(kind="save_as", path=str(target), at=now()))
        self.private()
        self.monitor()
        return {"ok": True, "path": str(target), "format": "dwg", "rebound": True}

    def export_prepare(self):
        self.save_here()
        n = sum(1 for o in self.outputs if o["kind"] == "export_run") + 1
        out = self.folder / "exports" / f"x{n:03d}"
        out.mkdir(parents=True)
        snap = out / "snapshot.dwg"
        copy_shared(self.path, snap)
        layouts = [str(self.doc.Layouts.Item(i).Name) for i in range(int(self.doc.Layouts.Count))]
        self.outputs.append(dict(kind="export_run", path=str(out), at=now()))
        return out, snap, layouts

    def stage_reference(self, filename):
        if not REF_RE.fullmatch(filename) or paths.is_reserved(filename):
            raise ValueError("Expected a plain inbox .dwg or image name")
        src = INBOX / filename
        plain_file(src, INBOX)
        refs = self.folder / "refs"
        refs.mkdir(exist_ok=True)
        target = refs / filename
        if target.exists():
            return {"ok": True, "path": str(target), "staged": False}
        copy_shared(src, target)
        if target.suffix.lower() == ".dwg" and target.read_bytes()[:6] != b"AC1032":
            target.unlink()
            raise ValueError("Expected an AC1032 reference drawing")
        self.outputs.append(dict(kind="reference", path=str(target), at=now()))
        self.private()
        return {"ok": True, "path": str(target), "staged": True, "sha256": sha256(target)}

    def finish(self):
        self.save_here()
        self.finished = True
        try:
            self.app.Quit()
            self.proc.wait(timeout=25)
            if self.proc.returncode:
                raise RuntimeError("Unexpected exit code")
        except Exception:
            self.monitor("failed")
            raise
        self.release()
        delivered, problem = self.deliver()
        return dict(self.monitor("succeeded"), outbox_path=delivered, outbox_error=problem)

    def deliver(self):
        """Copy the saved, closed drawing to the outbox. Never overwrites; never fails finish."""
        stem = self.source.stem if self.source_kind != "checkpoint" and self.source else self.label
        target = OUTBOX / f"{stem}-{self.folder.name[:8]}.dwg"
        try:
            OUTBOX.mkdir(parents=True, exist_ok=True)
            copy_shared(self.path, target)
        except OSError as exc:
            return None, f"{type(exc).__name__}: the drawing is still at {self.path}"
        with self.mutex:
            self.outputs.append(dict(kind="outbox", path=str(target), at=now()))
        return str(target), None

    def release(self):
        self.stopped.set()
        for attr in ("lock", "owner"):
            handle = getattr(self, attr)
            if handle:
                handle.Close()
                setattr(self, attr, None)
        self.release_slot()
        self.doc = self.app = None

    def release_slot(self):
        if self.slot_handle is not None:
            try:
                win32event.ReleaseMutex(self.slot_handle)
            except Exception:
                pass
            self.slot_handle.Close()
            self.slot_handle = None


def sources():
    """Inbox drawings and templates a live_start could use, read-only."""
    rows = []
    for p in sorted(INBOX.iterdir()):
        if not SOURCE_RE.fullmatch(p.name) or p.is_symlink() or not p.is_file():
            continue
        try:
            with p.open("rb") as f:
                header = f.read(6).decode("ascii", "replace")
        except OSError:
            header = None
        locked = any(p.with_suffix(s).exists() for s in (".dwl", ".dwl2"))
        if not locked:
            try:
                win32file.CreateFile(
                    str(p), win32file.GENERIC_READ, win32file.FILE_SHARE_READ, None,
                    win32file.OPEN_EXISTING, 0, None,
                ).Close()
            except win32file.error:
                locked = True
        rows.append(
            dict(
                name=p.name,
                kind=p.suffix.lower()[1:],
                bytes=p.stat().st_size,
                header=header,
                usable=header == "AC1032" and not locked,
                locked=locked,
            )
        )
    return rows


# ── Server ──────────────────────────────────────────────────────────────────


def build(seat):
    os.environ.update(
        AUTOCAD_MCP_BACKEND="com",
        CAD_LAUNCH="never",
        DISCOVERY_MODE="off",
        ALLOWED_PATHS=str(UNBOUND),
        JOURNAL_DURABLE="off",
        ACADMCP_STATE_DIR=str(seat.folder / "state"),
        COM_CALL_TIMEOUT="150",
        DANGEROUS_COMMANDS_ENABLED="false",
        ACCORECONSOLE_PATH="off",
    )
    from fastmcp import FastMCP
    from fastmcp.server.lifespan import lifespan
    from fastmcp.server.middleware import Middleware

    import server
    from backends import com_backend as com

    from . import live_console

    # Process-local only. Even a dropped proxy cannot enter upstream attachment code.
    com._acad_app = seat.guard
    com._vl_application = refuse
    original_doc = com._acad_doc

    def pinned():
        doc = original_doc()
        if identity(doc) != identity(seat.doc):
            seat.lost = True
            raise RuntimeError("Unexpected document")
        return seat.doc

    com._acad_doc = pinned
    allowed = allowed_tools(seat.advanced)

    def in_job(path, suffixes):
        p = Path(path).resolve()
        if not p.is_relative_to(seat.folder) or p.suffix.lower() not in suffixes:
            raise ValueError(f"Path must be a {'/'.join(suffixes)} file inside this job folder")
        return p

    async def console_export(pdf=(), dxf=None, dwg=None):
        """Save, snapshot and run one isolated Core Console pass; verify every output."""
        from pypdf import PdfReader

        out, snap, layouts = await backend.lifecycle(seat.export_prepare)
        names = {n.lower(): n for n in layouts}
        plan = {"pdf": [], "dxf": None, "dwg": None}
        for layout in pdf:
            real = names.get((layout or "Model").lower())
            if real is None or not live_console.SAFE_NAME.fullmatch(real):
                raise ValueError(f"Unknown or unsupported layout name: {layout!r}")
            plan["pdf"].append((real, out / f"{real}.pdf"))
        if dxf:
            plan["dxf"] = out / "export.dxf"
        if dwg:
            plan["dwg"] = (dwg, out / f"export-{dwg}.dwg")
        record = await asyncio.to_thread(
            live_console.run, out, snap, "export", live_console.export_script(plan), 240,
            desktop_environment(),
        )
        files = []
        for layout, path in plan["pdf"]:
            pages = len(PdfReader(path).pages)
            if pages != 1:
                raise RuntimeError(f"{path.name}: expected one page, got {pages}")
            files.append(dict(kind="pdf", layout=layout, path=str(path), pages=pages,
                              bytes=path.stat().st_size, sha256=sha256(path)))
        if plan["dxf"]:
            import ezdxf

            doc = ezdxf.readfile(plan["dxf"])
            files.append(dict(kind="dxf", path=str(plan["dxf"]), dxfversion=doc.dxfversion,
                              entities=len(doc.modelspace()), sha256=sha256(plan["dxf"])))
        if plan["dwg"]:
            version, path = plan["dwg"]
            head = path.read_bytes()[:6]
            if head != live_console.HEADERS[version]:
                raise RuntimeError(f"{path.name}: header {head!r}")
            files.append(dict(kind="dwg", version=version, path=str(path),
                              header=head.decode(), sha256=sha256(path)))
        with seat.mutex:
            seat.outputs.extend(dict(kind=f["kind"], path=f["path"], at=now()) for f in files)
        seat.private()
        seat.monitor()
        return dict(ok=True, route="isolated_core_console", folder=str(out),
                    snapshot_sha256=sha256(snap), audit_errors=record["audit_errors"],
                    console_seconds=round(record["end"] - record["start"], 2), files=files)

    class Backend(com.ComBackend):
        system_launch = system_run_command = system_run_lisp = _safe_send_command = refuse
        drawing_open = drawing_new = drawing_close = document_close = document_activate = refuse
        drawing_template_save = drawing_audit = ucs_restore = refuse
        drawing_undo = drawing_redo = refuse

        # Composite tools (arch_plan_from_spec, pid_from_spec, mech_part_revise, ...)
        # open a transaction internally. Live UNDO needs the command line, so a
        # transaction here is a checkpoint: begin saves a restorable copy, commit is
        # a no-op and rollback refuses loudly, naming the checkpoint to restore from.
        # The public transaction_* tools stay refused: nothing here is atomic.
        async def transaction_begin(self):
            if seat.tx is not None:
                return {"ok": False, "error": "A transaction is already active"}
            row = await self.lifecycle(lambda: seat.checkpoint("transaction"))
            seat.tx = row
            return {"ok": True, "mode": "live_checkpoint", "atomic": False,
                    "checkpoint": row["restore"]}

        async def transaction_commit(self):
            seat.tx = None
            return {"ok": True, "message": "Committed (checkpoint-backed, not atomic)"}

        async def transaction_rollback(self):
            row, seat.tx = seat.tx, None
            where = row["restore"] if row else "the last checkpoint"
            raise RuntimeError(
                "Live-isolated mode cannot roll back in place: changes made since the "
                f"transaction began remain in this drawing. Restore with live_start("
                f"source='{where}') in a new client, or repair and continue."
            )

        async def drawing_save(self, path=None, overwrite_source=False):
            if path is not None or overwrite_source:
                refuse()
            result = await super().drawing_save()
            seat.saved = True
            return result

        async def drawing_save_as(self, path, fmt="dwg"):
            if not seat.advanced or str(fmt).lower() != "dwg":
                refuse()
            def job():
                result = seat.save_as(path)
                self._rekey_bound_sync(seat.doc)  # upstream's bound-document record follows
                return result

            return await self.lifecycle(job)

        async def drawing_export_pdf(self, path, layout=None):
            if not seat.advanced:
                refuse()
            target = in_job(path, (".pdf",))
            result = await console_export(pdf=[layout or "Model"])
            made = Path(result["files"][0]["path"])
            if target != made:
                shutil.copyfile(made, target)
            return dict(ok=True, path=str(target), layout=result["files"][0]["layout"],
                        bytes=target.stat().st_size, pages=1, route=result["route"])

        async def drawing_export_dwg(self, path, version="R2018"):
            if not seat.advanced:
                refuse()
            target = in_job(path, (".dwg",))
            key = str(version).upper().removeprefix("R")
            if key not in live_console.DWG_VERSIONS:
                raise ValueError(f"version must be one of R{sorted(live_console.DWG_VERSIONS)}")
            result = await console_export(dwg=key)
            made = Path(result["files"][0]["path"])
            if target.exists():
                raise FileExistsError("Export never overwrites")
            shutil.copyfile(made, target)
            return dict(ok=True, path=str(target), version=version,
                        bytes=target.stat().st_size, route=result["route"], backend="com")

        async def system_set_variable(self, name, value):
            if not settable(name):
                raise RuntimeError(
                    "Only catalogued drawing-saved system variables can be set in "
                    "live-isolated mode (no registry or session-wide changes)"
                )
            return await super().system_set_variable(name, value)

        async def _run(self, func, *args, **kwargs):
            def checked():
                seat.guard()
                result = func(*args, **kwargs)
                seat.guard()
                return result

            return await super()._run(checked)

        async def lifecycle(self, fn):
            return await super()._run(fn)

    backend = Backend()
    gate = asyncio.Lock()

    @lifespan
    async def lifespan_live(mcp):
        await backend.connect()
        try:
            yield {"backend": backend}
        finally:
            if seat.started and seat.folder.exists() and not seat.finished:
                seat.monitor("failed" if seat.lost else "detached")
            backend._executor.submit(seat.release)
            await backend.disconnect()

    def refusal(name):
        return refusal_message(name, seat.advanced)

    def check_batch(args):
        return check_batch_args(args, seat.advanced)

    class Guard(Middleware):
        async def on_call_tool(self, context, call_next):
            name = context.message.name
            async with gate:
                if name in NO_SEAT:
                    return await call_next(context)
                if name not in allowed | LIFECYCLE | (ADVANCED_LIFECYCLE if seat.advanced else set()):
                    raise RuntimeError(refusal(name))
                if name in PATH_READERS and second_document_paths(context.message.arguments or {}):
                    raise RuntimeError(
                        f"{name}: a .dwg/.dwt path would open a second AutoCAD document in this "
                        "seat. Pass a DXF (live_export writes one) instead."
                    )
                await backend._run(lambda: None)
                if name == "cad_batch":
                    args = context.message.arguments or {}
                    if check_batch(args):
                        await backend.lifecycle(lambda: seat.checkpoint("before cad_batch"))
                    context.message.arguments = args
                seat.operation = name
                seat.operations += 1
                seat.monitor()
                try:
                    result = await call_next(context)
                    if not seat.finished:
                        await backend._run(lambda: None)
                    return result
                except Exception as exc:
                    seat.last_error = type(exc).__name__
                    raise
                finally:
                    if not seat.finished:
                        seat.operation = "idle"
                        seat.monitor()

    mcp = FastMCP(
        "DraftDock MCP",
        lifespan=lifespan_live,
        instructions=(
            "Call live_sources, then live_start(source) once. Work only on this private copy. "
            "live_checkpoint saves restorable copies. live_finish saves and quits. "
            "No arbitrary commands, Lisp or paths outside the job folder."
        ),
    )
    mcp.add_middleware(Guard())
    catalog = {t.name: t for t in server._local_tool_components()}
    for name in sorted(allowed):
        if name != "system_run_command":
            mcp.add_tool(catalog[name])

    @mcp.tool
    async def live_sources() -> list:
        """List inbox drawings (.dwg) and templates (.dwt) that live_start can open."""
        return sources()

    @mcp.tool
    async def live_start(source: str | None = None) -> dict:
        """Launch a new visible AutoCAD 2027 on a private copy of an inbox .dwg/.dwt or a
        checkpoint ('checkpoint:<job_id>/<n>'). Returns the job, paths and a reconnect token."""
        return await backend.lifecycle(lambda: seat.start(source))

    @mcp.tool
    async def live_reconnect(job_id: str, token: str) -> dict:
        """Re-own a detached seat (its previous server ended, its AutoCAD still runs) with
        the token live_start or the last reconnect returned. Issues a new token."""
        return await backend.lifecycle(lambda: seat.reconnect(job_id, token))

    @mcp.tool
    async def live_status() -> dict:
        """Verify and report this session's PID, window, slot, paths and heartbeat."""
        return seat.monitor()

    @mcp.tool
    async def live_checkpoint(label: str | None = None) -> dict:
        """Save the drawing and keep a restorable copy under the job's checkpoints folder."""
        return await backend.lifecycle(lambda: seat.checkpoint(label))

    @mcp.tool
    async def live_checkpoint_list() -> list:
        """Checkpoints of this seat with sha256 and the live_start source that restores each."""
        return list(seat.checkpoints)

    @mcp.tool
    async def live_finish() -> dict:
        """Save the private drawing, quit its AutoCAD, release the input and copy the result
        to the outbox folder (outbox_path)."""
        return await backend.lifecycle(seat.finish)

    @mcp.tool
    async def system_run_command(command: str) -> dict:
        """Only REGEN is accepted. Uses the pinned document's ActiveX Regen method."""
        if command.upper() not in ("REGEN", "_.REGEN"):
            refuse()
        await backend._run(lambda: pinned().Regen(1))
        return {"ok": True, "command": "REGEN"}

    if seat.advanced:

        @mcp.tool
        async def live_export(
            pdf_layouts: list[str] | None = None, dxf: bool = True, dwg_version: str | None = None
        ) -> dict:
            """Save, then plot layouts to PDF (ISO A3, fit), write DXF and/or a DWG version
            (2000-2018) in a fresh isolated Core Console that also audits the reopened copy."""
            if dwg_version is not None and dwg_version not in live_console.DWG_VERSIONS:
                raise ValueError(f"dwg_version must be one of {sorted(live_console.DWG_VERSIONS)}")
            return await console_export(pdf=pdf_layouts or [], dxf=dxf, dwg=dwg_version)

        @mcp.tool
        async def live_stage_reference(filename: str) -> dict:
            """Copy a trusted inbox .dwg or image into this job's refs folder for xref_attach
            or image_attach, which only accept paths inside the job folder."""
            return seat.stage_reference(filename)

    return mcp
