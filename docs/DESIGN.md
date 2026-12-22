# Design

## Parts

| Module | Job |
|---|---|
| `cli.py` | Command line |
| `doctor.py` | `--doctor` self-check |
| `paths.py` | Work folders, AutoCAD location, Python compatibility |
| `live_isolated.py` | The session ("seat"), its checks, the tool tiers and the server |
| `live_console.py` | Exports in a separate `accoreconsole.exe` |
| `drafting_slots.py` | Limit on concurrent exports |
| `dashboard.py` | Read-only list of sessions |
| `_upstream/` | Drawing tools from Autocad-MCP 1.8.1 (see its `README.md`) |

`_upstream` is put on `sys.path` inside the server process only. Its modules have generic
names (`server`, `config`), and this keeps them out of `site-packages`.

## One session

One server process owns at most one AutoCAD process.

1. `live_start` checks the inbox name (a plain file name; no paths or links), takes one of
   two machine-wide slots (named mutexes) and copies the file into `jobs/<id>/`.
2. It starts `acad.exe <copy> /nologo /safemode` and finds the document through its file
   moniker in the COM Running Object Table. It never asks COM for "any AutoCAD".
3. Each job on the COM thread is checked before and after it runs: process ID, window
   handle, version 26.x, exactly one open document, full path, and the same COM object as at
   the start.
4. A mismatch closes the session permanently. "AutoCAD is busy" is not a mismatch: it is
   retried for 15 seconds, then only that call is refused.
5. `live_finish` saves, quits AutoCAD and copies the drawing to the outbox. It never
   overwrites. If the copy fails, the result reports `outbox_error` and the drawing remains
   in the job folder.

## Tool tiers

The tiers are explicit lists, and a test holds them to the upstream inventory, so a new
upstream tool is never exposed by accident. `cad_batch` steps are checked against the same
lists before anything runs. `system_set_variable` accepts only known variables that are
stored in the drawing. Tools that read a second drawing accept DXF only, because AutoCAD
would open a DWG as a second document.

## Checkpoints, not transactions

Undo needs the AutoCAD command line, which this server does not drive. Tools that open a
transaction internally therefore get a checkpoint. A failed change stays in the drawing, and
the error names the checkpoint to restore from. Batches always stop at the first error.

## Exports

Advanced exports run in an isolated Core Console on a saved copy. The script is generated
from fixed templates; the only caller text in it is a validated layout name. The copy is
audited first, and each output is checked.

## Reconnect

`live_start` returns a token, and only its hash is stored. If the server dies while AutoCAD
survives, `live_reconnect(job_id, token)` checks the token, process, start time, executable,
command line, slot and document, then issues a new token. After Save As the moniker is gone,
so reconnecting is refused.

## Tests

`tests/` covers the session checks, tiers, slots, reconnect refusals, packaging, `--doctor`
and the server over real MCP stdio. `tests/upstream/` holds upstream tests for the COM
backend (with fakes), path rules and error reporting. None of them needs AutoCAD.
