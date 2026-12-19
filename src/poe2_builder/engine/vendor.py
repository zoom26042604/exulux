"""Emplacement et version épinglée de Path of Building (cloné dans vendor/, non versionné)."""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
POB_REPO = "https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2.git"
POB_COMMIT = "2e216b11fc941eb494bbd5ac59c4d72723766a0d"  # 2026-12-18, support 1.0 en cours
POB_DIR = ROOT / "vendor" / "PathOfBuilding-PoE2"
POB_SRC = POB_DIR / "src"


def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(POB_DIR), *args], check=True,
                          capture_output=True, text=True).stdout.strip()


def install(commit: str = POB_COMMIT) -> str:
    """Clone (ou met à jour) PoB au commit demandé. Retourne le commit actif."""
    if not POB_DIR.exists():
        POB_DIR.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "--filter=blob:none", POB_REPO, str(POB_DIR)], check=True)
    _git("fetch", "--quiet", "origin")
    _git("checkout", "--quiet", commit)
    return _git("rev-parse", "HEAD")
