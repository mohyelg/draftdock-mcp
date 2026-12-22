"""Packaging, doctor, CLI, outbox and repository-hygiene checks. No AutoCAD needed."""

import asyncio
import re
import subprocess
import sys
from pathlib import Path

import pytest

from draftdock_mcp import __version__, cli, doctor, paths

REPO = Path(__file__).resolve().parents[1]
PACKAGE = Path(cli.__file__).resolve().parent
windows = pytest.mark.skipif(sys.platform != "win32", reason="needs Windows")


def test_home_honours_the_override(monkeypatch, tmp_path):
    monkeypatch.setenv("DRAFTDOCK_HOME", str(tmp_path))
    assert paths.home() == tmp_path.resolve()
    monkeypatch.setenv("DRAFTDOCK_HOME", "relative")
    with pytest.raises(ValueError):
        paths.home()
    monkeypatch.delenv("DRAFTDOCK_HOME")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert paths.home() == tmp_path.resolve() / "draftdock-mcp"


def test_acad_folder_override(monkeypatch, tmp_path):
    monkeypatch.setenv("DRAFTDOCK_ACAD_DIR", str(tmp_path))
    assert paths.autocad_folder() == tmp_path


def test_help_and_version_run_as_a_command():
    done = subprocess.run(
        [sys.executable, "-m", "draftdock_mcp", "--version"], capture_output=True, text=True
    )
    assert done.returncode == 0 and __version__ in done.stdout


def test_doctor_redacts_the_profile(monkeypatch):
    monkeypatch.setenv("USERPROFILE", r"C:\Users\Someone")
    monkeypatch.setenv("LOCALAPPDATA", r"C:\Users\Someone\AppData\Local")
    text = doctor.redact(r"c:\users\someone\AppData\Local\x and C:/Users/Someone/y")
    assert "omeone" not in text and "%LOCALAPPDATA%" in text and "%USERPROFILE%" in text


def test_doctor_reports_a_missing_autocad(monkeypatch, tmp_path):
    monkeypatch.setenv("DRAFTDOCK_ACAD_DIR", str(tmp_path))
    status, detail, fix = doctor.check_autocad()
    assert status == doctor.FAIL and "not found" in detail and "DRAFTDOCK_ACAD_DIR" in fix


def test_doctor_turns_a_crash_into_a_failed_row(monkeypatch):
    def broken():
        raise OSError("nope")

    monkeypatch.setattr(doctor, "CHECKS", (("broken", broken),))
    assert doctor.run()[0]["status"] == doctor.FAIL
    assert doctor.main(as_json=True) == 1


@windows
def test_doctor_never_touches_autocad(monkeypatch):
    import win32com.client

    def forbidden(*args, **kwargs):
        raise AssertionError("doctor must not connect to AutoCAD")

    for name in ("Dispatch", "DispatchEx", "GetActiveObject", "GetObject"):
        monkeypatch.setattr(win32com.client, name, forbidden)
    rows = {r["check"]: r for r in doctor.run()}
    for name in ("windows", "python", "packages", "pywin32", "folders", "server"):
        assert rows[name]["status"] == doctor.OK, rows[name]


@windows
def test_the_suite_cannot_reach_a_running_autocad():
    import pythoncom
    import win32com.client

    for connect in (win32com.client.GetActiveObject, win32com.client.Dispatch,
                    pythoncom.GetActiveObject):
        with pytest.raises(pythoncom.com_error, match="blocked in tests"):
            connect("AutoCAD.Application")


@windows
def test_start_without_autocad_leaves_nothing_behind(monkeypatch, tmp_path):
    from draftdock_mcp import live_isolated as live

    monkeypatch.setattr(live, "EXE", tmp_path / "acad.exe")
    seat = live.Seat(None, "t")
    with pytest.raises(RuntimeError, match="--doctor"):
        seat.start("plan.dwg")
    assert not seat.folder.exists() and not seat.started


@windows
def test_deliver_copies_once_and_never_overwrites():
    from draftdock_mcp import live_isolated as live

    seat = live.Seat(None, "t")
    seat.folder.mkdir()
    seat.path.write_bytes(b"AC1032 synthetic")
    seat.source, seat.source_kind = live.INBOX / "plan.dwg", "dwg"
    path, problem = seat.deliver()
    assert problem is None and Path(path).name == f"plan-{seat.folder.name[:8]}.dwg"
    assert Path(path).read_bytes() == b"AC1032 synthetic"
    seat.path.write_bytes(b"changed")
    path_again, problem = seat.deliver()
    assert path_again is None and "FileExistsError" in problem
    assert Path(path).read_bytes() == b"AC1032 synthetic"


@windows
@pytest.mark.parametrize("advanced, expected", [(False, 223), (True, 240)])
def test_stdio_server_advertises_its_tier(advanced, expected):
    """The installed command over real MCP stdio: listing tools must not start AutoCAD."""
    from fastmcp import Client
    from fastmcp.client.transports import StdioTransport

    args = ["-m", "draftdock_mcp"] + (["--advanced"] if advanced else [])

    async def scenario():
        import os

        async with Client(StdioTransport(sys.executable, args, env=dict(os.environ))) as client:
            names = {t.name for t in await client.list_tools()}
            sources = await client.call_tool("live_sources", {})
            return names, sources

    names, sources = asyncio.run(scenario())
    assert len(names) == expected
    assert "system_run_lisp" not in names and "drawing_open" not in names
    assert ("live_export" in names) is advanced
    assert not sources.is_error


def test_no_autodesk_or_drawing_files_in_the_package():
    allowed = {".py", ".json", ".md", ".dxf", ""}
    found = [
        p for p in PACKAGE.rglob("*") if p.is_file() and "__pycache__" not in p.parts
    ]
    assert not [p.name for p in found if p.suffix.lower() not in allowed]
    assert {p.parent.name for p in found if p.suffix == ".dxf"} <= {"templates"}


def test_no_personal_paths_in_the_repository():
    if not (REPO / "pyproject.toml").is_file():
        pytest.skip("not a source checkout")
    pattern = re.compile(r"[a-z]:[\\/]+users[\\/]+(?!someone|<|%|you\b|public\b|runner~)", re.I)
    hits = []
    for p in REPO.rglob("*"):
        skip = {".git", ".venv", "__pycache__", "dist", "build"} & set(p.parts)
        if skip or p.suffix not in {".py", ".md", ".toml", ".json", ".yml", ".dxf"}:
            continue
        hits += [f"{p.name}" for line in p.read_text("utf-8", "replace").splitlines()
                 if pattern.search(line)]
    assert not hits
