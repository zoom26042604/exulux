"""Workshop: every gem, unique and base known to PoB, and what each would change for the character loaded in the engine."""
from __future__ import annotations

import json

from ..builds.importer import PARTS_LUA
from ..builds.rolls import ROLLS_LUA
from ..pob import PobEngine
from .advisor import GAIN_LUA, call

_LUA = ROLLS_LUA + PARTS_LUA + GAIN_LUA + r'''
local W = {}

local function weapons(e)
  local out = arr()
  for k in pairs(e.weaponTypes or {}) do out[#out + 1] = k end
  table.sort(out)
  return out
end

-- Attributes for the lowest gem level the game gives
local function needs(g, first)
  local out = setmetatable({}, { __jsontype = "object" })
  for k, multi in pairs({ Str = g.reqStr, Dex = g.reqDex, Int = g.reqInt }) do
    local n = calcLib.getGemStatRequirement(first.levelRequirement or 0, multi or 0, false)
    if n > 0 then out[k] = n end
  end
  return out
end

-- Gems a player can socket. `from`: level of the character that can use it.
-- A skill gem of tier N needs at least an uncut gem of level N, and that level sets the requirement.
function W.gems()
  local out = arr()
  for _, g in pairs(build.data.gems) do
    local e = g.grantedEffect
    if g.gameId and e and not e.hidden and not g.uniqueTriggered then
      local first = not e.support and e.levels[math.max(g.Tier or 1, 1)]
      out[#out + 1] = { name = g.name, support = e.support and true or false, icon = e.icon, text = e.description, tags = g.tagString,
        str = g.reqStr, dex = g.reqDex, int = g.reqInt, tier = g.Tier, family = g.gemFamily, lineage = g.tags.lineage,
        meta = (g.tagString or ""):find("Meta") and true or nil, from = first and first.levelRequirement or nil,
        spirit = first and first.spiritReservationFlat or nil, weapons = weapons(e), needs = first and needs(g, first) or nil }
    end
  end
  table.sort(out, function(a, b) return a.name < b.name end)
  return json.encode(out)
end

local function supported(group, gem)
  for _, skill in ipairs(group.displaySkillList or {}) do
    if calcLib.canGrantedEffectSupportActiveSkill(gem.grantedEffect, skill) then return true end
  end
  return false
end

-- Makes skill number `index` the main one, so that the damage is its own
local function focus(index)
  local group = build.skillsTab.socketGroupList[index]
  if not group then return end
  build.mainSocketGroup, build.skillsTab.displayGroup, build.buildFlag = index, group, true
  build.calcsTab:BuildOutput()
  return group
end

-- `part`: the part of the skill to count, or nothing for the strongest
function W.skill(index, part)
  if not build.skillsTab.socketGroupList[index] then return end
  local parts = arr(poe2_parts(index))
  local counted = poe2_choose_part(index, part)
  local group = focus(index)
  local o, misfit = build.calcsTab.mainOutput, arr()
  for i, gem in ipairs(group.gemList) do
    if i > 1 and gem.gemData and gem.gemData.grantedEffect.support and not supported(group, gem.gemData) then misfit[#misfit + 1] = gem.gemData.name end
  end
  return json.encode({ dps = finite(o.CombinedDPS), ehp = finite(o.TotalEHP), mana = finite(o.ManaCost), spirit = finite(o.SpiritUnreserved),
    level = group.gemList[1] and group.gemList[1].level, misfit = misfit, parts = parts, part = counted })
end

-- Names of the supports that work with skill number `index`
function W.fitting(index)
  local group, out = focus(index), arr()
  if not group then return json.encode(out) end
  for _, g in pairs(build.data.gems) do
    if g.gameId and g.grantedEffect.support and not g.grantedEffect.hidden and not g.uniqueTriggered and supported(group, g) then out[#out + 1] = g.name end
  end
  table.sort(out)
  return json.encode(out)
end

-- Every support that works with skill number `index`, most useful first. `without`: support to leave out (the socket being filled)
function W.supports(index, without, weight, part)
  poe2_choose_part(index, part)
  local group = focus(index)
  if not group then return end
  local families = {}
  for i = #group.gemList, 2, -1 do
    local data = group.gemList[i].gemData
    if data and data.name == without then table.remove(group.gemList, i) elseif data and data.gemFamily then families[data.gemFamily] = data.name end
  end
  build.buildFlag = true
  build.calcsTab:BuildOutput()
  local calc, base = build.calcsTab:GetMiscCalculator()
  local from, list = { CombinedDPS = base.CombinedDPS, TotalEHP = base.TotalEHP }, arr()
  for id, g in pairs(build.data.gems) do
    if g.gameId and g.grantedEffect.support and not g.grantedEffect.hidden and not g.uniqueTriggered and ((g.Tier or 0) > 0 or g.tags.lineage) -- the others were retired in 1.0
      and supported(group, g) then
      local entry = { name = g.name, clash = families[g.gemFamily or ""], dps = 0, ehp = 0, score = 0 }
      if not entry.clash then
        table.insert(group.gemList, { nameSpec = g.name, level = 1, quality = 0, enabled = true, enableGlobal1 = true, count = 1,
          gemId = id, gemData = g, gemFamily = g.gemFamily })
        local ok, out = pcall(calc, {})
        table.remove(group.gemList)
        if ok then for k, v in pairs(gain(from, out, weight)) do entry[k] = v end else entry.failed = true end
      end
      list[#list + 1] = entry
    end
  end
  table.sort(list, function(a, b) return a.score == b.score and a.name < b.name or a.score > b.score end)
  return json.encode(list)
end

local function level(item) return math.max(item.requirements and item.requirements.level or 0, item.base.req and item.base.req.level or 0) end

function W.items()
  local uniques, bases = arr(), arr()
  for key, item in pairs(main.uniqueDB.list) do
    if item.base then
      local lines = arr()
      for _, list in ipairs({ item.implicitModLines, item.explicitModLines }) do
        for _, l in ipairs(list) do if item:CheckModLineVariant(l) then lines[#lines + 1] = l.line end end
      end
      uniques[#uniques + 1] = { key = key, name = item.title, base = item.baseName, type = item.base.type, level = level(item), lines = lines }
    end
  end
  local seen = {}
  for _, b in pairs(data.itemBases) do
    if b.name and not b.hidden and not seen[b.name] then
      seen[b.name] = true
      local lines = arr()
      for _, l in ipairs(b.implicitLines or {}) do lines[#lines + 1] = type(l) == "table" and (l.line or l[1]) or l end
      local w = b.weapon
      bases[#bases + 1] = { name = b.name, type = b.type, sub = b.subType, level = b.req and b.req.level or 0, lines = lines, defence = b.armour,
        weapon = w and { min = w.PhysicalMin, max = w.PhysicalMax, speed = w.AttackRateBase, crit = w.CritChanceBase } or nil,
        str = b.req and b.req.str, dex = b.req and b.req.dex, int = b.req and b.req.int }
    end
  end
  table.sort(uniques, function(a, b) return a.name == b.name and a.key < b.key or a.name < b.name end)
  table.sort(bases, function(a, b) return a.level == b.level and a.name < b.name or a.level > b.level end)
  return json.encode({ uniques = uniques, bases = bases })
end

-- Every unique that goes in a slot, with average rolls, most useful first
function W.uniques(slotName, weight)
  if not build.itemsTab.slots[slotName] then return end
  local calc, base = build.calcsTab:GetMiscCalculator()
  local from, list = { CombinedDPS = base.CombinedDPS, TotalEHP = base.TotalEHP }, arr()
  local needs = {}
  for _, a in ipairs({ "Str", "Dex", "Int" }) do needs[a] = finite(base[a]) >= finite(base["Req" .. a]) end
  for key, known in pairs(main.uniqueDB.list) do
    if known.base and build.itemsTab:IsItemValidForSlot(known, slotName) then
      local ok, out = pcall(function() return calc({ repSlotName = slotName, repItem = new("Item"):Item(uniqueText(known)) }, false) end)
      if ok then
        local g = gain(from, out, weight)
        for a, had in pairs(needs) do if had and finite(out[a]) < finite(out["Req" .. a]) then g.lacks = true end end
        g.key = key
        list[#list + 1] = g
      end
    end
  end
  table.sort(list, function(a, b) return a.score == b.score and a.key < b.key or a.score > b.score end)
  return json.encode(list)
end

-- Lines of a unique that Path of Building reads but does not calculate, or not in full
local function uncounted(item)
  local out = arr()
  for _, l in ipairs(item.explicitModLines or {}) do if item:CheckModLineVariant(l) and l.extra then out[#out + 1] = poe2_shown(l) end end
  return out
end
function W.uncounted(name)
  local item = main.uniqueDB.list[name]
  for _, u in pairs(item and {} or main.uniqueDB.list) do if u.title == name then item = u end end
  return json.encode(item and uncounted(item) or arr())
end

local function short(from, to)
  local out = 0
  for _, a in ipairs({ "Str", "Dex", "Int" }) do
    local want = finite(to["Req" .. a])
    if want > finite(to[a]) and finite(from[a]) >= finite(from["Req" .. a]) then out = out + (want - finite(to[a])) / want end
  end
  return out
end

-- Lines Path of Building does not read that cancel something it counts in this build: the gain would be false
local CANCELS = { ["Your Critical Hit Chance cannot be Rerolled"] = { "InevitableCriticalHits", "CritChanceLucky" } }
local function cancels(item)
  local skill = build.calcsTab.mainEnv.player.mainSkill
  for _, line in ipairs(uncounted(item)) do
    for _, flag in ipairs(CANCELS[line] or {}) do
      if skill and skill.skillModList:Flag(skill.skillCfg, flag) then return true end
    end
  end
  return false
end

-- Uniques of the same kind as the worn item, compared with it: those a character of this level can wear and find.
-- `campaign`: without what the bosses of the endgame drop.
function W.alternatives(slotName, top, campaign, league, weight)
  local slot = build.itemsTab.slots[slotName]
  local worn = slot and build.itemsTab.items[slot.selItemId]
  local list = arr()
  if not worn or not worn.base then return json.encode(list) end
  local calc, base = build.calcsTab:GetMiscCalculator()
  local from = {}
  for _, k in ipairs({ "CombinedDPS", "TotalEHP", "MovementSpeedMod", "Str", "Dex", "Int", "ReqStr", "ReqDex", "ReqInt" }) do from[k] = base[k] end
  for key, known in pairs(main.uniqueDB.list) do
    local source = known.source
    if known.base and known.base.type == worn.base.type and level(known) <= top and build.itemsTab:IsItemValidForSlot(known, slotName)
      and not (source and (source:find("No longer") or campaign and source:find("Drops from"))) and not cancels(known) then
      local ok, out = pcall(function() return calc({ repSlotName = slotName, repItem = new("Item"):Item(uniqueText(known)) }, false) end)
      if ok and short(from, out) == 0 then
        local u = gain(from, out, weight)
        u.speed = finite(out.MovementSpeedMod) - finite(from.MovementSpeedMod)
        u.name, u.base, u.level, u.fresh, u.lines, u.uncounted = known.title, known.baseName, level(known), known.league == league, arr(), uncounted(known)
        u.source = source and source:gsub("%a+{([^}]*)}", "%1") or nil
        for _, lines in ipairs({ known.implicitModLines, known.explicitModLines }) do
          for _, l in ipairs(lines) do if known:CheckModLineVariant(l) then u.lines[#u.lines + 1] = l.line end end
        end
        list[#list + 1] = u
      end
    end
  end
  table.sort(list, function(a, b) return a.score == b.score and a.name < b.name or a.score > b.score end)
  return json.encode(list)
end

-- The rare to aim for in the place of a unique: the modifiers that help most, one tier below the best this level gives
function W.rare(slotName, baseName, top, weight)
  local function made(mods)
    local t = { "Rarity: RARE", "Goal", baseName, "Item Level: " .. top }
    for _, m in ipairs(mods) do for _, l in ipairs(m) do t[#t + 1] = itemLib.applyRange(l, 0.5) end end
    return new("Item"):Item(poe2_whole(table.concat(t, "\n")))
  end
  local blank, series = made({}), {}
  for id, m in pairs(blank.affixes or {}) do
    if (m.type == "Prefix" or m.type == "Suffix") and m.weightKey and m.level <= top and blank:GetModSpawnWeight(m) > 0 then
      local key = m.type .. table.concat(m, "|"):gsub("%d[%d%.]*", "#")
      series[key] = series[key] or {}
      table.insert(series[key], { m = m, id = id })
    end
  end
  local pool = {}
  for key, tiers in pairs(series) do
    table.sort(tiers, function(a, b) return a.m.level == b.m.level and a.id < b.id or a.m.level > b.m.level end)
    pool[#pool + 1] = { key = key, m = (tiers[2] or tiers[1]).m }
  end
  table.sort(pool, function(a, b) return a.key < b.key end)
  local calc, base = build.calcsTab:GetMiscCalculator()
  local from = {}
  for _, k in ipairs({ "CombinedDPS", "TotalEHP", "Str", "Dex", "Int", "ReqStr", "ReqDex", "ReqInt" }) do from[k] = base[k] end
  local function try(mods)
    local out = calc({ repSlotName = slotName, repItem = made(mods) }, false)
    local g = gain(from, out, weight)
    return g, g.score - short(from, out)
  end
  local chosen, count, groups = {}, { Prefix = 0, Suffix = 0 }, {}
  local now, best = try(chosen)
  for _ = 1, 6 do
    local pick, more, value
    for _, p in ipairs(pool) do
      if not groups[p.m.group] and count[p.m.type] < 3 then
        chosen[#chosen + 1] = p.m
        local g, score = try(chosen)
        chosen[#chosen] = nil
        if not value or score > value then pick, more, value = p.m, g, score end
      end
    end
    if not pick or value <= best then break end
    chosen[#chosen + 1], groups[pick.group], count[pick.type] = pick, true, count[pick.type] + 1
    now, best = more, value
  end
  now.base, now.lines = baseName, arr()
  for _, m in ipairs(chosen) do for _, l in ipairs(m) do now.lines[#now.lines + 1] = l end end
  return json.encode(now)
end

-- A rare made of chosen modifiers: its text, and what each other modifier would add to it
function W.forge(slotName, baseName, ids, itemLevel, weight)
  ids = json.decode(ids)
  local function text(mods)
    local t = { "Rarity: RARE", "Forged Item", baseName, "Item Level: " .. itemLevel }
    for _, m in ipairs(mods) do for _, l in ipairs(m) do t[#t + 1] = itemLib.applyRange(l, 0.5) end end
    return poe2_whole(table.concat(t, "\n"))
  end
  local ok, item = pcall(function() return new("Item"):Item(text({})) end)
  if not ok or not item.base then return json.encode({ error = "Path of Building does not know this base." }) end
  if not next(item.affixes or {}) then return json.encode({ error = "Path of Building has no modifiers for this base." }) end
  local function rolls(m) return m and (m.type == "Prefix" or m.type == "Suffix") and m.weightKey and item:GetModSpawnWeight(m) > 0 end
  local limit = item.type == "Jewel" and 2 or 3
  local chosen, count, groups = {}, { Prefix = 0, Suffix = 0 }, {}
  for _, id in ipairs(ids) do
    local m = item.affixes[id]
    if not rolls(m) or m.level > itemLevel then return json.encode({ error = "This modifier does not roll on this item." }) end
    if groups[m.group] then return json.encode({ error = "An item cannot have two modifiers of the same kind." }) end
    chosen[#chosen + 1], groups[m.group], count[m.type] = m, true, count[m.type] + 1
    if count[m.type] > limit then return json.encode({ error = "An item has at most " .. limit .. " prefixes and " .. limit .. " suffixes." }) end
  end
  local series, list = {}, arr()
  for id, m in pairs(item.affixes) do
    if rolls(m) then
      local label = {}
      for i, l in ipairs(m) do label[i] = l:gsub("%(%-?[%d%.]+%-%-?[%d%.]+%)", "#"):gsub("%d[%d%.]*", "#") end
      local key = m.type .. "|" .. table.concat(label, "|")
      local s = series[key]
      if not s then
        s = { kind = m.type, group = m.group, label = arr(label), tiers = arr() }
        series[key], list[#list + 1] = s, s
      end
      s.tiers[#s.tiers + 1] = { id = id, level = m.level, lines = arr({ unpack(m) }) }
    end
  end
  local fits = slotName ~= "" and build.itemsTab.slots[slotName] and build.itemsTab:IsItemValidForSlot(item, slotName)
  local calc, from
  local function with(mods)
    local out = calc({ repSlotName = slotName, repItem = new("Item"):Item(text(mods)) }, false)
    return { CombinedDPS = out.CombinedDPS, TotalEHP = out.TotalEHP }
  end
  if fits then calc = build.calcsTab:GetMiscCalculator(); from = with(chosen) end
  for _, s in ipairs(list) do
    table.sort(s.tiers, function(a, b) return a.level == b.level and a.id < b.id or a.level > b.level end)
    s.score = 0
    for i, t in ipairs(s.tiers) do if t.level <= itemLevel then s.best = i; break end end
    if fits and s.best and not groups[s.group] and count[s.kind] < limit then
      local more = { unpack(chosen) }
      more[#more + 1] = item.affixes[s.tiers[s.best].id]
      for k, v in pairs(gain(from, with(more), weight)) do s[k] = v end
    end
  end
  table.sort(list, function(a, b) return a.score == b.score and table.concat(a.label) < table.concat(b.label) or a.score > b.score end)
  return json.encode({ text = text(chosen), series = list, limit = limit })
end

-- Every line a modifier can give, to recognise text
function W.lines()
  local seen, out = {}, arr()
  local function add(line) if type(line) == "string" and not seen[line] then seen[line] = true; out[#out + 1] = line end end
  for _, group in pairs(data.itemMods) do
    for _, m in pairs(group) do if type(m) == "table" then for _, l in ipairs(m) do add(l) end end end
  end
  for _, b in pairs(data.itemBases) do for _, l in ipairs(b.implicitLines or {}) do add(type(l) == "table" and (l.line or l[1]) or l) end end
  return json.encode(out)
end

-- Zones of the campaign: level and bosses, by act and name
function W.areas()
  local out = arr()
  for id, a in pairs(data.worldAreas) do
    if a.act and a.baseName and a.baseName ~= "" and not a.isMap and not a.isHideout then
      out[#out + 1] = { act = a.act, name = a.baseName, level = a.level, bosses = arr(a.bossVarieties), id = id }
    end
  end
  table.sort(out, function(a, b) return a.level == b.level and a.id < b.id or a.level < b.level end)
  return json.encode(out)
end
return W
'''


class Workshop:
    def __init__(self, engine: PobEngine):
        self._lua = engine.run(_LUA)

    def gems(self) -> list[dict]:
        return call(self._lua, "gems")

    def skill(self, index: int, part: str | None = None) -> dict | None:
        """Damage and cost of skill number `index` (from 1) on its own, and its supports that do nothing for it."""
        return call(self._lua, "skill", index, part)

    def fitting(self, index: int) -> list[str]:
        return call(self._lua, "fitting", index)

    def supports(self, index: int, without: str, weight: float, part: str | None = None) -> list[dict] | None:
        return call(self._lua, "supports", index, without, weight, part)

    def items(self) -> dict:
        """{"uniques": [...], "bases": [...]}"""
        return call(self._lua, "items")

    def uniques(self, slot: str, weight: float) -> list[dict] | None:
        return call(self._lua, "uniques", slot, weight)

    def forge(self, slot: str, base: str, mods: list[str], level: int, weight: float) -> dict:
        """Text of a rare with these modifiers, and the modifiers that can still be added. {"error": reason} if impossible."""
        return call(self._lua, "forge", slot, base, json.dumps(mods), level, weight)

    def alternatives(self, slot: str, level: int, campaign: bool, league: str, weight: float) -> list[dict]:
        """Uniques in the place of the worn item, most useful first: gains, lines, those PoB does not count, and where they drop."""
        return call(self._lua, "alternatives", slot, level, campaign, league, weight)

    def uncounted(self, name: str) -> list[str]:
        return call(self._lua, "uncounted", name)

    def rare(self, slot: str, base: str, level: int, weight: float) -> dict:
        """The rare to aim for in the place of a unique, compared with it."""
        return call(self._lua, "rare", slot, base, level, weight)

    def lines(self) -> list[str]:
        return call(self._lua, "lines")

    def areas(self) -> list[dict]:
        return call(self._lua, "areas")
