"""Versions of Path of Building in vendor/ (not tracked): the league's, and a candidate to test."""
import os
import subprocess
from pathlib import Path

from ..league import active_league
from ..paths import POB_DIR, VENDOR

POB_REPO = "https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2.git"
CANDIDATE = VENDOR / "pob-candidate"


def _git(*args: str, cwd: Path = POB_DIR) -> str:
    return subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True,
                          env=os.environ | {"TZ": "UTC"}).stdout.strip()


def install(commit: str | None = None) -> str:
    """Clones (or updates) PoB at the given commit, the league's by default. Returns the active commit."""
    commit = commit or active_league().pob_commit
    if not POB_DIR.exists():
        POB_DIR.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "init", "--quiet", str(POB_DIR)], check=True)
        _git("remote", "add", "origin", POB_REPO)
        # No history and no extraction tools: 3 GB less
        _git("sparse-checkout", "set", "--no-cone", "/*", "!/src/Export/")
    _fetch(commit)
    _git("checkout", "--quiet", commit)
    return _git("rev-parse", "HEAD")


def _fetch(ref: str) -> str:
    """Fetches a branch or a commit (full id), without its history."""
    try:
        _git("fetch", "--quiet", "--depth", "1", "--filter=blob:none", "origin", ref)
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"PoB {ref} not found: {e.stderr.strip()}") from e
    return _git("rev-parse", "FETCH_HEAD")


def install_candidate(commit: str | None = None) -> tuple[str, str]:
    """Puts another version of PoB (the latest by default) in CANDIDATE. Returns (commit, UTC date)."""
    remove_candidate()
    sha = _fetch(commit or "dev")
    _git("worktree", "add", "--quiet", "--detach", str(CANDIDATE), sha)
    return sha, _git("log", "-1", "--format=%cd", "--date=format-local:%Y-%m-%d", sha)


def remove_candidate() -> None:
    if CANDIDATE.exists():
        _git("worktree", "remove", "--force", str(CANDIDATE))
    _git("worktree", "prune")
