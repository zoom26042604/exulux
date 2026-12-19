"""Import des fichiers `.build` (format "Build Planner" de PoE2 1.0, exporté par
Mobalytics, PoB, maxroll...) vers le moteur Path of Building.

Format source (JSON) :
  ascendancy        : id interne, ex. "Druid1" (= Oracle)
  passives[]        : {id: stringId du nœud, weapon_set?, additional_text?}
  skills[]          : {id: gameId de la gemme, support_skills[], level_interval?}
  inventory_slots[] : {inventory_id, slot_x, unique_name? | additional_text (base + mods)}
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from xml.sax.saxutils import quoteattr

from ..engine.pob import POB_SRC, PobEngine

TREE_VERSION = "1_0"

# inventory_id du fichier .build  ->  nom de slot PoB (cf. src/Data/InventorySlots.lua)
SLOT_MAP: dict[tuple[str, int], str] = {
    ("Weapon1", 0): "Weapon 1",
    ("Offhand1", 0): "Weapon 2",
    ("Weapon2", 0): "Weapon 1 Swap",
    ("Offhand2", 0): "Weapon 2 Swap",
    ("Helm1", 0): "Helmet",
    ("BodyArmour1", 0): "Body Armour",
    ("Gloves1", 0): "Gloves",
    ("Boots1", 0): "Boots",
    ("Amulet1", 0): "Amulet",
    ("Ring1", 0): "Ring 1",
    ("Ring2", 0): "Ring 2",
    ("Belt1", 0): "Belt",
    ("Flask1", 0): "Flask 1",
    ("Flask1", 1): "Flask 2",
    # PoB range les charmes dans Flask1 slot_x 2..4, Mobalytics dans Charm1 slot_x 0..2
    ("Flask1", 2): "Charm 1",
    ("Flask1", 3): "Charm 2",
    ("Flask1", 4): "Charm 3",
    ("Charm1", 0): "Charm 1",
    ("Charm1", 1): "Charm 2",
    ("Charm1", 2): "Charm 3",
}


@dataclass
class BuildFile:
    name: str
    author: str
    link: str
    ascendancy: str
    passives: list[str]
    skills: list[dict]
    items: list[dict]
    raw: dict = field(repr=False, default_factory=dict)

    @classmethod
    def load(cls, path: str | Path) -> "BuildFile":
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        seen: dict[str, None] = {}
        for p in d.get("passives", []):
            seen.setdefault(p["id"], None)  # le fichier peut contenir des doublons
        return cls(
            name=d.get("name", "").strip(),
            author=d.get("author", ""),
            link=d.get("link", ""),
            ascendancy=d.get("ascendancy", ""),
            passives=list(seen),
            skills=d.get("skills", []),
            items=d.get("inventory_slots", []),
            raw=d,
        )


class TreeIndex:
    """Index de l'arbre passif PoB : stringId -> hash numérique, ascendances."""

    def __init__(self, version: str = TREE_VERSION):
        t = json.loads((POB_SRC / "TreeData" / version / "tree.json").read_text(encoding="utf-8"))
        self.by_string_id = {n["stringId"]: int(k) for k, n in t["nodes"].items() if "stringId" in n}
        self.nodes = t["nodes"]
        self.ascendancies: dict[str, tuple[str, str]] = {}  # "Druid1" -> ("Druid", "Oracle")
        self.class_int_id: dict[str, int] = {}  # "Druid" -> 11
        for c in t["classes"]:
            self.class_int_id[c["name"]] = c.get("integerId", 0)
            for a in c.get("ascendancies", []):
                self.ascendancies[a["internalId"]] = (c["name"], a["id"])


def _skills_xml(skills: list[dict], level: int) -> str:
    groups = []
    for s in skills:
        lo, hi = s.get("level_interval", [1, 100])
        if not lo <= level <= hi:
            continue
        gems = [s["id"]] + [
            sup["id"] for sup in s.get("support_skills", [])
            if sup.get("level_interval", [1, 100])[0] <= level
        ]
        gem_xml = "".join(
            f'<Gem gemId={quoteattr(g)} level="20" quality="0" enabled="true"/>' for g in gems
        )
        groups.append(f'<Skill enabled="true" includeInFullDPS="true">{gem_xml}</Skill>')
    return '<Skills activeSkillSet="1"><SkillSet id="1">' + "".join(groups) + "</SkillSet></Skills>"


def to_pob_xml(b: BuildFile, tree: TreeIndex, level: int = 90) -> tuple[str, list[str]]:
    """Construit le XML PoB (arbre + gemmes). Retourne (xml, avertissements)."""
    warnings: list[str] = []
    class_name, asc_name = tree.ascendancies.get(b.ascendancy, ("", ""))
    if not class_name:
        warnings.append(f"Ascendance inconnue : {b.ascendancy}")
    hashes = []
    for sid in b.passives:
        if sid in tree.by_string_id:
            hashes.append(tree.by_string_id[sid])
        else:
            warnings.append(f"Nœud passif inconnu : {sid}")
    xml = (
        f'<PathOfBuilding2><Build level="{level}" className={quoteattr(class_name)} '
        f'ascendClassName={quoteattr(asc_name)} targetVersion="0_1" mainSocketGroup="1"/>'
        f'<Tree activeSpec="1"><Spec treeVersion="{TREE_VERSION}" '
        f'classInternalId="{tree.class_int_id.get(class_name, "")}" ascendancyInternalId={quoteattr(b.ascendancy)} '
        f'nodes="{",".join(map(str, sorted(set(hashes))))}" masteryEffects=""/></Tree>'
        f"{_skills_xml(b.skills, level)}"
        "<Items/><Config/></PathOfBuilding2>"
    )
    return xml, warnings


_EQUIP_LUA = r'''
return function(slotName, text, uniqueName)
  local item
  if uniqueName then
    local found
    for name, it in pairs(main.uniqueDB.list) do
      if name == uniqueName or name:sub(1, #uniqueName + 2) == uniqueName .. ", " then found = it break end
    end
    if not found then return "unique introuvable: " .. uniqueName end
    item = new("Item"):Item(found.raw)
  else
    item = new("Item"):Item(text)
    if not item.base then return "base inconnue: " .. (text:match("\n([^\n]+)\n") or text) end
  end
  item:NormaliseQuality()
  build.itemsTab:AddItem(item, true)
  local slot = build.itemsTab.slots[slotName]
  if not slot then return "slot inconnu: " .. slotName end
  slot:SetSelItemId(item.id)
  build.itemsTab:PopulateSlots()
  build.itemsTab:AddUndoState()
  build.buildFlag = true
  return nil
end
'''


def _item_text(entry: dict) -> str:
    lines = entry["additional_text"].split("\n")
    base = lines[0].strip()
    mods = [l.split(". ", 1)[1] if l[:1].isdigit() and ". " in l else l for l in lines[1:]]
    rarity = "RARE" if len(mods) > 2 else "MAGIC" if mods else "NORMAL"
    head = [f"Rarity: {rarity}", "Imported Item", base] if rarity == "RARE" else [f"Rarity: {rarity}", base]
    return "\n".join(head + mods)


def load_into_engine(eng: PobEngine, b: BuildFile, tree: TreeIndex, level: int = 90) -> list[str]:
    xml, warnings = to_pob_xml(b, tree, level)
    eng.load_xml(xml, b.name)
    equip = eng.run(_EQUIP_LUA)
    for entry in b.items:
        lo, hi = entry.get("level_interval", [1, 100])
        if not lo <= level <= hi:
            continue
        slot = SLOT_MAP.get((entry["inventory_id"], entry.get("slot_x", 0)))
        if not slot:
            warnings.append(f"Slot non géré : {entry['inventory_id']}#{entry.get('slot_x')}")
            continue
        text = None if entry.get("unique_name") else _item_text(entry)
        err = equip(slot, text, entry.get("unique_name"))
        if err:
            warnings.append(f"{slot}: {err}")
    eng.recalc()
    return warnings
