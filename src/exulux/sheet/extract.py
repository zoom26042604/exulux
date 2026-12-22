"""Reads from PoB what the sheet shows: stats, items, gems, tree."""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

from ..builds.build_file import BuildFile
from ..builds.importer import SLOT_MAP
from ..builds.rolls import ROLLS_LUA
from ..builds.runes import RUNES_LUA
from ..builds.tiers import TIERS_LUA
from ..paths import POB_SRC
from ..pob import PobEngine
from ..pob.tree import TreeIndex

STATS = ["CombinedDPS", "TotalDPS", "PoisonDPS", "Life", "EnergyShield", "Mana", "Spirit", "SpiritUnreserved",
         "TotalEHP", "FireResist", "ColdResist", "LightningResist", "ChaosResist", "Armour", "Evasion",
         "CritChance", "Speed", "Str", "Dex", "Int", "ReqStr", "ReqDex", "ReqInt",
         # the rest of the game's character panel
         "LifeUnreserved", "LifeRegenRecovery", "ManaUnreserved", "ManaRegenRecovery", "EnergyShieldRecharge",
         "EnergyShieldRechargeDelay", "Rage", "MaximumRage", "Ward", "PhysicalDamageReduction", "EvadeChance", "BlockChance",
         "SpellBlockChance", "DeflectChance", "DeflectEffect", "StunThreshold", "AilmentThreshold", "StunAvoidChance",
         "AverageDamage", "CritMultiplier", "HitChance", "AreaOfEffectRadiusMetres", "ManaCost", "ManaPerSecondCost",
         "EnduranceChargesMax", "FrenzyChargesMax", "PowerChargesMax", "EffectiveMovementSpeedMod", "PresenceRadiusMetres",
         "CharmLimit", "EffectiveLootRarityMod", "SelfFreezeDuration", "SelfShockDuration", "SelfIgniteDuration",
         "SelfChillEffect", "SelfPoisonDuration", "SelfBleedDuration", "EHPSurvivalTime"]

# Numbers of an item as its tooltip shows them. Needs TIERS_LUA and ROLLS_LUA before it
ITEM_LUA = r'''
-- Armour, Evasion and Energy Shield of the item, as shown in game. The base value is fixed; the total also counts the
-- quality and the modifiers, so it is given again with every modifier at the bottom and at the top of its range.
function poe2_defences(item)
  local d, out = item.armourData or {}, {}
  local rolls, tiers = poe2_rolls(item), poe2_tiers(item, item.explicitModLines or {})
  local function at(side)
    local ok, made = pcall(function()
      local copy = new("Item"):Item(item:BuildRaw())
      for i, l in ipairs(copy.explicitModLines) do
        local r, t = rolls[i], tiers[i] and tiers[i].mods
        if t and #t == 1 and t[1].range and t[1].range:find("%(") then
          -- the range of the tier the page shows
          l.line, l.range = itemLib.applyRange(t[1].range, side == "min" and 0 or 1), nil
        elseif r and r.known then
          local values = {}
          for n, x in ipairs(r.rolls) do values[n] = x[side] or x.value end
          l.line, l.range = poe2_set_rolls(r.line, values), nil
        end
      end
      return new("Item"):Item(copy:BuildRaw())
    end)
    return ok and made.armourData or d
  end
  local low, high, base = at("min"), at("max"), item.base and item.base.armour or {}
  for _, k in ipairs({ "Armour", "Evasion", "EnergyShield" }) do
    if (d[k] or 0) > 0 then
      out[k] = { value = d[k], base = base[k], low = low[k], high = high[k] }
    end
  end
  return next(out) and out or nil
end
-- Damage, critical hit chance and attack speed of a weapon, as its tooltip shows them. `up`: changed by its modifiers
function poe2_weapon(item)
  local w, b = item.weaponData and item.weaponData[1], item.base and item.base.weapon
  if not w or not b then return nil end
  local out = { crit = w.CritChance, critUp = w.CritChance ~= b.CritChanceBase, aps = w.AttackRate,
                apsUp = w.AttackRate ~= b.AttackRateBase, dps = w.TotalDPS, damage = setmetatable({}, { __jsontype = "array" }) }
  for _, kind in ipairs({ "Physical", "Fire", "Cold", "Lightning", "Chaos" }) do
    if (w[kind .. "Max"] or 0) > 0 then
      out.damage[#out.damage + 1] = { kind = kind, min = w[kind .. "Min"], max = w[kind .. "Max"],
        up = kind ~= "Physical" or w.PhysicalMin ~= b.PhysicalMin or w.PhysicalMax ~= b.PhysicalMax }
    end
  end
  return out
end
'''

_STAGE_LUA = TIERS_LUA + ROLLS_LUA + RUNES_LUA + ITEM_LUA + r'''
local json = require "dkjson"
local function arr(t) return setmetatable(t, { __jsontype = "array" }) end
local out = { items = arr{}, skills = arr{}, nodes = arr{} }

local function lines(list)
  local r = arr{}
  for _, l in ipairs(list or {}) do r[#r + 1] = poe2_shown(l) end
  return r
end
local function withTiers(item)
  local r, tiers, rolls = arr{}, poe2_tiers(item, item.explicitModLines or {}), poe2_rolls(item)
  for i, l in ipairs(item.explicitModLines or {}) do
    local t = tiers[i] or {}
    r[i] = rolls[i]
    r[i].affixes, r[i].above = t.mods and arr(t.mods), t.above
  end
  return r
end
for slotName, slot in pairs(build.itemsTab.slots) do
  local item = build.itemsTab.items[slot.selItemId]
  if item and (not slot.nodeId or build.spec.allocNodes[slot.nodeId]) then
    local fixed = lines(item.runeModLines) -- runes are shown with the implicits, without a tier
    for _, l in ipairs(lines(item.implicitModLines)) do fixed[#fixed + 1] = l end
    out.items[#out.items + 1] = { slot = slotName, name = item.title or item.name, base = item.baseName,
      rarity = item.rarity, level = item.requirements and item.requirements.level,
      implicits = fixed, mods = withTiers(item), sockets = poe2_sockets(item), defences = poe2_defences(item), weapon = poe2_weapon(item),
      quality = item.base and item.base.quality and (item.quality or 0) or nil,
      class = item.base and item.base.type, itemLevel = item.itemLevel,
      needs = item.requirements and { str = item.requirements.strMod, dex = item.requirements.dexMod, int = item.requirements.intMod },
      runeLines = #lines(item.runeModLines) }
  end
end

for _, group in ipairs(build.skillsTab.socketGroupList) do
  if not group.source then
    local gems = arr{}
    for _, gem in ipairs(group.gemList) do
      if gem.gemData then gems[#gems + 1] = { name = gem.gemData.name, level = gem.level, quality = gem.quality } end
    end
    if #gems > 0 then out.skills[#out.skills + 1] = gems end
  end
end

for id, node in pairs(build.spec.allocNodes) do
  if node.type ~= "ClassStart" and node.type ~= "AscendClassStart" then
    local stats = arr{}
    for _, s in ipairs(node.sd or {}) do stats[#stats + 1] = s end
    out.nodes[#out.nodes + 1] = { id = id, name = node.dn, stats = stats, icon = node.icon }
  end
end
local main = build.calcsTab.mainEnv.player.mainSkill
out.mainSkill = main and main.activeEffect.grantedEffect.name
return json.encode(out)
'''

_GEM_LUA = r'''
local json = require "dkjson"
return function(name)
  local gem, first
  for id, g in pairs(build.data.gems) do
    if g.name == name then
      local rank = (g.uniqueTriggered and "1" or "0") .. id  -- several gems can have one name: never the one a unique triggers
      if not first or rank < first then gem, first = g, rank end
    end
  end
  if not gem then return end
  local e = gem.grantedEffect
  return json.encode({ name = name, icon = e.icon, text = e.description, tags = gem.tagString,
    support = e.support and true or false, str = gem.reqStr, dex = gem.reqDex, int = gem.reqInt })
end
'''

_TREE_LUA = r'''
local json = require "dkjson"
local out = {}
for id, n in pairs(build.spec.tree.nodes) do
  if n.x and n.y and n.type ~= "OnlyImage" and n.type ~= "Mastery" then
    local links = setmetatable({}, { __jsontype = "array" })
    for _, c in ipairs(n.connections or {}) do links[#links + 1] = { c.id, c.orbit } end
    out[#out + 1] = { id = id, x = n.x, y = n.y, type = n.type, name = n.dn, stats = n.sd, asc = n.ascendancyName,
      g = n.g, o = n.o, gx = n.group and n.group.x, gy = n.group and n.group.y, links = links,
      hidden = n.unlockConstraint and true or nil }
  end
end
return json.encode({ nodes = out, radii = build.spec.tree.orbitRadii, scale = build.spec.tree.scaleImage or 1 })
'''

# Import warnings, reworded for the interface
_NOTES = [
    (r"Gem unknown to PoB, ignored: .*/(?:SupportGem|SkillGem)?(.+)", r"Path of Building does not have the gem “\1” yet, so it is left out."),
    (r"(.+): unique not found: (.+)", r"Path of Building does not have \2 yet. The \1 slot is empty in these numbers, so damage is unreliable."),
    (r"Attribute choices missing from the file, deduced from the requirements: (.+)", r"The build file does not say which attribute each travel node takes. We chose \1 from gem and item requirements."),
    (r"Requirement not met: (\w+) (\d+)/(\d+)", r"\1 is \2 but the gear and gems need \3. Jewels and runes are not in the file, so the rest has to come from them."),
]


def _note(warning: str) -> str:
    for pattern, text in _NOTES:
        if re.fullmatch(pattern, warning):
            return re.sub(pattern, text, warning)
    return warning


def loaded(eng: PobEngine, b: BuildFile, warnings: list[str]) -> dict:
    """Data of the build just loaded into PoB."""
    data = json.loads(eng.run(_STAGE_LUA))
    data["nodes"].sort(key=lambda n: n["id"])  # Lua does not guarantee the order
    data["items"].sort(key=lambda i: i["slot"])
    data["level"] = eng.info()["level"]
    data["class"], data["ascendancy"] = eng.info()["class"], eng.info()["ascendancy"]
    if data["ascendancy"] == "None":  # character that has not chosen yet
        data["ascendancy"] = None
    data["stats"] = {k: round(v, 2) for k, v in eng.stats(STATS).items() if math.isfinite(v)}
    for k in ("FireResist", "ColdResist", "LightningResist", "ChaosResist"):  # PoB has no key for the maximum: only what is missing to reach it
        if missing := eng.stats(["Missing" + k]):
            data["stats"][k + "Max"] = data["stats"][k] + missing["Missing" + k]
    data["notes"] = [_note(w) for w in warnings]
    filled = {i["slot"] for i in data["items"]}
    for e in b.items:  # uniques PoB does not know: shown anyway, without their mods
        slot = SLOT_MAP.get((e["inventory_id"], e.get("slot_x", 0)))
        if e.get("unique_name") and slot and slot not in filled:
            data["items"].append({"slot": slot, "name": e["unique_name"], "base": "", "rarity": "UNIQUE",
                                  "implicits": [], "mods": [], "missing": True})
    return data


def gem(eng: PobEngine, name: str) -> dict | None:
    raw = eng.run(_GEM_LUA)(name)
    return json.loads(raw) if raw else None


def _edge(a: dict, b: dict, orbit: int, radii: list[float], scale: float) -> list[float]:
    """Shape of a link: [x1,y1,x2,y2] or arc [cx,cy,radius,angle1,angle2] (see PassiveTree:BuildConnector)."""
    if orbit and abs(orbit) < len(radii):
        r = radii[abs(orbit)] * scale
        dx, dy = b["x"] - a["x"], b["y"] - a["y"]
        dist = math.hypot(dx, dy)
        if not 0 < dist < 2 * r:
            return [a["x"], a["y"], b["x"], b["y"]]
        perp = math.sqrt(r * r - dist * dist / 4) * (1 if orbit > 0 else -1)
        cx, cy = a["x"] + dx / 2 + perp * dy / dist, a["y"] + dy / 2 - perp * dx / dist
    elif orbit == 0 and a.get("g") == b.get("g") and a.get("o") == b.get("o") and a.get("o"):
        cx, cy = a["gx"] * scale, a["gy"] * scale
        r = math.hypot(a["x"] - cx, a["y"] - cy)
    else:
        return [a["x"], a["y"], b["x"], b["y"]]
    a1, a2 = math.atan2(a["y"] - cy, a["x"] - cx), math.atan2(b["y"] - cy, b["x"] - cx)
    if (a2 - a1) % (2 * math.pi) > math.pi:
        a1, a2 = a2, a1
    return [cx, cy, r, a1, a2]


def passive_tree(eng: PobEngine) -> dict:
    """Geometry of the whole tree, shared by all builds."""
    raw = json.loads(eng.run(_TREE_LUA))
    nodes = {n["id"]: n for n in raw["nodes"]}
    edges, seen = [], set()
    for n in nodes.values():
        for other, orbit in n["links"]:
            m = nodes.get(other)
            key = (min(n["id"], other), max(n["id"], other))
            if not m or key in seen or m.get("asc") != n.get("asc") or "ClassStart" in (n["type"], m["type"]):
                continue
            seen.add(key)
            shape = [round(v, 3 if i > 2 else 1) for i, v in enumerate(_edge(n, m, orbit, raw["radii"], raw["scale"]))]
            edges.append([n["id"], other, shape])
    return {
        "nodes": {i: [round(n["x"]), round(n["y"]), n["type"], n["name"], n.get("stats") or [], n.get("asc"),
                      1 if n.get("hidden") else 0] for i, n in nodes.items()},
        "edges": edges,
    }


def icon_sources(tree: TreeIndex, passives: str = "skills_") -> dict[str, tuple[Path, int | list[int]]]:
    """Picture name -> (texture file, position): passives, gems, frames and artwork. `passives`: files of their icons."""
    folder = POB_SRC / "TreeData" / tree.version
    coords = json.loads((folder / "tree.json").read_text(encoding="utf-8"))["ddsCoords"]
    sources = {}
    for file, entries in coords.items():
        if file.startswith((passives, "group-background_", "ascendancy-background_", "mastery-active-effect_")):
            sources |= {name: (folder / file, where) for name, where in entries.items()}
    folder = POB_SRC / "Data" / "Skills"
    text = (folder / "SkillAssets.lua").read_text(encoding="utf-8")
    for block in re.finditer(r'\["(gem-icons[^"]+)"\]=\{(.*?)\n\t\t\}', text, re.DOTALL):
        for name, i in re.findall(r'\["([^"]+)"\]=(\d+)', block[2]):
            sources.setdefault(name, (folder / block[1], int(i)))
    return sources
