"""Lecture des fichiers `.build` (format "Build Planner" du jeu, exporté par
Mobalytics, PoB, maxroll...).

Format source (JSON) :
  ascendancy        : id interne, ex. "Druid1" (= Oracle)
  passives[]        : {id: stringId du nœud, weapon_set?, additional_text?}
  skills[]          : {id: gameId de la gemme, support_skills[], level_interval?}
  inventory_slots[] : {inventory_id, slot_x, unique_name? | additional_text (base + mods)}

Pour un personnage réel, `<nom>.character.json` à côté du `.build` donne ce que ce format ne
contient pas : {"level", "resistancePenalty", "questRewards": [lignes de mod obtenues], "quests": {récompense de
campaign.json: true ou n° d'option}, "conditions": [options de PoB à cocher, ex. "conditionEnemyPinned"]}.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

# Texte écrit par l'export PoB (Modules/BuildExportPoE2.lua)
_ATTRIBUTE_TEXT = re.compile(r"^Allocate (Strength|Dexterity|Intelligence)\b")
_GEM_TEXT = re.compile(r"^Level (\d+)(?:, (\d+)% Quality)?$")


def parse_gem_text(text: str | None) -> tuple[int | None, int]:
    """(niveau, qualité) d'une gemme ; niveau None si le fichier ne le précise pas."""
    m = _GEM_TEXT.match(text or "")
    return (int(m[1]), int(m[2] or 0)) if m else (None, 0)


def _allocated(passives: list[dict]) -> list[dict]:
    """Retire la liste de nœuds d'attribut que Mobalytics ajoute après l'arbre.

    Elle répète des nœuds déjà listés et en contient d'autres qui ne sont pas alloués :
    les garder dépasse le nombre de points disponibles et crée des nœuds isolés.
    Elle commence au premier doublon, ou juste après les nœuds d'ascendance.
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
    weapon_sets: dict[str, int]  # stringId -> 1 ou 2, si le nœud est propre à un set d'armes
    attributes: dict[str, str]  # stringId -> Strength/Dexterity/Intelligence, si précisé
    skills: list[dict]
    items: list[dict]
    raw: dict = field(repr=False, default_factory=dict)
    character: dict | None = None  # situation réelle du personnage, si elle est connue

    @classmethod
    def load(cls, path: str | Path) -> "BuildFile":
        character = Path(path).with_suffix(".character.json")
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")),
                             json.loads(character.read_text(encoding="utf-8")) if character.exists() else None)

    @classmethod
    def from_dict(cls, d: dict, character: dict | None = None) -> "BuildFile":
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
