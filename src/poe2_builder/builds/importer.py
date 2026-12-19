"""Charge un BuildFile dans le moteur Path of Building (arbre, gemmes, équipement, contexte)."""
from __future__ import annotations

import re
from xml.sax.saxutils import quoteattr

from ..pob.engine import PobEngine
from ..pob.tree import TreeIndex
from .build_file import BuildFile, parse_gem_text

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


def _active(entry: dict, level: int) -> bool:
    lo, hi = entry.get("level_interval", [1, 100])
    return lo <= level <= hi


def _active_gems(skill: dict, level: int) -> list[dict]:
    # Un support peut être un simple id (forme courte écrite par PoB)
    supports = [{"id": x} if isinstance(x, str) else x for x in skill.get("support_skills", [])]
    return [skill] + [x for x in supports if _active(x, level)]


def _skills_xml(skills: list[dict], level: int) -> str:
    groups = []
    for s in skills:
        if not _active(s, level):
            continue
        gem_xml = ""
        for g in _active_gems(s, level):
            gem_level, quality = parse_gem_text(g.get("additional_text"))
            # note="auto" : niveau non précisé, calculé ensuite par PoB (cf. _CONTEXT_LUA)
            auto = "" if gem_level else ' note="auto"'
            gem_xml += f'<Gem gemId={quoteattr(g["id"])} level="{gem_level or 1}" quality="{quality}" enabled="true"{auto}/>'
        groups.append(f'<Skill enabled="true" includeInFullDPS="true">{gem_xml}</Skill>')
    return ('<Skills activeSkillSet="1" defaultGemLevel="characterLevel"><SkillSet id="1">'
            + "".join(groups) + "</SkillSet></Skills>")


def to_pob_xml(b: BuildFile, tree: TreeIndex, level: int = 90) -> tuple[str, list[str]]:
    """Construit le XML PoB (arbre + gemmes). Retourne (xml, avertissements)."""
    warnings: list[str] = []
    # Avant la première ascendance, un personnage réel n'a que sa classe
    class_name, asc_name = tree.ascendancies.get(b.ascendancy, ((b.character or {}).get("class", ""), ""))
    if not class_name:
        warnings.append(f"Ascendance inconnue : {b.ascendancy}")
    hashes = []
    for sid in b.passives:
        if sid in tree.by_string_id:
            hashes.append(tree.by_string_id[sid])
        else:
            warnings.append(f"Nœud passif inconnu : {sid}")
    weapon_sets = "".join(
        f'<WeaponSet{n} nodes="{",".join(str(tree.by_string_id[i]) for i, w in b.weapon_sets.items() if w == n and i in tree.by_string_id)}"/>'
        for n in sorted(set(b.weapon_sets.values()))
    )
    xml = (
        f'<PathOfBuilding2><Build level="{level}" className={quoteattr(class_name)} '
        f'ascendClassName={quoteattr(asc_name)} targetVersion="0_1" mainSocketGroup="1"/>'
        f'<Tree activeSpec="1"><Spec treeVersion="{tree.version}" '
        f'classInternalId="{tree.class_int_id.get(class_name, "")}" ascendancyInternalId={quoteattr(b.ascendancy)} '
        f'nodes="{",".join(map(str, sorted(set(hashes))))}" masteryEffects="">{weapon_sets}</Spec></Tree>'
        f"{_skills_xml(b.skills, level)}"
        "<Items/><Config/></PathOfBuilding2>"
    )
    return xml, warnings


_EQUIP_LUA = r'''
return function(slotName, text, uniqueName)
  local item
  if uniqueName and not text then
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
  if not (text and text:find("\nQuality: ")) then item:NormaliseQuality() end -- qualité connue : on la garde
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
    """Texte d'objet pour PoB : base, puis mods numérotés.

    Les lignes sans numéro (`Name: …`, `Quality: 11`, `Implicits: 1`) décrivent un objet réel.
    """
    if entry.get("raw"):  # texte copié en jeu ou venu de PoB, que PoB lit tel quel
        return entry["raw"]
    base, *lines = [l.strip() for l in entry["additional_text"].split("\n")]
    name, mods, count = entry.get("unique_name"), [], 0
    for l in lines:
        if l.startswith("Name: "):
            name = l[6:]
        elif m := re.match(r"\d+\. (.+)", l):
            mods.append(m[1])
            count += 1
        else:
            mods.append(l)
    rarity = "UNIQUE" if entry.get("unique_name") else "RARE" if count > 2 else "MAGIC" if count else "NORMAL"
    titled = rarity in ("UNIQUE", "RARE")
    return "\n".join([f"Rarity: {rarity}", *([name or "Imported Item"] if titled else []), base, *mods])


# Aligne la campagne (pénalité de résistance, récompenses de quête) et les gemmes sur le
# niveau, à partir des données de PoB : build.acts[n].level = niveau de fin de l'acte n-1.
_CONTEXT_LUA = r'''
local level, input = build.characterLevel, build.configTab.input
local actsDone = 0
for n = 2, #build.acts do
  if build.acts[n].level <= level then actsDone = actsDone + 1 end
end
input.resistancePenalty = -10 * actsDone
for _, quest in ipairs(data.questRewards) do
  if quest.useConfig and quest.Stat then
    input["quest" .. quest.Description .. quest.Area .. quest.Info] = quest.AreaLevel <= level
  end
end
build.configTab:BuildModList()
for _, group in ipairs(build.skillsTab.socketGroupList) do
  for _, gem in ipairs(group.gemList) do
    if gem.note == "auto" then
      gem.note = nil
      if gem.gemData then gem.level = build.skillsTab:ProcessGemLevel(gem.gemData) end
    end
  end
  build.skillsTab:ProcessSocketGroup(group)
end
'''

# Personnage réel : ses récompenses remplacent celles que PoB déduit du niveau. Elles passent par
# les mods libres de PoB, car sa liste de quêtes peut être en retard sur le jeu.
_CHARACTER_LUA = r'''
return function(penalty, rewards, conditions)
  local input = build.configTab.input
  for _, quest in ipairs(data.questRewards) do
    if quest.useConfig then
      input["quest" .. quest.Description .. quest.Area .. quest.Info] = quest.Options and "None" or false
    end
  end
  if penalty then input.resistancePenalty = penalty end
  input.customMods = rewards
  for name in conditions:gmatch("%S+") do input[name] = true end
  build.configTab:BuildModList()
  build.buildFlag = true
end
'''

_SET_ATTRIBUTE_LUA = r'''
return function(nodeId, name)
  local spec = build.spec
  spec:SwitchAttributeNode(nodeId, spec:GetAttributeIndexForNodeId(nodeId, name))
  spec:BuildAllDependsAndPaths()
end
'''

_ATTRIBUTES = {"Str": "Strength", "Dex": "Dexterity", "Int": "Intelligence"}


def estimate_level(eng: PobEngine, b: BuildFile, tree: TreeIndex) -> int:
    """Niveau minimal pour avoir tous les passifs du build (estimation de PoB)."""
    xml, _ = to_pob_xml(b, tree, level=1)
    eng.load_xml(xml, b.name)
    eng.recalc()
    eng.run("build.characterLevelAutoMode = true; build:EstimatePlayerProgress()")
    return eng.info()["level"]


def _choose_attributes(eng: PobEngine, b: BuildFile, tree: TreeIndex) -> list[str]:
    """Applique les attributs précisés ; répartit les autres pour couvrir les prérequis."""
    set_attribute = eng.run(_SET_ATTRIBUTE_LUA)
    free = []
    for sid in b.passives:
        node = tree.by_string_id.get(sid)
        if node is None or not tree.nodes[str(node)].get("isAttribute"):
            continue
        if sid in b.attributes:
            set_attribute(node, b.attributes[sid])
        else:
            free.append(node)
    eng.recalc()

    warnings = []
    if free:
        s = eng.stats()
        main = max(_ATTRIBUTES, key=lambda a: s.get(f"Req{a}", 0))
        count = {a: 0 for a in _ATTRIBUTES} | {main: len(free)}
        for node in free:
            set_attribute(node, _ATTRIBUTES[main])
        eng.recalc()
        for a in _ATTRIBUTES:
            while a != main and free and (missing := eng.stats().get(f"Req{a}", 0) - eng.stats().get(a, 0)) > 0:
                for _ in range(min(len(free), max(1, int(missing // 5)))):  # un nœud donne +5
                    set_attribute(free.pop(), _ATTRIBUTES[a])
                    count[a] += 1
                    count[main] -= 1
                eng.recalc()
        split = ", ".join(f"{n} {a}" for a, n in count.items() if n)
        warnings.append(f"Choix d'attribut absents du fichier, déduits des prérequis : {split}")
    s = eng.stats()
    for a in _ATTRIBUTES:
        if s.get(a, 0) < s.get(f"Req{a}", 0):
            warnings.append(f"Prérequis non atteint : {a} {s.get(a, 0):.0f}/{s[f'Req{a}']:.0f}")
    return warnings


def load_into_engine(eng: PobEngine, b: BuildFile, tree: TreeIndex, level: int | None = None) -> list[str]:
    """Charge le build dans PoB. Sans `level` : celui du personnage, sinon estimé d'après les passifs."""
    if level is None and b.character:
        level = b.character["level"]
    if level is None:
        level = estimate_level(eng, b, tree)
    xml, warnings = to_pob_xml(b, tree, level)
    eng.load_xml(xml, b.name)
    eng.run(_CONTEXT_LUA)
    if b.character:
        eng.run(_CHARACTER_LUA)(b.character.get("resistancePenalty"), "\n".join(b.character.get("questRewards", [])),
                                 " ".join(b.character.get("conditions", [])))
    known_gem = eng.run("return function(id) return build.data.gemsByGameId[id] ~= nil end")
    for skill in b.skills:
        if _active(skill, level):
            warnings += [f"Gemme inconnue de PoB, ignorée : {g['id']}"
                         for g in _active_gems(skill, level) if not known_gem(g["id"])]
    equip = eng.run(_EQUIP_LUA)
    for entry in b.items:
        if not _active(entry, level):
            continue
        slot = SLOT_MAP.get((entry["inventory_id"], entry.get("slot_x", 0)))
        if not slot:
            warnings.append(f"Slot non géré : {entry['inventory_id']}#{entry.get('slot_x')}")
            continue
        text = _item_text(entry) if entry.get("additional_text") or entry.get("raw") else None
        err = equip(slot, text, entry.get("unique_name"))
        if err:
            warnings.append(f"{slot}: {err}")
    warnings += _choose_attributes(eng, b, tree)
    return warnings
