"""State of a followed character, and what can be done to it (without PoB).

state = {name, level, class, penalty, focus, conditions, quests, guide, build, plan?}
`guide`: the build to aim for, {plan: id}, or nothing.
`plan`: true for a planned build, false for a character being played.
`build` has the shape of a .build file; an item can also carry `raw`, its full text.
"""
from __future__ import annotations

import re

from ..builds.build_file import BuildFile
from ..builds.importer import SLOT_MAP
from ..pob.tree import TreeIndex
from .campaign import Campaign

FOCUS = {"damage": .8, "balanced": .5, "survival": .2}  # share of damage in a piece of advice
# Options of PoB ("condition...", "use..."), Rage at its maximum, and conditions of our own (see pob/engine.py)
CONDITIONS = {"conditionEnemyPinned": "Enemies are pinned", "conditionEnemyShocked": "Enemies are shocked",
              "conditionEnemyFrozen": "Enemies are frozen", "conditionEnemyHeavyStunned": "Enemies are heavy stunned",
              "conditionEnemyBleeding": "Enemies are bleeding", "conditionEnemyArmourBroken": "Enemy armour is broken",
              "conditionEnemyPoisoned": "Enemies are poisoned", "conditionEnemyChilled": "Enemies are chilled",
              "conditionEnemyIgnited": "Enemies are ignited", "conditionEnemyBlinded": "Enemies are blinded",
              "conditionShapeshifted": "You are shapeshifted", "conditionShapeshiftToAnimal": "You shapeshifted into an animal recently",
              "conditionEmpowered": "Your skills are Empowered", "usePowerCharges": "You use Power Charges", "RageFull": "Your Rage is at maximum",
              "PlantsOvergrown": "Plants are Overgrown (Thunderstorm)"}
# Who PoB measures damage and survival against (its "Is the enemy a Boss?" option). A standard boss scales with the
# character's level; a pinnacle boss is at least level 82, with +50% to its elemental resistances.
ENEMIES = {"None": "Normal monsters", "Boss": "Bosses of the campaign and maps", "Pinnacle": "Pinnacle bosses"}
ENEMY = "Boss"
ATTRIBUTES = ("Strength", "Dexterity", "Intelligence")
PENALTIES = range(-60, 1, 10)
SLOTS = {name: key for key, name in SLOT_MAP.items() if key[0] != "Charm1"}  # PoB name -> (inventory_id, slot_x)


def new(name: str, class_name: str, guide: dict | None = None) -> dict:
    return {"name": name, "level": 1, "class": class_name, "penalty": 0, "focus": "balanced", "conditions": [], "quests": {},
            "guide": guide, "build": {"name": name, "ascendancy": "", "passives": [], "skills": [], "inventory_slots": []}}


def to_build(state: dict, campaign: Campaign) -> BuildFile:
    return BuildFile.from_dict(state["build"], {
        "level": state["level"], "class": state["class"], "resistancePenalty": state["penalty"],
        "questRewards": campaign.mods(state["quests"]), "conditions": state["conditions"],
        "enemy": state.get("enemy", ENEMY), "gemCap": state.get("gemCap")})


# --- gear -----------------------------------------------------------------
def equip(state: dict, slot: str, raw: str | None) -> None:
    """Puts an item (full text) in a slot, or empties the slot."""
    if slot not in SLOTS:
        raise ValueError("This slot does not exist.")
    slots = state["build"]["inventory_slots"]
    slots[:] = [e for e in slots if SLOT_MAP.get((e["inventory_id"], e.get("slot_x", 0))) != slot]
    if raw:
        inventory, x = SLOTS[slot]
        slots.append({"inventory_id": inventory, "slot_x": x, "slot_y": 0, "raw": raw})


def is_jewel(slot: str) -> bool:
    return bool(re.fullmatch(r"Jewel \d+", slot))


def set_jewel(state: dict, node: str, raw: str | None) -> None:
    """Puts a jewel in a socket of the tree (stringId of its passive), or empties it."""
    slots = state["build"]["inventory_slots"]
    slots[:] = [e for e in slots if e["inventory_id"] != "Jewel" or e["node"] != node]
    if raw:
        slots.append({"inventory_id": "Jewel", "node": node, "raw": raw})


# --- passives -------------------------------------------------------------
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


def set_ascendancy(state: dict, internal: str) -> None:
    """Chooses the ascendancy. The passives of another one are refunded."""
    if internal != state["build"]["ascendancy"]:
        refund(state, [p["id"] for p in state["build"]["passives"] if p["id"].startswith("Ascendancy")])
        state["build"]["ascendancy"] = internal


def refund(state: dict, nodes: list[str]) -> None:
    gone = set(nodes)
    state["build"]["passives"] = [p for p in state["build"]["passives"] if p["id"] not in gone]
    for node in gone:
        set_jewel(state, node, None)


def set_attribute(state: dict, node: str, attribute: str) -> None:
    entry = next((p for p in state["build"]["passives"] if p["id"] == node), None)
    if attribute not in ATTRIBUTES or not entry:
        raise ValueError("This attribute passive is not taken.")
    entry["additional_text"] = f"Allocate {attribute}"


def points(state: dict, campaign: Campaign) -> dict:
    """Passive points earned and spent (ascendancy not included)."""
    ascendancy = sum(p["id"].startswith("Ascendancy") for p in state["build"]["passives"])
    spent = len(state["build"]["passives"]) - ascendancy
    earned = state["level"] - 1 + campaign.points(state["quests"])
    return {"spent": spent, "earned": earned, "free": earned - spent, "ascendancy": ascendancy}


# --- following the log ----------------------------------------------------
def connected(have: set[int], wanted: list[int], links: dict[int, set[int]]) -> list[int]:
    """Passives of `wanted` connected to the character's tree. The others come from another character."""
    have, left, found = set(have), list(wanted), []
    while ready := [n for n in left if links.get(n, set()) & have]:
        found += ready
        have |= set(ready)
        left = [n for n in left if n not in have]
    return found
