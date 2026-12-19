"""État d'un personnage suivi, et les opérations dessus (sans PoB).

état = {name, level, class, penalty, focus, conditions, quests, guide, build, plan?}
`guide` : ce qu'on vise, {folder, stage} (étape d'un guide) ou {plan} (build préparé dans le compagnon).
`plan` : vrai pour un build préparé, faux pour un personnage joué.
`build` a la forme d'un fichier .build ; un objet peut y porter `raw`, son texte complet.
"""
from __future__ import annotations

from ..builds.build_file import BuildFile
from ..builds.importer import SLOT_MAP
from ..pob.tree import TreeIndex
from .campaign import Campaign

FOCUS = {"damage": .8, "balanced": .5, "survival": .2}  # part des dégâts dans un conseil
CONDITIONS = {"conditionEnemyPinned": "Enemies are pinned", "conditionEnemyShocked": "Enemies are shocked",
              "conditionEnemyArmourBroken": "Enemy armour is broken"}
ATTRIBUTES = ("Strength", "Dexterity", "Intelligence")
PENALTIES = range(-60, 1, 10)
SLOTS = {name: key for key, name in SLOT_MAP.items() if key[0] != "Charm1"}  # nom PoB -> (inventory_id, slot_x)


def new(name: str, class_name: str, guide: dict | None = None) -> dict:
    return {"name": name, "level": 1, "class": class_name, "penalty": 0, "focus": "balanced", "conditions": [], "quests": {},
            "guide": guide, "build": {"name": name, "ascendancy": "", "passives": [], "skills": [], "inventory_slots": []}}


def to_build(state: dict, campaign: Campaign) -> BuildFile:
    return BuildFile.from_dict(state["build"], {
        "level": state["level"], "class": state["class"], "resistancePenalty": state["penalty"],
        "questRewards": campaign.mods(state["quests"]), "conditions": state["conditions"]})


# --- équipement -----------------------------------------------------------
def equip(state: dict, slot: str, raw: str | None) -> None:
    """Met un objet (texte complet) dans un emplacement, ou le vide."""
    if slot not in SLOTS:
        raise ValueError("This slot does not exist.")
    slots = state["build"]["inventory_slots"]
    slots[:] = [e for e in slots if SLOT_MAP.get((e["inventory_id"], e.get("slot_x", 0))) != slot]
    if raw:
        inventory, x = SLOTS[slot]
        slots.append({"inventory_id": inventory, "slot_x": x, "slot_y": 0, "raw": raw})


# --- passifs --------------------------------------------------------------
def allocate(state: dict, tree: TreeIndex, nodes: list[str], attribute: str = "Intelligence") -> None:
    have = {p["id"] for p in state["build"]["passives"]}
    for id in nodes:
        if id not in tree.by_string_id:
            raise ValueError("This passive does not exist in the current tree.")
        if id in have:
            continue
        have.add(id)
        entry = {"id": id}
        if tree.nodes[str(tree.by_string_id[id])].get("isAttribute"):
            entry["additional_text"] = f"Allocate {attribute}"
        state["build"]["passives"].append(entry)
        for internal in tree.ascendancies:
            if id.startswith(f"Ascendancy{internal}") and not state["build"]["ascendancy"]:
                state["build"]["ascendancy"] = internal


def refund(state: dict, nodes: list[str]) -> None:
    gone = set(nodes)
    state["build"]["passives"] = [p for p in state["build"]["passives"] if p["id"] not in gone]


def set_attribute(state: dict, node: str, attribute: str) -> None:
    entry = next((p for p in state["build"]["passives"] if p["id"] == node), None)
    if attribute not in ATTRIBUTES or not entry:
        raise ValueError("This attribute passive is not taken.")
    entry["additional_text"] = f"Allocate {attribute}"


def points(state: dict, campaign: Campaign) -> dict:
    """Points de passifs gagnés et dépensés (ascendance à part)."""
    ascendancy = sum(p["id"].startswith("Ascendancy") for p in state["build"]["passives"])
    spent = len(state["build"]["passives"]) - ascendancy
    earned = state["level"] - 1 + campaign.points(state["quests"])
    return {"spent": spent, "earned": earned, "free": earned - spent, "ascendancy": ascendancy}


# --- suivi du journal -----------------------------------------------------
def connected(have: set[int], wanted: list[int], links: dict[int, set[int]]) -> list[int]:
    """Passifs de `wanted` reliés à l'arbre du personnage. Les autres viennent d'un autre personnage."""
    have, left, found = set(have), list(wanted), []
    while ready := [n for n in left if links.get(n, set()) & have]:
        found += ready
        have |= set(ready)
        left = [n for n in left if n not in have]
    return found
