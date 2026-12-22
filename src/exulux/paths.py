"""Location of every folder of the project (defined here and nowhere else)."""
import os
import sys
from pathlib import Path

# Installed program (packaging/): resources are next to the executable, read-only
FROZEN = getattr(sys, "frozen", False)
ROOT = Path(sys._MEIPASS) if FROZEN else Path(__file__).resolve().parents[2]  # type: ignore[attr-defined]
WEB = Path(__file__).resolve().parent / "web"
LEAGUES = ROOT / "leagues"
READY = ROOT / "pictures"  # every picture made from PoB's, installed program only (packaging/build.py): it does not have the originals, 5 times heavier
# The player's characters, pictures and fonts. Outside the repository, shared by the installed program and `uv run exulux play`.
_LOCAL = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".local/share")
DATA = Path(os.environ.get("EXULUX_DATA_DIR") or _LOCAL / "Exulux")
OUTPUT = DATA / "cache" if FROZEN else ROOT / "output"
VENDOR = ROOT / "vendor"
# `exulux update` points this variable to another version of PoB to test it separately
POB_DIR = Path(os.environ.get("EXULUX_POB_DIR") or VENDOR / "PathOfBuilding-PoE2")
POB_SRC = POB_DIR / "src"
