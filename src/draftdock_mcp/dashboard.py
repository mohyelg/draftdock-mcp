"""Read-only view of jobs/*/monitor.json for live sessions.

Never touches COM or AutoCAD. Liveness is a PID check plus the monitor age, so a
crashed server's stale metadata is shown as stale instead of running.

    draftdock-mcp --dashboard            table of live sessions
    draftdock-mcp --dashboard --json     same rows as JSON
    draftdock-mcp --dashboard --all      include finished sessions
"""

import json
import time
from datetime import datetime

import psutil

from .paths import JOBS
FIELDS = ("job_id", "agent_id", "status", "slot", "tier", "operation", "operations",
          "checkpoints", "reconnects", "worker_pid", "server_pid", "updated_at")


def cad_alive(folder, pid):
    """True only for the same acad.exe: a reused PID or a bare pid_exists is not enough."""
    if not pid:
        return False
    try:
        proc = psutil.Process(pid)
        if proc.name().lower() != "acad.exe":
            return False
        session = json.loads((folder / "session.json").read_text(encoding="utf-8"))
    except (psutil.Error, OSError, ValueError):
        return False
    recorded = session.get("acad_create_time")
    return recorded is not None and abs(proc.create_time() - float(recorded)) < 1.0


def rows(include_all=False):
    out = []
    for path in sorted(JOBS.glob("*/monitor.json")):
        try:
            m = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if m.get("mode") != "live-isolated":
            continue
        age = time.time() - datetime.fromisoformat(m["updated_at"].replace("Z", "+00:00")).timestamp()
        server = bool(m.get("server_pid")) and psutil.pid_exists(m["server_pid"])
        cad = cad_alive(path.parent, m.get("worker_pid"))
        live = m.get("status") in ("starting", "running")
        effective = m.get("status")
        if live and (not server or age > 10):
            effective = "stale" if not cad else "orphaned (reconnectable if detached)"
        if effective == "detached":
            effective = "detached, reconnectable" if cad else "detached, AutoCAD gone"
        if not include_all and not cad and effective not in ("starting", "running"):
            continue
        row = {k: m.get(k) for k in FIELDS}
        row.update(effective=effective, age_s=round(age, 1), server_alive=server, cad_alive=cad,
                   outputs=len(m.get("outputs") or []))
        out.append(row)
    return out


def show(as_json=False, include_all=False):
    data = rows(include_all)
    if as_json:
        print(json.dumps(data, indent=2))
        return
    cols = ("job_id", "agent_id", "effective", "slot", "tier", "operation", "checkpoints",
            "outputs", "reconnects", "age_s")
    print("  ".join(c[:12].ljust(12) for c in cols))
    for r in data:
        print("  ".join(str(r[c])[:12].ljust(12) for c in cols))
