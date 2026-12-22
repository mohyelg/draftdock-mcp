"""Isolated AutoCAD 2027 Core Console runs for live-isolated exports.

Every script is generated here from fixed templates. Caller text never reaches a
script except layout names and output stems that passed ``SAFE_NAME`` and were
checked against the drawing. Each run uses a fresh ``/isolate`` profile inside
its own folder, a kill-on-close job object, TEMP pointed at the folder and one
background drafting slot from ``drafting_slots``. Nothing touches the user's
AutoCAD profile or any live seat.
"""

from __future__ import annotations

import os
import re
import stat
import subprocess
import threading
import time
import uuid
from pathlib import Path

import psutil
import win32job

from . import paths
from .drafting_slots import drafting_slot

CONSOLE = paths.autocad_folder() / "accoreconsole.exe"
SAFE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 _-]{0,63}")
DWG_VERSIONS = {v: v for v in ("2000", "2004", "2007", "2010", "2013", "2018")}
HEADERS = {
    "2000": b"AC1015", "2004": b"AC1018", "2007": b"AC1021",
    "2010": b"AC1024", "2013": b"AC1027", "2018": b"AC1032",
}


def _clean(folder: Path, profile: Path) -> None:
    if (
        profile.parent != folder
        or not profile.name.startswith("profile_")
        or profile.is_symlink()
        or paths.is_junction(profile)
    ):
        raise ValueError("Unexpected profile path")

    def retry(func, path, exc):
        entry = Path(path)
        if not isinstance(exc, PermissionError) or entry.is_symlink():
            raise exc
        entry.chmod(stat.S_IWRITE)
        func(path)

    paths.rmtree(profile, onexc=retry)


def run(
    folder: Path, source: Path, phase: str, commands: str, timeout: float = 240, env=None
) -> dict:
    """One Core Console pass over ``source`` with an audit first. Raises on any failure."""
    if not re.fullmatch(r"[a-z0-9_]{1,24}", phase):
        raise ValueError("bad phase")
    folder = folder.resolve()
    script = folder / f"{phase}.scr"
    script.write_text(
        "FILEDIA\n0\nCMDDIA\n0\nAUDIT\nN\n" + commands + "\nQUIT\nY\n", encoding="ascii"
    )
    profile = folder / f"profile_{phase}"
    profile.mkdir(exist_ok=True)
    args = [
        str(CONSOLE),
        "/isolate",
        "Live" + uuid.uuid4().hex[:12] + phase,
        str(profile),
        "/i",
        str(source),
        "/s",
        str(script),
        "/l",
        "en-US",
    ]
    record = dict(phase=phase, start=time.time(), peak_rss=0)
    log = folder / f"{phase}.log"
    stop = threading.Event()
    deadline = time.monotonic() + timeout
    with drafting_slot(stop):
        group = win32job.CreateJobObject(None, "LiveConsole" + uuid.uuid4().hex)
        cls = win32job.JobObjectExtendedLimitInformation
        limits = win32job.QueryInformationJobObject(group, cls)
        limits["BasicLimitInformation"]["LimitFlags"] |= win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        win32job.SetInformationJobObject(group, cls, limits)
        try:
            with log.open("wb") as stream:
                proc = subprocess.Popen(
                    args,
                    cwd=folder,
                    stdin=subprocess.DEVNULL,
                    stdout=stream,
                    stderr=subprocess.STDOUT,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                    env=dict(env or os.environ, TEMP=str(folder), TMP=str(folder)),
                )
                record["pid"] = proc.pid
                try:
                    win32job.AssignProcessToJobObject(group, int(proc._handle))
                    ps = psutil.Process(proc.pid)
                    while proc.poll() is None:
                        if time.monotonic() > deadline:
                            raise TimeoutError(f"Core Console {phase} exceeded {timeout}s")
                        try:
                            mem = ps.memory_info()
                            record["peak_rss"] = max(
                                record["peak_rss"], getattr(mem, "peak_wset", mem.rss)
                            )
                        except psutil.NoSuchProcess:
                            break
                        time.sleep(0.1)
                finally:
                    if proc.poll() is None:
                        proc.kill()
                    record.update(exit_code=proc.wait(), end=time.time())
        finally:
            group.Close()
            _clean(folder, profile)
    text = log.read_bytes().decode("utf-16le", "replace").replace("\r", "")
    log.write_text(text, encoding="utf-8")
    if record["exit_code"] or "Unknown command" in text:
        raise RuntimeError(f"Core Console {phase} failed (exit {record['exit_code']}), see {log}")
    found = re.search(r"Total errors found\s+(\d+)\s+fixed\s+(\d+)", text)
    record["audit_errors"] = int(found.group(1)) if found else None
    if record["audit_errors"] != 0:
        raise RuntimeError(f"Core Console {phase} audit not clean, see {log}")
    return record


def plot_block(layout: str, pdf: Path) -> str:
    """-PLOT with detailed configuration: DWG To PDF, ISO A3 landscape, fit, centred."""
    if not SAFE_NAME.fullmatch(layout) or any(c in str(pdf) for c in "\r\n;"):
        raise ValueError("unsafe plot argument")
    paper = "ISO A3 (420.00 x 297.00 MM)"
    if layout.lower() == "model":
        # Plot the extents of model space.
        answers = ["-PLOT", "Y", "Model", "DWG To PDF.pc3", paper, "M", "L", "N", "E", "F",
                   "C", "N", ".", "Y", "A", str(pdf), "N", "Y"]
    else:
        # Paper layout: area Layout, fit, offset 0,0 (no Center option here), no style table, lineweights,
        # do not scale lineweights, paper space not first, do not hide.
        answers = ["-PLOT", "Y", layout, "DWG To PDF.pc3", paper, "M", "L", "N", "L", "F",
                   "0,0", "N", ".", "Y", "N", "N", "N", str(pdf), "N", "Y"]
    return "\n".join(answers)


def export_script(outputs: dict) -> str:
    """outputs: {"pdf": [(layout, path)], "dxf": path|None, "dwg": (version, path)|None}."""
    parts = ["TILEMODE\n1"]
    for layout, pdf in outputs.get("pdf", []):
        parts.append(plot_block(layout, pdf))
    if outputs.get("dxf"):
        parts.append(f"DXFOUT\n{outputs['dxf']}\nV\n2018\n16")
    if outputs.get("dwg"):
        version, path = outputs["dwg"]
        parts.append(f"SAVEAS\n{DWG_VERSIONS[version]}\n{path}")
    return "\n".join(parts)
