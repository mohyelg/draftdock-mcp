"""Console entry point. Standard output belongs to the MCP protocol while serving."""

from __future__ import annotations

import argparse
import os
import sys

from . import __version__


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="draftdock-mcp",
        description="MCP server (stdio) that gives an AI agent its own visible AutoCAD window.",
    )
    p.add_argument("--agent", default="live", help="public label for this client's window")
    p.add_argument(
        "--advanced",
        action="store_true",
        default=os.environ.get("DRAFTDOCK_ADVANCED") == "1",
        help="opt in to exports, plotting, Save As, XREF and image attach",
    )
    p.add_argument("--doctor", action="store_true", help="check this PC and exit; opens no drawing")
    p.add_argument("--dashboard", action="store_true", help="list live sessions and exit")
    p.add_argument("--json", action="store_true", help="JSON output for --doctor or --dashboard")
    p.add_argument("--all", action="store_true", help="with --dashboard: include finished sessions")
    p.add_argument("--version", action="version", version=f"draftdock-mcp {__version__}")
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    if args.doctor:
        from .doctor import main as doctor

        return doctor(as_json=args.json)
    if args.dashboard:
        from .dashboard import show

        show(as_json=args.json, include_all=args.all)
        return 0
    if sys.platform != "win32":
        print("draftdock-mcp needs Windows. Run --doctor for details.", file=sys.stderr)
        return 2
    try:
        from .live_isolated import Seat, build
    except ImportError as exc:
        print(f"Cannot start: {exc}. Run draftdock-mcp --doctor.", file=sys.stderr)
        return 2
    from .paths import ensure_folders

    ensure_folders()
    build(Seat(None, args.agent, args.advanced)).run(transport="stdio", show_banner=False)
    return 0
