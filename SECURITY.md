# Security

## Reporting a problem

Please report privately: on GitHub open the **Security** tab and choose **Report a
vulnerability**. Do not open a public issue, and do not attach real project drawings.
Include the output of `draftdock-mcp --doctor` and the steps to reproduce.

Only the latest release receives fixes.

## What the server protects against

- It never attaches to an AutoCAD it did not start, so your own windows stay out of reach.
- It works on a private copy. The inbox original is opened read-only and never modified.
- Before and after each tool call it checks the process, window, document and path. If one
  does not match, that session is closed to further calls.
- File paths given to tools must stay inside the session's own job folder.
- Arbitrary commands and AutoLISP (`system_run_command`, `system_run_lisp`) are refused in
  **both** tiers. AutoCAD is started with `/safemode`.

## What it does not protect against

- **It is not a sandbox.** AutoCAD runs with your Windows permissions. Put only drawings you
  trust in the inbox.
- **Drawing content reaches the AI.** Text, layer names and attributes are read by the agent
  and sent to whichever AI provider your client uses. A drawing could also contain text
  written to mislead an agent.
- **Advanced mode widens the reach.** `--advanced` adds Save As, exports, plotting, XREF and
  image attachment. Content comes in from other files, and results leave the drawing as
  files in the job folder. It does not enable AutoLISP. Leave it off unless you need it.
- Other programs running under your account can read the work folders.
