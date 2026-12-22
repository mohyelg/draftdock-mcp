"""``draftdock-mcp --doctor``: is this PC ready? Read-only except for a probe file.

Never starts AutoCAD, never attaches to a running one and never opens a drawing.
The COM check reads the registry only. Paths under the user profile are printed as
``%USERPROFILE%`` so the report can be pasted into a public issue.
"""

from __future__ import annotations

import json
import os
import platform
import struct
import sys
import uuid
from importlib.metadata import PackageNotFoundError, version

from . import __version__, paths

OK, WARN, FAIL = "ok", "warn", "fail"


def redact(text: object) -> str:
    out = str(text)
    for name in ("LOCALAPPDATA", "APPDATA", "USERPROFILE"):
        value = os.environ.get(name)
        if value:
            for spelling in (value, value.replace("\\", "/"), value.replace("\\", "\\\\")):
                start = out.lower().find(spelling.lower())
                while start >= 0:
                    out = out[:start] + f"%{name}%" + out[start + len(spelling):]
                    start = out.lower().find(spelling.lower(), start + len(name) + 2)
    return out


def check_windows():
    if sys.platform != "win32":
        return FAIL, f"{platform.system()}: this server needs Windows", "Use a Windows PC"
    return OK, f"Windows {platform.version()}", None


def check_python():
    bits = struct.calcsize("P") * 8
    text = f"Python {platform.python_version()} ({bits}-bit)"
    if sys.version_info < (3, 11) or bits != 64:
        return FAIL, text, "Install 64-bit Python 3.11 or newer, or let uv provide it"
    return OK, text, None


def check_packages():
    rows, missing = [], []
    for name in ("pywin32", "psutil", "mcp", "fastmcp", "ezdxf", "pypdf", "Pillow"):
        try:
            rows.append(f"{name} {version(name)}")
        except PackageNotFoundError:
            missing.append(name)
    if missing:
        return FAIL, "missing: " + ", ".join(missing), "Reinstall the package"
    return OK, ", ".join(rows), None


def check_pywin32():
    import pythoncom  # noqa: F401
    import win32com.client  # noqa: F401
    import win32job  # noqa: F401

    return OK, "pythoncom, win32com and win32job load", None


def check_registration():
    import winreg

    try:
        current = winreg.QueryValue(winreg.HKEY_CLASSES_ROOT, r"AutoCAD.Application\CurVer")
        winreg.QueryValue(winreg.HKEY_CLASSES_ROOT, rf"{current}\CLSID")
    except OSError:
        return (
            FAIL,
            "COM class AutoCAD.Application is not registered",
            "Install full AutoCAD (AutoCAD LT is not supported) and start it once",
        )
    if not current.endswith("." + paths.VERSION_PREFIX.rstrip(".")):
        return (
            WARN,
            f"registered default is {current}, not {paths.SUPPORTED_NAME}",
            f"Harmless if the next check finds {paths.SUPPORTED_NAME}: it is started by path",
        )
    return OK, f"AutoCAD.Application -> {current}", None


def check_autocad():
    folder = paths.autocad_folder()
    exe = folder / "acad.exe"
    if not exe.is_file():
        return (
            FAIL,
            f"{paths.SUPPORTED_NAME} not found",
            f"Install {paths.SUPPORTED_NAME}, or set DRAFTDOCK_ACAD_DIR to its folder",
        )
    import win32api

    info = win32api.GetFileVersionInfo(str(exe), "\\")
    high = info["ProductVersionMS"]
    found = f"{high >> 16}.{high & 0xFFFF}"
    if not found.startswith(paths.VERSION_PREFIX):
        return FAIL, f"{exe}: version {found}", f"Only {paths.SUPPORTED_NAME} (26.x) is supported"
    return OK, f"{exe} (version {found})", None


def check_console():
    exe = paths.autocad_folder() / "accoreconsole.exe"
    if not exe.is_file():
        return WARN, "accoreconsole.exe not found", "Exports in --advanced mode will not work"
    return OK, str(exe), None


def check_folders():
    paths.ensure_folders()
    for folder in (paths.INBOX, paths.JOBS, paths.OUTBOX):
        probe = folder / f".doctor-{uuid.uuid4().hex}"
        probe.write_bytes(b"probe")
        probe.unlink()
    return OK, f"{paths.HOME} (inbox, jobs, outbox writable)", None


def check_server():
    """Import the tool catalogue without connecting to anything."""
    os.environ.update(AUTOCAD_MCP_BACKEND="com", CAD_LAUNCH="never", DISCOVERY_MODE="off")
    os.environ.setdefault("LOG_LEVEL", "ERROR")
    from .live_isolated import ADVANCED_LIFECYCLE, LIFECYCLE, allowed_tools

    import server

    known = {t.name for t in server._local_tool_components()}
    missing = allowed_tools(True) - known
    if missing:
        return FAIL, f"{len(missing)} tools missing", "Reinstall the package"
    standard = len(allowed_tools(False)) + len(LIFECYCLE)
    advanced = len(allowed_tools(True)) + len(LIFECYCLE | ADVANCED_LIFECYCLE)
    return OK, f"{standard} tools standard, {advanced} with --advanced", None


CHECKS = (
    ("windows", check_windows),
    ("python", check_python),
    ("packages", check_packages),
    ("pywin32", check_pywin32),
    ("autocad-com-registration", check_registration),
    ("autocad-install", check_autocad),
    ("core-console", check_console),
    ("folders", check_folders),
    ("server", check_server),
)


def run() -> list[dict]:
    rows = []
    for name, check in CHECKS:
        try:
            status, detail, fix = check()
        except Exception as exc:
            status, detail, fix = FAIL, f"{type(exc).__name__}: {exc}", None
        rows.append(
            dict(check=name, status=status, detail=redact(detail), fix=redact(fix) if fix else None)
        )
    return rows


def main(as_json: bool = False) -> int:
    rows = run()
    ready = all(r["status"] != FAIL for r in rows)
    if as_json:
        print(json.dumps(dict(version=__version__, ready=ready, checks=rows), indent=2))
        return 0 if ready else 1
    print(f"draftdock-mcp {__version__} doctor (no AutoCAD started, no drawing opened)")
    for r in rows:
        print(f"[{r['status'].upper():4}] {r['check']}: {r['detail']}")
        if r["fix"]:
            print(f"       -> {r['fix']}")
    print("READY" if ready else "NOT READY: fix the FAIL lines above")
    return 0 if ready else 1
