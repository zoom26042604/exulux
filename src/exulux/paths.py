"""Emplacement de chaque dossier du projet (défini ici et nulle part ailleurs)."""
import os
import sys
from pathlib import Path

# Programme installé (packaging/) : les ressources sont à côté de l'exécutable, en lecture seule
FROZEN = getattr(sys, "frozen", False)
ROOT = Path(sys._MEIPASS) if FROZEN else Path(__file__).resolve().parents[2]  # type: ignore[attr-defined]
WEB = Path(__file__).resolve().parent / "web"
LEAGUES = ROOT / "leagues"
# Personnages, images et polices du joueur. Hors du dépôt, et commun au programme installé et à `uv run exulux play`.
_LOCAL = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".local/share")
DATA = Path(os.environ.get("EXULUX_DATA_DIR") or _LOCAL / "Exulux")
OUTPUT = DATA / "cache" if FROZEN else ROOT / "output"
VENDOR = ROOT / "vendor"
# `exulux update` pointe cette variable vers une autre version de PoB pour la tester à part
POB_DIR = Path(os.environ.get("EXULUX_POB_DIR") or VENDOR / "PathOfBuilding-PoE2")
POB_SRC = POB_DIR / "src"
