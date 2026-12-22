# Installation instructions for an AI assistant

You are an AI agent and a user asked you to install this MCP server. Follow the steps in
order. Commands are for PowerShell on Windows.

**Rules**

- Tell the user what you are about to do before each step that changes something.
- Ask before installing software and before editing any configuration file.
- Back up a configuration file before you edit it, and merge: never replace the whole file.
- Do not open, move or copy the user's drawings. The user decides what goes in the inbox.
- Do not enable advanced mode unless the user asks for it after reading step 6.
- If a step fails, stop and show the user the message. Do not work around a failed check.

## 1. Check Windows

```powershell
[System.Environment]::OSVersion.VersionString
```

It must be Windows. macOS, Linux and WSL are not supported: stop there.

## 2. Check AutoCAD

```powershell
(Get-ItemProperty 'Registry::HKEY_CLASSES_ROOT\AutoCAD.Application\CurVer' -ErrorAction SilentlyContinue).'(default)'
Get-ChildItem 'HKLM:\SOFTWARE\Autodesk\AutoCAD\R26.0' -ErrorAction SilentlyContinue |
  ForEach-Object { (Get-ItemProperty $_.PSPath).AcadLocation }
```

- The first command should print `AutoCAD.Application.26`.
- The second should print the AutoCAD 2027 folder.
- Only **AutoCAD 2027** (version 26.x) is supported. AutoCAD LT and other releases are not.
  If it is missing, stop and tell the user.
- AutoCAD must have been started by hand at least once, so that licensing and first-run
  dialogs are done.

## 3. Check Python or uv

```powershell
uv --version
py -3 --version
```

- If `uv` works, use it. It downloads a suitable Python by itself.
- Otherwise 64-bit Python **3.11 or newer** works with `pip`.
- If neither is present, ask the user, then install uv:
  `winget install --id astral-sh.uv -e`, and open a new terminal.
- Git is needed for the `git+https` address: check `git --version`.

## 4. Install the package

With uv (recommended):

```powershell
uv tool install git+https://github.com/mohyelg/draftdock-mcp
```

With pip, in its own environment:

```powershell
py -3 -m venv "$env:LOCALAPPDATA\draftdock-mcp\venv"
& "$env:LOCALAPPDATA\draftdock-mcp\venv\Scripts\pip.exe" install git+https://github.com/mohyelg/draftdock-mcp
```

Find the full path of the command. The configuration needs it:

```powershell
Join-Path (uv tool dir --bin) 'draftdock-mcp.exe'                       # uv
"$env:LOCALAPPDATA\draftdock-mcp\venv\Scripts\draftdock-mcp.exe"     # pip
```

Below, this path is written as `FULL_PATH`. In JSON, double every backslash.

## 5. Run the self-check

```powershell
& 'FULL_PATH' --doctor
```

It does not start AutoCAD or open a drawing. It creates the work folders. Continue only if
the last line is `READY`; each `FAIL` line has a suggested fix under it.

## 6. Choose the mode with the user

| | Standard (default) | Advanced (`--advanced`) |
|---|---|---|
| Draw, edit, measure, annotate, check | yes | yes |
| PDF, DXF and DWG export, plotting | no | yes |
| Save As, XREF and image attach | no | yes |
| Arbitrary commands or AutoLISP | no | no |

Explain the risk in plain words: in advanced mode the agent can bring content from other
inbox files into the drawing and write extra files into its job folder. Recommend standard.
To use advanced mode, add `"--advanced"` to the arguments below.

## 7. Add the server to the user's client

Ask which client they use, show them the change, and get a yes. Then back up the file:

```powershell
$f = 'PATH_TO_CONFIG'
if (Test-Path $f) { Copy-Item $f "$f.$(Get-Date -Format yyyyMMdd-HHmmss).bak" }
```

### Claude Desktop

File: `%APPDATA%\Claude\claude_desktop_config.json`. If it is not there, let the user open it
from Settings > Developer > Edit Config, because some installs keep it elsewhere. Merge into
`mcpServers`:

```json
{
  "mcpServers": {
    "draftdock": {
      "command": "FULL_PATH",
      "args": ["--agent", "claude-desktop"]
    }
  }
}
```

Restart: quit Claude Desktop from the tray icon (closing the window is not enough), then
start it again.

### Claude Code

```powershell
claude mcp add --scope user draftdock -- 'FULL_PATH' --agent claude-code
claude mcp list
```

Restart: leave the session and start `claude` again.

### Codex

File: `%USERPROFILE%\.codex\config.toml`. Append:

```toml
[mcp_servers.draftdock]
command = 'FULL_PATH'
args = ["--agent", "codex"]
startup_timeout_sec = 150
tool_timeout_sec = 300
```

Restart: close Codex and open it again.

### Cursor

File: `%USERPROFILE%\.cursor\mcp.json`. Merge the same `mcpServers` entry as for Claude
Desktop, with `"--agent", "cursor"`. Restart Cursor and check Settings > MCP.

### VS Code

Run **MCP: Open User Configuration** from the Command Palette. Note the key is `servers`:

```json
{
  "servers": {
    "draftdock": {
      "type": "stdio",
      "command": "FULL_PATH",
      "args": ["--agent", "vscode"]
    }
  }
}
```

Restart: run **MCP: List Servers** and start `draftdock`.

### Running without installing

`uvx` can replace the installed command: `"command": "uvx"`, `"args": ["--from",
"git+https://github.com/mohyelg/draftdock-mcp", "draftdock-mcp"]`. The first start downloads the
packages and can exceed a client's startup timeout, so run it once in a terminal with
`--doctor` first.

## 8. Test

After editing a JSON file, check that it still parses:

```powershell
Get-Content $f -Raw | ConvertFrom-Json | Out-Null
```

Ask the user to copy one drawing they are happy to test with into
`%LOCALAPPDATA%\draftdock-mcp\inbox` (saved in the AutoCAD 2018 DWG format), restart the
client, and paste:

> Use draftdock. Call live_sources and show me the list. Start a live session on the
> drawing I choose, tell me its layers, draw a 100 x 50 rectangle on a new layer called
> AI-TEST, then call live_finish and tell me where the result was saved.

A second AutoCAD window opens; the first start can take a few minutes. The original stays
unchanged and the result is in the `outbox` folder.

## 9. Report to the user

Tell them what was installed and where, which configuration file changed and where its backup
is, which mode is on, and how to undo it (see "Uninstall" in `README.md`).
