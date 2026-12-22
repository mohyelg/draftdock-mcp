"""DraftDock MCP: isolated, visible AutoCAD windows for AI agents.

Importing this package never imports pywin32, so ``--doctor`` and ``--help``
work (and explain themselves) on a machine that is missing it.
"""

from __future__ import annotations

import sys
from pathlib import Path

__version__ = "0.1.0"

# The vendored upstream modules import each other by top-level name (``backends``,
# ``engineering``, ``config`` ...). They live in a private folder that is put on
# sys.path only inside this process, so nothing generic lands in site-packages.
_UPSTREAM = str(Path(__file__).resolve().parent / "_upstream")
if _UPSTREAM not in sys.path:
    sys.path.insert(0, _UPSTREAM)
