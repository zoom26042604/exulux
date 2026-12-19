"""Emplacement de chaque dossier du projet (défini ici et nulle part ailleurs)."""
import os
import sys
from pathlib import Path

# Programme installé (packaging/) : les ressources sont à côté de l'exécutable, en lecture seule
FROZEN = getattr(sys, "frozen", False)
ROOT = Path(sys._MEIPASS) if FROZEN else Path(__file__).resolve().parents[2]  # type: ignore[attr-defined]
LEAGUES = ROOT / "leagues"
# Personnages suivis, images et polices du joueur. Hors du dépôt, et commun au programme installé et à `uv run poe2 play`.
DATA = Path(os.environ.get("POE2_DATA_DIR") or Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".local/share") / "PoE2 Companion")
OUTPUT = DATA / "cache" if FROZEN else ROOT / "output"
SITE = ROOT / "output" / "site"  # pages de guide générées
VENDOR = ROOT / "vendor"
# `poe2 update` pointe cette variable vers une autre version de PoB pour la tester à part
POB_DIR = Path(os.environ.get("POE2_POB_DIR") or VENDOR / "PathOfBuilding-PoE2")
POB_SRC = POB_DIR / "src"
