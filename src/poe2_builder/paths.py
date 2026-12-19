"""Emplacement de chaque dossier du projet (défini ici et nulle part ailleurs)."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LEAGUES = ROOT / "leagues"
OUTPUT = ROOT / "output"
DATA = ROOT / "data"  # personnages suivis : personnel, jamais versionné
VENDOR = ROOT / "vendor"
# `poe2 update` pointe cette variable vers une autre version de PoB pour la tester à part
POB_DIR = Path(os.environ.get("POE2_POB_DIR") or VENDOR / "PathOfBuilding-PoE2")
POB_SRC = POB_DIR / "src"
