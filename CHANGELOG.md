# Changelog

## 0.1.0 (beta) - 2026-12-22

First public version, developed under the working name "AutoCAD Live" and derived from Autocad-MCP 1.8.1.

- Isolated live sessions: up to two visible AutoCAD 2027 windows per PC, each on a private
  copy of a drawing from the inbox.
- Standard tier (223 tools) and opt-in `--advanced` tier (240 tools).
- Checkpoints, token-protected reconnect, exports through an isolated Core Console.
- Installable package with the `draftdock-mcp` command, `--doctor` and `--dashboard`.
- Work folders under `%LOCALAPPDATA%\draftdock-mcp`; AutoCAD is located via the registry.
- `live_finish` copies the finished drawing to the outbox.
- Runs on Python 3.11 to 3.13.
