"""Emplacement de chaque dossier du projet (défini ici et nulle part ailleurs)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LEAGUES = ROOT / "leagues"
OUTPUT = ROOT / "output"
POB_DIR = ROOT / "vendor" / "PathOfBuilding-PoE2"
POB_SRC = POB_DIR / "src"
