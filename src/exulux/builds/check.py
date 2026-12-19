"""Effet d'une nouvelle version de PoB sur les builds : cassés, modifiés ou intacts."""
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

# Stats suivies, celles que les pages affichent
STATS = ["CombinedDPS", "TotalEHP", "Life", "EnergyShield", "Mana", "Spirit", "FireResist", "ColdResist",
         "LightningResist", "ChaosResist", "CritChance", "Armour", "Evasion"]
THRESHOLD = 0.02  # écart relatif à partir duquel une stat est dite modifiée
_PROBLEM = re.compile(r"inconnue?\b|introuvable|non géré")  # avertissements de l'import qui signalent une perte
_LOOSE_NODES = '''
local n = 0
for _, node in pairs(build.spec.allocNodes) do if not node.connectedToStart then n = n + 1 end end
return n
'''


@dataclass
class StageDiff:
    stage: str
    problems: list[str] = field(default_factory=list)  # nouveaux problèmes
    fixed: list[str] = field(default_factory=list)  # problèmes disparus
    stats: dict[str, tuple[float, float]] = field(default_factory=dict)

    @property
    def status(self) -> str:
        return "cassé" if self.problems else "modifié" if self.stats or self.fixed else "intact"


def snapshot(builds: Path, tree_version: str) -> dict[str, dict]:
    """Stats et problèmes de chaque fichier .build, avec le PoB du processus courant."""
    eng, tree, out = PobEngine(), TreeIndex(tree_version), {}
    for path in sorted(builds.rglob("*.build")):
        key = path.relative_to(builds).as_posix()
        try:
            warnings = load_into_engine(eng, BuildFile.load(path), tree)
            problems = [w for w in warnings if _PROBLEM.search(w)]
            if loose := eng.run(_LOOSE_NODES):
                problems.append(f"{loose} passifs ne sont plus reliés au départ de l'arbre")
            out[key] = {"stats": eng.stats(STATS), "problems": problems}
        except Exception as e:  # une erreur de PoB sur un build ne doit pas cacher les autres
            out[key] = {"stats": {}, "problems": [f"PoB échoue sur ce build : {str(e).splitlines()[0]}"]}
            eng = PobEngine()
    return out


def snapshot_with(pob_dir: Path, builds: Path, tree_version: str, result: Path) -> dict[str, dict]:
    """Même chose avec un autre PoB, dans un processus séparé (PoB garde un état global)."""
    run = subprocess.run([sys.executable, "-m", __name__, str(builds), tree_version, str(result)],
                         env=os.environ | {"EXULUX_POB_DIR": str(pob_dir)}, stdin=subprocess.DEVNULL,
                         capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    if run.returncode:
        raise RuntimeError(f"calcul impossible avec {pob_dir.name}. {run.stderr.strip().splitlines()[-1]}")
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
