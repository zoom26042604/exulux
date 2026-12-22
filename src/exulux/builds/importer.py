"""Loads a BuildFile into the Path of Building engine (tree, gems, gear, context)."""
from __future__ import annotations

import json
import re
from xml.sax.saxutils import quoteattr

from ..league import active_league
from ..pob.engine import PobEngine
from ..pob.tree import TreeIndex
from .build_file import BuildFile, parse_gem_text

# inventory_id of the .build file  ->  PoB slot name (see src/Data/InventorySlots.lua)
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
    # PoB stores charms in Flask1 slot_x 2..4, Mobalytics in Charm1 slot_x 0..2
    ("Flask1", 2): "Charm 1",
    ("Flask1", 3): "Charm 2",
    ("Flask1", 4): "Charm 3",
    ("Charm1", 0): "Charm 1",
    ("Charm1", 1): "Charm 2",
    ("Charm1", 2): "Charm 3",
}


def slot_of(entry: dict, tree: TreeIndex) -> str | None:
    """PoB slot of an item of the build. A jewel gives the passive that holds it: {"inventory_id": "Jewel", "node": stringId}."""
    if entry["inventory_id"] == "Jewel":
        node = tree.by_string_id.get(entry.get("node", ""))
        return node and f"Jewel {node}"
    return SLOT_MAP.get((entry["inventory_id"], entry.get("slot_x", 0)))


def _active(entry: dict, level: int) -> bool:
    lo, hi = entry.get("level_interval", [1, 100])
    return lo <= level <= hi


def _active_gems(skill: dict, level: int) -> list[dict]:
    # A support can be a plain id (short form written by PoB)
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
            # note="auto": level not given, calculated later by PoB (see _CONTEXT_LUA)
            auto = "" if gem_level else ' note="auto"'
            gem_xml += f'<Gem gemId={quoteattr(g["id"])} level="{gem_level or 1}" quality="{quality}" enabled="true"{auto}/>'
        groups.append(f'<Skill enabled="true" includeInFullDPS="true">{gem_xml}</Skill>')
    return ('<Skills activeSkillSet="1" defaultGemLevel="characterLevel"><SkillSet id="1">'
            + "".join(groups) + "</SkillSet></Skills>")


def to_pob_xml(b: BuildFile, tree: TreeIndex, level: int = 90) -> tuple[str, list[str]]:
    """Builds the PoB XML (tree + gems). Returns (xml, warnings)."""
    warnings: list[str] = []
    # Before the first ascendancy, a real character only has its class
    class_name, asc_name = tree.ascendancies.get(b.ascendancy, ((b.character or {}).get("class", ""), ""))
    if not class_name:
        warnings.append(f"Unknown ascendancy: {b.ascendancy}")
    hashes = []
    for sid in b.passives:
        if sid in tree.by_string_id:
            hashes.append(tree.by_string_id[sid])
        else:
            warnings.append(f"Unknown passive: {sid}")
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
    if not found then return "unique not found: " .. uniqueName end
    item = new("Item"):Item(found.raw)
  else
    item = new("Item"):Item(poe2_whole(text))
    if not item.base then return "unknown base: " .. (text:match("\n([^\n]+)\n") or text) end
  end
  if not (text and text:find("\nQuality: ")) then item:NormaliseQuality() end -- known quality: keep it
  build.itemsTab:AddItem(item, true)
  local slot = build.itemsTab.slots[slotName]
  if not slot then return "unknown slot: " .. slotName end
  slot:SetSelItemId(item.id)
  build.itemsTab:PopulateSlots()
  build.itemsTab:AddUndoState()
  build.buildFlag = true
  return nil
end
'''


def game_text(text: str) -> str:
    """The game leaves the quality line out when it is 0, where PoB would give the item 20% quality: say it is 0."""
    text = text.replace("\r\n", "\n")
    text = re.sub(r"^(Rarity: \w+\n)\1+", r"\1", text)  # some builds of the web write it twice: PoB would take the second as the name
    if not text.startswith("Item Class:") or re.search(r"^Quality:", text, re.M):
        return text
    head, sep, rest = text.partition("\n--------\n")
    return f"{head}{sep}Quality: +0%\n{rest}" if sep else f"{text}\nQuality: +0%"


def _item_text(entry: dict) -> str:
    """Item text for PoB: base, then numbered mods.

    Lines without a number (`Name: …`, `Quality: 11`, `Implicits: 1`) describe a real item.
    """
    if entry.get("raw"):  # text copied in game or coming from PoB, which PoB reads as is
        return game_text(entry["raw"])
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


# Matches the campaign (resistance penalty, permanent rewards) and the gems to the level.
# PoB's data: build.acts[n].level = level at the end of act n-1.
_CONTEXT_LUA = r'''
return function(rewards)
local level, input = build.characterLevel, build.configTab.input
local actsDone = 0
for n = 2, #build.acts do
  if build.acts[n].level <= level then actsDone = actsDone + 1 end
end
input.resistancePenalty = -10 * actsDone
input.customMods = rewards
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
end
'''


def _rewards_by(level: int) -> list[str]:
    """Permanent rewards of the campaign a character of this level has, without those that ask for a choice."""
    file = active_league().folder / "campaign.json"
    data = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
    done = {a["act"] for a in data.get("acts", []) if a["levels"][1] <= level}
    return [line for r in data.get("rewards", []) if r["act"] in done for line in r.get("mods", [])]


# Real character: its own rewards replace those deduced from the level. Rewards go through PoB's custom mods:
# the way PoB stores them changes from one version to the next.
_CHARACTER_LUA = r'''
return function(penalty, rewards, conditions, enemy, gemCap)
  local input = build.configTab.input
  if enemy then input.enemyIsBoss = enemy end
  -- skill gems no higher than the uncut gems that can drop by then
  if gemCap then
    for _, group in ipairs(build.skillsTab.socketGroupList) do
      for _, gem in ipairs(group.gemList) do
        if gem.gemData and not gem.gemData.grantedEffect.support and gem.level > gemCap then gem.level = gemCap end
      end
      build.skillsTab:ProcessSocketGroup(group)
    end
  end
  if penalty then input.resistancePenalty = penalty end
  input.customMods = rewards
  local own = {}
  for name in conditions:gmatch("%S+") do
    if name:find("^condition") or name:find("^use") then input[name] = true
    elseif name == "RageFull" then input.multiplierRage = 1000 -- PoB keeps it to the maximum
    else own[#own + 1] = name end
  end
  build.configTab:BuildModList()
  for _, name in ipairs(own) do build.configTab.modList:NewMod("Condition:" .. name, "FLAG", true, "Config") end
  build.buildFlag = true
end
'''

# Parts of a skill (its first hit, its shockwave...). PoB counts the first one, often the weak hit that prepares the
# combo. `wanted`: "effect/number" chosen by the player for each skill, or nothing to count the strongest part.
PARTS_LUA = r'''
-- Parts of a skill that deal damage: { key, effect, label, hit, dps }. The engine is left on the part it had.
function poe2_parts(index)
  local group = build.skillsTab.socketGroupList[index]
  local gem = group and group.gemList[1]
  local list = {}
  if not gem or not gem.gemData then return list end
  build.mainSocketGroup, build.buildFlag = index, true
  build.calcsTab:BuildOutput()
  local active, first = group.mainActiveSkill or 1, gem.statSet or {}
  local kept, seen = {}, {}
  for k, v in pairs(first) do kept[k] = v end
  for a, skill in ipairs(group.displaySkillList or {}) do
    local effect = skill.activeEffect.grantedEffect
    if skill.activeEffect.srcInstance == gem and not seen[effect.id] then
      seen[effect.id] = true
      for n, set in ipairs(effect.statSets or {}) do
        group.mainActiveSkill, gem.statSet = a, { [effect.id] = n }
        build.buildFlag = true
        build.calcsTab:BuildOutput()
        local o = build.calcsTab.mainOutput
        local dps = o.CombinedDPS or 0
        if dps > 0 and dps < 1e300 then
          list[#list + 1] = { key = effect.id .. "/" .. n, effect = effect.name, label = set.label or effect.name, active = a,
            hit = o.AverageDamage or 0, dps = dps }
        end
      end
    end
  end
  group.mainActiveSkill, gem.statSet, build.buildFlag = active, kept, true
  return list
end

function poe2_choose_part(index, key)
  local group = build.skillsTab.socketGroupList[index]
  local gem = group and group.gemList[1]
  if not gem or not gem.gemData then return end
  local data, many = gem.gemData, false
  for _, effect in ipairs({ data.grantedEffect, unpack(data.additionalGrantedEffects or {}) }) do
    many = many or #(effect.statSets or {}) > 1
  end
  if not many and not key then return end
  local best
  for _, p in ipairs(poe2_parts(index)) do
    if p.key == key then best = p break end
    if not best or p.dps > best.dps then best = p end
  end
  if not best then return end
  local effect, n = best.key:match("^(.*)/(%d+)$")
  group.mainActiveSkill, gem.statSet = best.active, { [effect] = tonumber(n) }
  build.buildFlag = true
  return best.key
end
'''

# Paths are rebuilt once for all the choices: doing it for each one cost a tenth of a second per build
_SET_ATTRIBUTE_LUA = r'''
return function(nodeId, name)
  local spec = build.spec
  spec:SwitchAttributeNode(nodeId, spec:GetAttributeIndexForNodeId(nodeId, name))
end
'''
_PATHS_LUA = "build.spec:BuildAllDependsAndPaths()"

_ATTRIBUTES = {"Str": "Strength", "Dex": "Dexterity", "Int": "Intelligence"}


def estimate_level(eng: PobEngine, b: BuildFile, tree: TreeIndex) -> int:
    """Minimum level to have all the passives of the build (PoB's estimate)."""
    xml, _ = to_pob_xml(b, tree, level=1)
    eng.load_xml(xml, b.name)
    eng.recalc()
    eng.run("build.characterLevelAutoMode = true; build:EstimatePlayerProgress()")
    return eng.info()["level"]


def _choose_attributes(eng: PobEngine, b: BuildFile, tree: TreeIndex) -> list[str]:
    """Applies the attributes given; spreads the others to cover the requirements."""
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
    eng.run(_PATHS_LUA)

    warnings = []
    if free:
        eng.recalc()
        s = eng.stats()
        main = max(_ATTRIBUTES, key=lambda a: s.get(f"Req{a}", 0))
        count = {a: 0 for a in _ATTRIBUTES} | {main: len(free)}
        for node in free:
            set_attribute(node, _ATTRIBUTES[main])
        eng.run(_PATHS_LUA)
        eng.recalc()
        for a in _ATTRIBUTES:
            while a != main and free and (missing := eng.stats().get(f"Req{a}", 0) - eng.stats().get(a, 0)) > 0:
                for _ in range(min(len(free), max(1, int(missing // 5)))):  # a node gives +5
                    set_attribute(free.pop(), _ATTRIBUTES[a])
                    count[a] += 1
                    count[main] -= 1
                eng.run(_PATHS_LUA)
                eng.recalc()
        split = ", ".join(f"{n} {a}" for a, n in count.items() if n)
        warnings.append(f"Attribute choices missing from the file, deduced from the requirements: {split}")
    else:
        eng.recalc()
    s = eng.stats()
    for a in _ATTRIBUTES:
        if s.get(a, 0) < s.get(f"Req{a}", 0):
            warnings.append(f"Requirement not met: {a} {s.get(a, 0):.0f}/{s[f'Req{a}']:.0f}")
    return warnings


def load_into_engine(eng: PobEngine, b: BuildFile, tree: TreeIndex, level: int | None = None) -> list[str]:
    """Loads the build into PoB. Without `level`: the character's, or else estimated from the passives."""
    if level is None and b.character:
        level = b.character["level"]
    if level is None:
        level = estimate_level(eng, b, tree)
    xml, warnings = to_pob_xml(b, tree, level)
    eng.load_xml(xml, b.name, calculate=False)
    eng.run(_CONTEXT_LUA)("\n".join(_rewards_by(level)))
    if b.character:
        eng.run(_CHARACTER_LUA)(b.character.get("resistancePenalty"), "\n".join(b.character.get("questRewards", [])),
                                 " ".join(b.character.get("conditions", [])), b.character.get("enemy"),
                                 b.character.get("gemCap"))
    known_gem = eng.run("return function(id) return build.data.gemsByGameId[id] ~= nil end")
    for skill in b.skills:
        if _active(skill, level):
            warnings += [f"Gem unknown to PoB, ignored: {g['id']}"
                         for g in _active_gems(skill, level) if not known_gem(g["id"])]
    equip = eng.run(_EQUIP_LUA)
    # The other hand only accepts what goes with the weapon, so weapons come first
    for entry in sorted(b.items, key=lambda e: not e["inventory_id"].startswith("Weapon")):
        if not _active(entry, level):
            continue
        slot = slot_of(entry, tree)
        if not slot:
            warnings.append(f"Slot not supported: {entry['inventory_id']}#{entry.get('slot_x')}")
            continue
        text = _item_text(entry) if entry.get("additional_text") or entry.get("raw") else None
        err = equip(slot, text, entry.get("unique_name"))
        if err:
            warnings.append(f"{slot}: {err}")
    warnings += _choose_attributes(eng, b, tree)  # ends with a recalculation
    if (main := next((s for s in b.skills if _active(s, level)), None)) and \
            eng.run(PARTS_LUA + "return poe2_choose_part")(1, main.get("part")):
        eng.recalc()
    return warnings
