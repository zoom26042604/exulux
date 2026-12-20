"""Effect of a new version of PoB on builds: broken, changed or intact."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

from ..pob import PobEngine
from ..pob.tree import TreeIndex
from .build_file import BuildFile
from .importer import load_into_engine

# Stats to follow, those the pages show
STATS = ["CombinedDPS", "TotalEHP", "Life", "EnergyShield", "Mana", "Spirit", "FireResist", "ColdResist",
         "LightningResist", "ChaosResist", "CritChance", "Armour", "Evasion"]
THRESHOLD = 0.02  # relative difference from which a stat counts as changed
_PROBLEM = re.compile(r"\bunknown\b|not found|not supported", re.I)  # import warnings that mean something was lost
_LOOSE_NODES = '''
local n = 0
for _, node in pairs(build.spec.allocNodes) do if not node.connectedToStart then n = n + 1 end end
return n
'''


@dataclass
class StageDiff:
    stage: str
    problems: list[str] = field(default_factory=list)  # new problems
    fixed: list[str] = field(default_factory=list)  # problems that are gone
    stats: dict[str, tuple[float, float]] = field(default_factory=dict)

    @property
    def status(self) -> str:
        return "broken" if self.problems else "changed" if self.stats or self.fixed else "intact"


def snapshot(builds: Path, tree_version: str) -> dict[str, dict]:
    """Stats and problems of each .build file, with the PoB of the current process."""
    eng, tree, out = PobEngine(), TreeIndex(tree_version), {}
    for path in sorted(builds.rglob("*.build")):
        key = path.relative_to(builds).as_posix()
        try:
            warnings = load_into_engine(eng, BuildFile.load(path), tree)
            problems = [w for w in warnings if _PROBLEM.search(w)]
            if loose := eng.run(_LOOSE_NODES):
                problems.append(f"{loose} passives are no longer connected to the start of the tree")
            out[key] = {"stats": eng.stats(STATS), "problems": problems}
        except Exception as e:  # a PoB error on one build must not hide the others
            out[key] = {"stats": {}, "problems": [f"PoB fails on this build: {str(e).splitlines()[0]}"]}
            eng = PobEngine()
    return out


def snapshot_with(pob_dir: Path, builds: Path, tree_version: str, result: Path) -> dict[str, dict]:
    """The same with another PoB, in a separate process (PoB keeps a global state)."""
    run = subprocess.run([sys.executable, "-m", __name__, str(builds), tree_version, str(result)],
                         env=os.environ | {"EXULUX_POB_DIR": str(pob_dir)}, stdin=subprocess.DEVNULL,
                         capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    if run.returncode:
        raise RuntimeError(f"cannot calculate with {pob_dir.name}. {run.stderr.strip().splitlines()[-1]}")
    return json.loads(result.read_text(encoding="utf-8"))


def compare(before: dict[str, dict], after: dict[str, dict]) -> list[StageDiff]:
    diffs = []
    for key, old in before.items():
        new = after[key]
        stats = {}
        for k in STATS:
            a, b = old["stats"].get(k, 0), new["stats"].get(k, 0)
            if abs(b - a) > THRESHOLD * max(abs(a), 1):
                stats[k] = (a, b)
        diffs.append(StageDiff(key, [p for p in new["problems"] if p not in old["problems"]],
                               [p for p in old["problems"] if p not in new["problems"]], stats))
    return diffs


if __name__ == "__main__":
    data = snapshot(Path(sys.argv[1]), sys.argv[2])
    Path(sys.argv[3]).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
