"""Reads `.build` files (the game's "Build Planner" format, exported by
Mobalytics, PoB, maxroll...).

Format source (JSON) :
  ascendancy        : id interne, ex. "Druid1" (= Oracle)
    passives[]        : {id: stringId of the node, weapon_set?, additional_text?}
    skills[]          : {id: gameId of the gem, support_skills[], level_interval?}
  inventory_slots[] : {inventory_id, slot_x, unique_name? | additional_text (base + mods)}

For a real character, `<name>.character.json` next to the `.build` gives what this format does not
contain: {"level", "resistancePenalty", "questRewards": [mod lines earned], "quests": {reward of
campaign.json: true or option number}, "conditions": [PoB options to tick, e.g. "conditionEnemyPinned"]}.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

# Text written by the PoB export (Modules/BuildExportPoE2.lua)
_ATTRIBUTE_TEXT = re.compile(r"^Allocate (Strength|Dexterity|Intelligence)\b")
_GEM_TEXT = re.compile(r"^Level (\d+)(?:, (\d+)% Quality)?$")


def parse_gem_text(text: str | None) -> tuple[int | None, int]:
    """(level, quality) of a gem; level is None if the file does not give it."""
    m = _GEM_TEXT.match(text or "")
    return (int(m[1]), int(m[2] or 0)) if m else (None, 0)


def _allocated(passives: list[dict]) -> list[dict]:
    """Removes the list of attribute nodes that Mobalytics adds after the tree.

    It repeats nodes already listed and contains others that are not allocated:
    keeping them goes over the available points and creates isolated nodes.
    It starts at the first duplicate, or right after the ascendancy nodes.
    """
    ids = [p["id"] for p in passives]
    first_dup = next((i for i, x in enumerate(ids) if x in ids[:i]), None)
    if first_dup is None:
        return passives
    asc = [i for i, x in enumerate(ids) if x.startswith("Ascendancy")]
    cut = min(first_dup, asc[-1] + 1) if asc else first_dup
    is_attribute_list = all(re.match(r"(attributes|strength|dexterity|intelligence)\d", x) for x in ids[cut:])
    return passives[:cut] if is_attribute_list else passives


@dataclass
class BuildFile:
    name: str
    author: str
    link: str
    ascendancy: str
    passives: list[str]
    weapon_sets: dict[str, int]  # stringId -> 1 or 2, if the node belongs to one weapon set
    attributes: dict[str, str]  # stringId -> Strength/Dexterity/Intelligence, if given
    skills: list[dict]
    items: list[dict]
    raw: dict = field(repr=False, default_factory=dict)
    character: dict | None = None  # the character's real situation, if known

    @classmethod
    def load(cls, path: str | Path) -> BuildFile:
        character = Path(path).with_suffix(".character.json")
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")),
                             json.loads(character.read_text(encoding="utf-8")) if character.exists() else None)

    @classmethod
    def from_dict(cls, d: dict, character: dict | None = None) -> BuildFile:
        passives = {p["id"]: p for p in reversed(_allocated(d.get("passives", [])))}
        choices = {i: _ATTRIBUTE_TEXT.search(p.get("additional_text") or "") for i, p in passives.items()}
        return cls(
            name=d.get("name", "").strip(),
            author=d.get("author", ""),
            link=d.get("link", ""),
            ascendancy=d.get("ascendancy", ""),
            passives=list(reversed(passives)),
            weapon_sets={i: p["weapon_set"] for i, p in passives.items() if p.get("weapon_set")},
            attributes={i: m[1] for i, m in choices.items() if m},
            skills=d.get("skills", []),
            items=d.get("inventory_slots", []),
            raw=d,
            character=character,
        )
