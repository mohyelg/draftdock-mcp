"""Where AutoCAD is installed and where this server may write.

Work folders live under ``%LOCALAPPDATA%\\draftdock-mcp`` unless
``DRAFTDOCK_HOME`` names another folder:

* ``inbox``  - drawings the user chose to share with the agent (never modified)
* ``jobs``   - one folder per session: private copy, checkpoints, exports
* ``outbox`` - the finished drawing of every session that ended with live_finish
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path, PureWindowsPath

SUPPORTED_RELEASE = "R26.0"  # AutoCAD 2027, the only release this server was run on
SUPPORTED_NAME = "AutoCAD 2027"
VERSION_PREFIX = "26."


def home() -> Path:
    configured = os.environ.get("DRAFTDOCK_HOME", "").strip()
    if configured:
        root = Path(os.path.expandvars(configured)).expanduser()
        if not root.is_absolute():
            raise ValueError("DRAFTDOCK_HOME must be an absolute path")
    else:
        base = os.environ.get("LOCALAPPDATA")
        root = (Path(base) if base else Path.home() / ".local" / "share") / "draftdock-mcp"
    return Path(os.path.realpath(root))


HOME = home()
INBOX, JOBS, OUTBOX = HOME / "inbox", HOME / "jobs", HOME / "outbox"


def ensure_folders() -> None:
    for folder in (INBOX, JOBS, OUTBOX):
        folder.mkdir(parents=True, exist_ok=True)


def registry_locations() -> list[Path]:
    """``AcadLocation`` of every installed product of the supported release."""
    try:
        import winreg
    except ImportError:
        return []
    found = []
    key = rf"SOFTWARE\Autodesk\AutoCAD\{SUPPORTED_RELEASE}"
    access = winreg.KEY_READ | winreg.KEY_WOW64_64KEY
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key, 0, access) as release:
            for i in range(winreg.QueryInfoKey(release)[0]):
                try:
                    with winreg.OpenKey(release, winreg.EnumKey(release, i), 0, access) as product:
                        found.append(Path(winreg.QueryValueEx(product, "AcadLocation")[0]))
                except OSError:
                    continue
    except OSError:
        pass
    return found


def autocad_folder() -> Path:
    """Install folder: ``DRAFTDOCK_ACAD_DIR``, then the registry, then the default."""
    configured = os.environ.get("DRAFTDOCK_ACAD_DIR", "").strip()
    if configured:
        return Path(configured)
    for folder in registry_locations():
        if (folder / "acad.exe").is_file():
            return folder
    return Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Autodesk" / SUPPORTED_NAME


# Python 3.11 / 3.12 stand-ins for os.path.isreserved (3.13), Path.is_junction (3.12)
# and shutil.rmtree(onexc=) (3.12).


def is_reserved(name: str) -> bool:
    check = getattr(os.path, "isreserved", None)
    return check(name) if check else PureWindowsPath(name).is_reserved()


def is_junction(path: Path) -> bool:
    if hasattr(path, "is_junction"):
        return path.is_junction()
    try:
        return os.lstat(path).st_reparse_tag == 0xA0000003  # IO_REPARSE_TAG_MOUNT_POINT
    except (OSError, AttributeError):
        return False


def rmtree(path: Path, onexc) -> None:
    import sys

    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=onexc)
    else:
        shutil.rmtree(path, onerror=lambda func, name, info: onexc(func, name, info[1]))
