"""Machine-wide limit on concurrent Core Console exports (named Windows mutexes).

Windows releases ownership when a worker dies.
"""

import os
from contextlib import contextmanager

import win32event

LIMIT = int(os.environ.get("DRAFTDOCK_CONSOLE_LIMIT", "2"))
if LIMIT not in (2, 3):
    raise ValueError("DRAFTDOCK_CONSOLE_LIMIT must be 2 or 3")


@contextmanager
def drafting_slot(stop):
    # A worker thread owns exactly one slot. The gate serializes count + reserve.
    # Windows mutexes are reentrant, so never nest this context on one thread.
    names = [r"Global\DraftDock_MCP_console_v1_" + s for s in ("gate", "1", "2", "3")]
    gate, *slots = [win32event.CreateMutex(None, False, name) for name in names]
    held = None

    def acquire(handle):
        return win32event.WaitForSingleObject(handle, 0) in (
            win32event.WAIT_OBJECT_0,
            win32event.WAIT_ABANDONED,
        )

    try:
        while held is None:
            if stop.is_set():
                raise InterruptedError("Cancelled while waiting for a drafting slot")
            if acquire(gate):
                available = []
                try:
                    for slot in slots:
                        if acquire(slot):
                            available.append(slot)
                    if len(slots) - len(available) < LIMIT:
                        held = available.pop(0)
                finally:
                    for slot in available:
                        win32event.ReleaseMutex(slot)
                    win32event.ReleaseMutex(gate)
            if held is None:
                stop.wait(0.1)
        yield
    finally:
        if held is not None:
            win32event.ReleaseMutex(held)
        for mutex in [gate, *slots]:
            mutex.Close()
