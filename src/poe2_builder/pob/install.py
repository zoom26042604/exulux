"""Installation de Path of Building dans vendor/ (non versionné), au commit fixé par la league."""
import subprocess

from ..league import active_league
from ..paths import POB_DIR

POB_REPO = "https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2.git"


def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(POB_DIR), *args], check=True,
                          capture_output=True, text=True).stdout.strip()


def install(commit: str | None = None) -> str:
    """Clone (ou met à jour) PoB au commit demandé, par défaut celui de la league. Retourne le commit actif."""
    commit = commit or active_league().pob_commit
    if not POB_DIR.exists():
        POB_DIR.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "--filter=blob:none", POB_REPO, str(POB_DIR)], check=True)
    _git("fetch", "--quiet", "origin")
    _git("checkout", "--quiet", commit)
    return _git("rev-parse", "HEAD")
