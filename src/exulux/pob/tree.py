"""Arbre passif de PoB, pour la version d'une league."""
import json

from ..league import active_league
from ..paths import POB_SRC


class TreeIndex:
    """Index de l'arbre passif PoB : stringId -> hash numérique, ascendances."""

    def __init__(self, version: str | None = None):
        self.version = version or active_league().tree_version
        file = POB_SRC / "TreeData" / self.version / "tree.json"
        if not file.exists():
            raise RuntimeError(f"Cette version de PoB n'a pas l'arbre {self.version}.")
        t = json.loads(file.read_text(encoding="utf-8"))
        self.by_string_id = {n["stringId"]: int(k) for k, n in t["nodes"].items() if "stringId" in n}
        self.nodes = t["nodes"]
        self.ascendancies: dict[str, tuple[str, str]] = {}  # "Druid1" -> ("Druid", "Oracle")
        self.class_int_id: dict[str, int] = {}  # "Druid" -> 11
        for c in t["classes"]:
            self.class_int_id[c["name"]] = c.get("integerId", 0)
            for a in c.get("ascendancies", []):
                self.ascendancies[a["internalId"]] = (c["name"], a["id"])
