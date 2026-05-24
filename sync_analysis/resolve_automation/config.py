from __future__ import annotations

import os
import sys
from pathlib import Path


MAC_SCRIPT_API = Path("/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting")
MAC_SCRIPT_LIB = Path("/Applications/DaVinci Resolve/DaVinci Resolve.app/Contents/Libraries/Fusion/fusionscript.so")
MAC_MODULES = MAC_SCRIPT_API / "Modules"

CAMERA_ORDER = ["10", "12", "02", "09", "14", "03", "08", "06", "04"]
SYNC_TRACK_ORDER = ["06", "04", "08", "10", "12", "02", "09", "14", "03"]
DEFAULT_SYNC_REFERENCE_CAMERA = "06"

LAYOUT_GRID = {
    "10": (-1, 1), "12": (0, 1), "02": (1, 1),
    "09": (-1, 0), "14": (0, 0), "03": (1, 0),
    "08": (-1, -1), "06": (0, -1), "04": (1, -1),
}

DEFAULT_TIMELINE_NAME = "9up_preview"
DEFAULT_WIDTH = 3840
DEFAULT_HEIGHT = 2880
DEFAULT_ZOOM = 1 / 3
DEFAULT_FPS = 60000 / 1001
DEFAULT_TIMELINE_START_FRAME = round(3600 * DEFAULT_FPS)


def configure_resolve_environment() -> None:
    """Make Resolve's Python module importable for external scripts on macOS."""
    os.environ.setdefault("RESOLVE_SCRIPT_API", str(MAC_SCRIPT_API))
    os.environ.setdefault("RESOLVE_SCRIPT_LIB", str(MAC_SCRIPT_LIB))
    if str(MAC_MODULES) not in sys.path:
        sys.path.append(str(MAC_MODULES))
