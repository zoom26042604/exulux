"""Advice: each gain is a "what if" that PoB recalculates on the character loaded in the engine."""
from __future__ import annotations

import json

from ..builds.importer import game_text
from ..builds.rolls import ROLLS_LUA
from ..builds.runes import RUNES_LUA
from ..builds.tiers import TIERS_LUA
from ..paths import POB_SRC
from ..pob import PobEngine
from ..pob.engine import _cwd
from ..sheet.extract import ITEM_LUA

# Needs ROLLS_LUA before it
GAIN_LUA = r'''
local json = require "dkjson"
local function arr(t) return setmetatable(t or {}, { __jsontype = "array" }) end
local function finite(x) return type(x) == "number" and x == x and math.abs(x) < 1e300 and x or 0 end
-- Relative gain, weighted by the player's priority (share of damage). `from`: the starting result.
local function gain(from, to, weight)
  local function up(key)
    local a, b = finite(from[key]), finite(to[key])
    return a > 0 and b / a - 1 or b > 0 and 1 or 0
  end
  local dps, ehp = up("CombinedDPS"), up("TotalEHP")
  return { dps = dps, ehp = ehp, score = weight * dps + (1 - weight) * ehp }
end

-- Lines of a unique that Path of Building reads but does not calculate, or not in full
local function uncounted(item)
  local out = arr()
  for _, l in ipairs(item.explicitModLines or {}) do if item:CheckModLineVariant(l) and l.extra then out[#out + 1] = poe2_shown(l) end end
  return out
end

-- Lines Path of Building does not read that cancel something it counts in this build: the gain would be false. Returns the line
local CANCELS = { ["Your Critical Hit Chance cannot be Rerolled"] = { "InevitableCriticalHits", "CritChanceLucky" } }
local function cancels(item)
  local skill = build.calcsTab.mainEnv.player.mainSkill
  for _, line in ipairs(uncounted(item)) do
    for _, flag in ipairs(CANCELS[line] or {}) do
      if skill and skill.skillModList:Flag(skill.skillCfg, flag) then return line end
    end
  end
end

-- Text of a unique known to PoB, with average values
local function uniqueText(item)
  local t = { "Rarity: UNIQUE", item.title, item.baseName }
  local fixed, mods = {}, {}
  for _, l in ipairs(item.implicitModLines) do if item:CheckModLineVariant(l) then fixed[#fixed + 1] = poe2_shown(l) end end
  for _, l in ipairs(item.explicitModLines) do if item:CheckModLineVariant(l) then mods[#mods + 1] = poe2_shown(l) end end
  t[#t + 1] = "Implicits: " .. #fixed
  for _, list in ipairs({ fixed, mods }) do for _, l in ipairs(list) do t[#t + 1] = l end end
  return table.concat(t, "\n")
end
'''

_LUA = TIERS_LUA + ROLLS_LUA + RUNES_LUA + ITEM_LUA + GAIN_LUA + r'''
local A = {}

-- Shortest paths from the passives already taken, staying inside `allowed`
local function paths(taken, allowed)
  local queue, from = {}, {}
  for _, node in pairs(build.spec.allocNodes) do queue[#queue + 1] = node end
  for node in pairs(taken) do queue[#queue + 1] = node end
  table.sort(queue, function(a, b) return a.id < b.id end)
  local found, first = {}, #queue + 1
  local seen = {}
  for _, node in ipairs(queue) do seen[node] = true end
  local i = 1
  while queue[i] do
    local node = queue[i]
    for _, other in ipairs(node.linked or {}) do
      if not seen[other] and allowed(other) then
        seen[other], from[other] = true, i >= first and node or false
        queue[#queue + 1], found[#found + 1] = other, other
      end
    end
    i = i + 1
  end
  local through = {}
  for _, node in ipairs(found) do if from[node] then through[from[node]] = true end end
  return found, function(node)
    local path = {}
    while node do table.insert(path, 1, node); node = from[node] end
    return path
  end, through
end

local function big(node) return node.type == "Notable" or node.type == "Keystone" or node.type == "Socket" end

local function describe(path, g)
  local goal, nodes, stats = path[#path], arr(), arr()
  for i, n in ipairs(path) do nodes[i] = { id = n.id, sid = n.stringId, name = n.dn, attribute = n.isAttribute or nil } end
  for _, s in ipairs(goal.sd or {}) do stats[#stats + 1] = s end
  return { id = goal.id, name = goal.dn, type = goal.type, icon = goal.icon, stats = stats, path = nodes, dps = g.dps, ehp = g.ehp }
end

-- Route through the target tree: each turn, the path that brings the most per point.
-- Without a target, any notable within `reach` points. Keystones are left out: PoB does not weigh all their drawbacks.
-- `strict`: never spend more than `limit`
function A.route(targets, limit, weight, reach, strict)
  local calc, base = build.calcsTab:GetMiscCalculator()
  local wanted, free = {}, targets == ""
  for id in targets:gmatch("%d+") do wanted[tonumber(id)] = true end
  local function allowed(n)
    if free then return not n.ascendancyName and (n.type == "Normal" or n.type == "Notable") and n.pathDist and n.pathDist <= reach end
    return wanted[n.id]
  end
  local taken, steps, spent, current = {}, arr(), 0, base
  while spent < limit do
    local found, path, through = paths(taken, allowed)
    local best
    for _, node in ipairs(found) do
      local way = (big(node) or not free and not through[node]) and path(node)
      if way and not ((free or strict) and #way > limit - spent) then
        local add = {}
        for n in pairs(taken) do add[n] = true end
        for _, n in ipairs(way) do add[n] = true end
        local out = calc({ addNodes = add }, false)
        local g = gain(current, out, weight)
        local value = g.score / #way
        if not best or value > best.value + 1e-9 or math.abs(value - best.value) <= 1e-9 and #way < #best.way then
          -- calc sometimes reuses its result table, so we keep copies
          best = { value = value, way = way, g = g, out = { CombinedDPS = out.CombinedDPS, TotalEHP = out.TotalEHP } }
        end
      end
    end
    if not best or free and best.g.score < 0.002 then break end
    for _, n in ipairs(best.way) do taken[n] = true end
    spent, current = spent + #best.way, best.out
    steps[#steps + 1] = describe(best.way, best.g)
  end
  return json.encode(steps)
end

-- Important passives close by, outside the target tree
function A.nearby(targets, reach, count, weight)
  local calc, base = build.calcsTab:GetMiscCalculator()
  local wanted, list = {}, {}
  for id in targets:gmatch("%d+") do wanted[tonumber(id)] = true end
  for _, node in pairs(build.spec.nodes) do
    if not node.alloc and not wanted[node.id] and (node.type == "Notable" or node.type == "Keystone") and not node.ascendancyName
      and node.path and node.pathDist and node.pathDist <= reach then
      local way, add = {}, {}
      for _, n in ipairs(node.path) do add[n] = true; table.insert(way, 1, n) end
      local g = gain(base, calc({ addNodes = add }, false), weight)
      if g.score > 0.002 then list[#list + 1] = { value = g.score / #way, step = describe(way, g) } end
    end
  end
  table.sort(list, function(a, b) return a.value == b.value and a.step.id < b.step.id or a.value > b.value end)
  local out = arr()
  for i = 1, math.min(count, #list) do out[i] = list[i].step end
  return json.encode(out)
end

-- Shortest path to a passive
function A.path(id)
  local node = build.spec.nodes[id]
  if not node or node.alloc or not node.path then return end
  local out = arr()
  for _, n in ipairs(node.path) do table.insert(out, 1, n.stringId) end
  return json.encode(out)
end

local function blankText(item, mods)
  local t = { "Rarity: RARE", "Candidate", item.baseName, "Quality: " .. (item.quality or 0) }
  local fixed = {}
  for _, l in ipairs(item.runeModLines or {}) do fixed[#fixed + 1] = "{rune}" .. poe2_shown(l) end
  for _, l in ipairs(item.implicitModLines or {}) do fixed[#fixed + 1] = poe2_shown(l) end
  t[#t + 1] = "Implicits: " .. #fixed
  for _, l in ipairs(fixed) do t[#t + 1] = l end
  for _, m in ipairs(mods) do for _, l in ipairs(m.lines) do t[#t + 1] = l end end
  return table.concat(t, "\n")
end

-- The lines of a modifier at one point of their range: 0 is the lowest roll, 1 the highest
local function rolled(mod, at)
  local lines = {}
  for i, line in ipairs(mod) do lines[i] = itemLib.applyRange(line, at) end
  return { lines = lines }
end

-- Each series of affixes of the base: its tiers, best first (T1), and the best one the character's level allows
local function reachable(item)
  local series, list = {}, {}
  for id, mod in pairs(item.affixes or {}) do
    if (mod.type == "Prefix" or mod.type == "Suffix") and mod.weightKey and item:GetModSpawnWeight(mod) > 0 then
      local key = mod.type
      for _, line in ipairs(mod) do key = key .. "|" .. line:gsub("[%d%.]+", "#"):gsub("%(#%-#%)", "#") end
      series[key] = series[key] or { tiers = {} }
      table.insert(series[key].tiers, { id = id, mod = mod })
    end
  end
  for _, s in pairs(series) do
    table.sort(s.tiers, function(a, b) return a.mod.level == b.mod.level and a.id > b.id or a.mod.level > b.mod.level end)
    for i, t in ipairs(s.tiers) do
      if t.mod.level <= build.characterLevel then
        s.tier, s.id, s.mod, s.lines = i, t.id, t.mod, rolled(t.mod, 0.5).lines
        list[#list + 1] = s
        break
      end
    end
  end
  table.sort(list, function(a, b) return a.id < b.id end)
  return list
end

-- The same item with other values on its lines: { [line] = { numbers } }
local function reroll(item, values, quality)
  local copy = new("Item"):Item(item:BuildRaw())
  if quality then copy.quality = quality end
  for i, l in ipairs(copy.explicitModLines) do
    local shown = poe2_shown(l)
    l.line, l.range = values[i] and poe2_set_rolls(shown, values[i]) or shown, nil
  end
  return copy:BuildRaw()
end

-- What the best possible values of a unique would bring, since its lines never change
local function perfect(slotName, item, calc, base, weight)
  local best, varies = {}, false
  for i, r in ipairs(poe2_rolls(item)) do
    local low, high, some = {}, {}, false
    for n, t in ipairs(r.rolls) do
      low[n], high[n], some = t.min or t.value, t.max or t.value, some or t.min ~= nil and t.min ~= t.max
    end
    if some then
      local function score(v)
        return gain(base, calc({ repSlotName = slotName, repItem = new("Item"):Item(reroll(item, { [i] = v })) }, false), weight).score
      end
      varies, best[i] = true, score(low) > score(high) and low or high
    end
  end
  if not varies then return end
  local g = gain(base, calc({ repSlotName = slotName, repItem = new("Item"):Item(reroll(item, best)) }, false), weight)
  return { dps = g.dps, ehp = g.ehp }
end

-- The modifier of a rare that brings the least: the one to mark before reforging the item
local function weakest(slotName, item, calc, base, weight)
  if item.rarity ~= "RARE" or #item.explicitModLines < 3 then return end
  local found
  for i, l in ipairs(item.explicitModLines) do
    if l.fractured or poe2_shown(l):find("%(fractured%)") then return end -- already reforged, or fractured
    local copy = new("Item"):Item(item:BuildRaw())
    table.remove(copy.explicitModLines, i)
    local g = gain(base, calc({ repSlotName = slotName, repItem = new("Item"):Item(copy:BuildRaw()) }, false), weight)
    if not found or g.score > found.score then found = { line = poe2_shown(l), dps = -g.dps, ehp = -g.ehp, score = g.score } end
  end
  return found
end

-- An empty socket of the tree: the best plain jewel to look for
local function emptySocket(slotName, weight)
  local calc, base = build.calcsTab:GetMiscCalculator()
  local best
  for _, b in pairs(data.itemBases) do
    if b.type == "Jewel" and not b.subType and b.name and not b.hidden then
      local item = new("Item"):Item("Rarity: RARE\nCandidate\n" .. b.name)
      if item.base and next(item.affixes or {}) then
        local score = 0
        local top = {}
        for _, m in ipairs(reachable(item)) do
          top[#top + 1] = gain(base, calc({ repSlotName = slotName, repItem = new("Item"):Item(blankText(item, { rolled(m.mod, 0.5) })) }, false), weight).score
        end
        table.sort(top, function(x, y) return x > y end)
        for i = 1, math.min(4, #top) do score = score + top[i] end
        if not best or score > best.score or score == best.score and b.name < best.item.baseName then best = { score = score, item = item } end
      end
    end
  end
  return best and best.item
end

-- One slot: what the current item is worth, what a decent find would be worth, and the mods to look for.
-- A modifier rolls inside a range, so every gain goes from `low` to `high`
function A.gear(slotName, weight)
  local slot = build.itemsTab.slots[slotName]
  local item = slot and build.itemsTab.items[slot.selItemId]
  local empty = slot and slot.nodeId and not item
  if empty then item = emptySocket(slotName, weight) end
  if not item or not item.base then return end
  local calc, base = build.calcsTab:GetMiscCalculator()
  local function with(mods)
    return calc({ repSlotName = slotName, repItem = new("Item"):Item(blankText(item, mods)) }, false)
  end
  local blank = with({})
  local from = { CombinedDPS = blank.CombinedDPS, TotalEHP = blank.TotalEHP }
  local list = {}
  for _, m in ipairs(reachable(item)) do
    m.g = gain(from, with({ m }), weight)
    if m.g.score > 0.002 then list[#list + 1] = m end
  end
  table.sort(list, function(a, b) return a.g.score == b.g.score and a.id < b.id or a.g.score > b.g.score end)
  local pick, count, groups, look = {}, { Prefix = 0, Suffix = 0 }, {}, arr()
  for _, m in ipairs(list) do
    if count[m.mod.type] < 2 and not groups[m.mod.group or m.id] then
      pick[#pick + 1], count[m.mod.type], groups[m.mod.group or m.id] = m, count[m.mod.type] + 1, true
    end
    if #look < 6 then
      local tiers = arr()
      for i, t in ipairs(m.tiers) do
        tiers[i] = { tier = i, level = t.mod.level, lines = arr({ unpack(t.mod) }),
          low = gain(from, with({ rolled(t.mod, 0) }), weight), high = gain(from, with({ rolled(t.mod, 1) }), weight) }
      end
      look[#look + 1] = { kind = m.mod.type, best = m.tier, tiers = tiers }
    end
  end
  local function find(at)
    local mods = {}
    for i, m in ipairs(pick) do mods[i] = rolled(m.mod, at) end
    return gain(base, with(mods), weight)
  end
  local g = find(0.5)
  return json.encode({ slot = slotName, name = not empty and (item.title or item.name) or item.baseName, base = item.baseName,
    rarity = empty and "NORMAL" or item.rarity, empty = empty or nil, mark = not empty and weakest(slotName, item, calc, base, weight) or nil,
    perfect = item.rarity == "UNIQUE" and perfect(slotName, item, calc, base, weight) or nil,
    sockets = poe2_sockets(item), look = look, low = find(0), high = find(1), dps = g.dps, ehp = g.ehp, score = g.score })
end

-- Jewel sockets not taken, at most `reach` points away, the closest first
function A.socketsNear(reach)
  local out = arr()
  for id, node in pairs(build.spec.nodes) do
    if node.type == "Socket" and not node.alloc and node.path and node.pathDist and node.pathDist <= reach and build.itemsTab.slots["Jewel " .. id] then
      local way = arr()
      for _, n in ipairs(node.path) do table.insert(way, 1, { id = n.id, sid = n.stringId }) end
      out[#out + 1] = { id = id, path = way }
    end
  end
  table.sort(out, function(a, b) return #a.path == #b.path and a.id < b.id or #a.path < #b.path end)
  return json.encode(out)
end

-- Slots of the jewel sockets taken on the tree
function A.jewels()
  local out = arr()
  for id, node in pairs(build.spec.allocNodes) do
    if build.itemsTab.slots["Jewel " .. id] and (node.type == "Socket" or node.containJewelSocket) then out[#out + 1] = "Jewel " .. id end
  end
  table.sort(out)
  return json.encode(out)
end

-- The item of a planned build as a character of this level could find it: a base it can wear, and the same modifiers one tier
-- below the best that drops by then, never better than in the build. Nothing if a unique or a charm asks for more.
local function shape(line) return (line:gsub("%(%-?[%d%.]+%-%-?[%d%.]+%)", "#"):gsub("%d[%d%.]*", "#")) end

local JEWELLERY = { Ring = true, Amulet = true, Belt = true }
local special, ids = {}, nil

-- Bases that do not drop in the campaign, as patterns of their ids
function A.setSpecial(patterns) special = json.decode(patterns) end

local function rare(base)
  if not ids then ids = {} for key, b in pairs(data.itemBases) do ids[b] = key end end
  for _, p in ipairs(special) do if (ids[base] or ""):find(p) then return true end end
  return false
end

-- Every base that drops, for the loot filter
function A.bases()
  local out = {}
  for key, b in pairs(data.itemBases) do
    if b.name and not b.hidden and not b.name:find("^Rune[fm]") and not key:find("Unique") and not key:find("Demigod") and not key:find("Verisium") then
      out[b.name] = { type = b.type, sub = b.subType or "", level = b.req and b.req.level or 1, special = rare(b) }
    end
  end
  return json.encode(out)
end

-- Best base of the same kind a character of this level can wear
local function topBase(base, level)
  local best, top
  for key, b in pairs(data.itemBases) do
    local l = b.req and b.req.level or 0
    if b.type == base.type and (b.subType or "") == (base.subType or "") and l <= level and not b.hidden and b.name
      and not b.name:find("Rune") and not key:find("Unique") and not key:find("Demigod") and not key:find("Verisium")
      and not rare(b) and (not top or l > top or l == top and b.name < best) then best, top = b.name, l end
  end
  return best
end

local function earlier(base, level)
  local wanted = base.req and base.req.level or 0
  if wanted <= level and not rare(base) then return base.name end
  if base.type == "Charm" or base.type == "Jewel" then return end
  return topBase(base, level)
end

-- For the rare that takes the place of a unique. Rings, amulets and belts keep their base: its own bonus is why it was chosen.
function A.topBase(slotName, level)
  local item = build.itemsTab.items[build.itemsTab.slots[slotName].selItemId]
  if not item or not item.base then return end
  return json.encode(JEWELLERY[item.base.type] and item.base.name or topBase(item.base, level))
end

-- `sockets`: how many it can have. `best`: 1 for the lesser runes, 2 for the plain ones, 3 for the greater ones, 4 for the perfect ones
local function earlierRunes(item, runes, level, sockets, best)
  local req, out = {}, {}
  for _, r in ipairs(poe2_valid_runes(item)) do req[r.name] = r.req or 0 end
  for i, n in ipairs(runes) do
    if i > sockets then break end
    local plain = n:gsub("^Greater ", ""):gsub("^Perfect ", ""):gsub("^Lesser ", "")
    out[i] = "None"
    for _, try in ipairs({ n, plain, "Lesser " .. plain }) do
      local tier = try:find("^Lesser ") and 1 or try:find("^Greater ") and 3 or try:find("^Perfect ") and 4 or 2
      if req[try] and req[try] <= level and tier <= best then out[i] = try break end
    end
  end
  return out
end

function A.earlier(slotName, level, sockets, best, baseLevel)
  local slot = build.itemsTab.slots[slotName]
  local item = slot and build.itemsTab.items[slot.selItemId]
  if not item or not item.base then return end
  if item.rarity == "UNIQUE" then
    local needs = math.max(item.requirements and item.requirements.level or 0, item.base.req and item.base.req.level or 0)
    return needs <= level and json.encode({ raw = item:BuildRaw() }) or nil
  end
  local name = earlier(item.base, baseLevel)
  if not name then return end
  if item.rarity ~= "RARE" then return json.encode({ raw = poe2_whole("Rarity: NORMAL\n" .. name .. "\nItem Level: " .. level) }) end
  local text = { "Rarity: RARE", item.title or "Goal", name, "Item Level: " .. level }
  local blank = new("Item"):Item(table.concat(text, "\n"))
  local series = {}
  for _, m in pairs(blank.affixes or {}) do
    if #m == 1 and (m.type == "Prefix" or m.type == "Suffix") and m.weightKey and m.level <= level and blank:GetModSpawnWeight(m) > 0 then
      local key = shape(m[1])
      series[key] = series[key] or {}
      table.insert(series[key], m)
    end
  end
  for _, l in ipairs(item.explicitModLines or {}) do
    local shown = poe2_shown(l)
    local tiers = series[shape(shown)]
    if tiers then
      table.sort(tiers, function(a, b) return a.level > b.level end)
      local top, pick = tonumber(shown:match("%d[%d%.]*")) or 0, nil
      for i, m in ipairs(tiers) do
        pick = itemLib.applyRange(m[1], 0.5)
        if (i > 1 or #tiers == 1) and (tonumber(pick:match("%d[%d%.]*")) or 0) <= top then break end
      end
      if (tonumber(pick:match("%d[%d%.]*")) or 0) > top then pick = shown end
      text[#text + 1] = pick
    end
  end
  local out = new("Item"):Item(poe2_whole(table.concat(text, "\n")))
  local has = poe2_sockets(item)
  if has and has.count > 0 then out = poe2_with_runes(out, earlierRunes(out, has.runes, level, sockets, best)) end
  return json.encode({ raw = out:BuildRaw() })
end

-- Slots whose ring, amulet or belt has a base no one can count on by then
function A.outOfReach(baseLevel)
  local out = arr()
  for name, slot in pairs(build.itemsTab.slots) do
    local item = build.itemsTab.items[slot.selItemId]
    if item and item.rarity == "RARE" and item.base and JEWELLERY[item.base.type] and earlier(item.base, baseLevel) ~= item.base.name then out[#out + 1] = name end
  end
  table.sort(out)
  return json.encode(out)
end

-- What the character would lack to use its gems and items, and to hold its persistent skills
local function lacking(o)
  local n = math.max(0, -finite(o.SpiritUnreserved))
  for _, k in ipairs({ "Str", "Dex", "Int" }) do n = n + math.max(0, finite(o["Req" .. k]) - finite(o[k])) end
  return n
end

-- A rare of the loaded build as a player finds it without trading: at most `count` modifiers, those that bring the most, and,
-- with `swap`, the ordinary base that helps the most. Movement speed always stays: the numbers do not count it.
-- Puts it on, for the next slot to be judged with it: the caller calculates again.
function A.selfFound(slotName, count, baseLevel, swap, weight)
  local slot = build.itemsTab.slots[slotName]
  local item = slot and build.itemsTab.items[slot.selItemId]
  if not item or not item.base or item.rarity ~= "RARE" then return end
  local calc, base = build.calcsTab:GetMiscCalculator()
  local start = lacking(base)
  local function score(try)
    local out = calc({ repSlotName = slotName, repItem = try }, false)
    return gain(base, out, weight).score - 10 * math.max(0, lacking(out) - start)
  end
  local changed = false
  if swap then
    local names, best = {}, nil
    for key, b in pairs(data.itemBases) do
      if b.type == item.base.type and b.name and not b.hidden and not rare(b) and (b.req and b.req.level or 0) <= baseLevel
        and not key:find("Unique") and not key:find("Demigod") and not key:find("Verisium") then names[#names + 1] = b.name end
    end
    table.sort(names)
    for _, name in ipairs(names) do
      local text = { "Rarity: RARE", item.title or "Goal", name, "Item Level: " .. (item.itemLevel or build.characterLevel) }
      for _, l in ipairs(item.explicitModLines) do text[#text + 1] = poe2_shown(l) end
      local try = new("Item"):Item(poe2_whole(table.concat(text, "\n")))
      local s = score(try)
      if not best or s > best.score + 1e-9 then best = { score = s, item = try } end
    end
    if best then item, changed = best.item, true end
  end
  while #item.explicitModLines > count do
    local best
    for i = #item.explicitModLines, 1, -1 do
      if not poe2_shown(item.explicitModLines[i]):find("Movement Speed") then
        local try = new("Item"):Item(item:BuildRaw())
        table.remove(try.explicitModLines, i)
        try = new("Item"):Item(try:BuildRaw())
        local s = score(try)
        if not best or s > best.score + 1e-9 then best = { score = s, item = try } end
      end
    end
    if not best then break end
    item, changed = best.item, true
  end
  if not changed then return end
  build.itemsTab:AddItem(item, true)
  slot:SetSelItemId(item.id)
  return json.encode({ raw = item:BuildRaw() })
end

local KEYS = { "CombinedDPS", "TotalEHP", "Life", "EnergyShield", "Mana", "Spirit", "Armour", "Evasion", "FireResist", "ColdResist",
  "LightningResist", "ChaosResist", "MovementSpeedMod" }

-- A pasted item, tried in every slot it can go in
function A.compare(text, weight)
  local ok, item = pcall(function() return new("Item"):Item(text) end)
  if not ok or not item or not item.base then return end
  if not text:find("\nQuality: ") then item:NormaliseQuality() end
  local calc, base = build.calcsTab:GetMiscCalculator()
  local tiers, mods, fixed, slots = poe2_tiers(item, item.explicitModLines or {}), arr(poe2_rolls(item)), arr(), arr()
  for i, m in ipairs(mods) do
    local t = tiers[i] or {}
    m.affixes, m.above = t.mods and arr(t.mods), t.above
  end
  for _, list in ipairs({ item.runeModLines or {}, item.implicitModLines or {} }) do
    for _, l in ipairs(list) do fixed[#fixed + 1] = poe2_shown(l) end
  end
  local names = {}
  for name, slot in pairs(build.itemsTab.slots) do
    if (not slot.nodeId or build.spec.allocNodes[slot.nodeId]) and (slot.weaponSet or 1) <= 2 and build.itemsTab:IsItemValidForSlot(item, name) then names[#names + 1] = name end
  end
  table.sort(names)
  for _, name in ipairs(names) do
    local old = build.itemsTab.items[build.itemsTab.slots[name].selItemId]
    local entry = { slot = name, current = old and (old.title or old.name), changes = arr(), lost = arr() }
    local set, all = build.itemsTab.slots[name].weaponSet, build.itemsTab.slots
    if set == 2 and (all["Weapon 1"].selItemId ~= 0 or all["Weapon 2"].selItemId ~= 0) then
      entry.second = true -- PoB takes the second set in hand only if the first is empty: nothing to compare
      for _, a in ipairs({ "Str", "Dex", "Int" }) do
        local key = a:lower()
        local need = finite(item.requirements[key .. "Mod"] or item.requirements[key])
        if finite(base[a]) < need then entry.lost[#entry.lost + 1] = { attribute = a, have = base[a], need = need } end
      end
    elseif not name:find("Flask") and not name:find("Charm") then
      local other = set and set ~= build.calcsTab.mainEnv.weaponSet and set or nil -- the set PoB will take in hand once it is worn
      local out = calc({ repSlotName = name, repItem = item, weaponSet = other }, false)
      local g = gain(base, out, weight)
      entry.cancels = cancels(item)
      if not entry.cancels then entry.dps, entry.ehp, entry.score = g.dps, g.ehp, g.score end
      for _, k in ipairs(entry.cancels and {} or KEYS) do
        local a, b = finite(base[k]), finite(out[k])
        if math.abs(b - a) >= (k == "MovementSpeedMod" and 0.005 or 0.5) then entry.changes[#entry.changes + 1] = { key = k, from = a, to = b } end
      end
      for _, a in ipairs({ "Str", "Dex", "Int" }) do
        if finite(out[a]) < finite(out["Req" .. a]) and finite(base[a]) >= finite(base["Req" .. a]) then
          entry.lost[#entry.lost + 1] = { attribute = a, have = out[a], need = out["Req" .. a] }
        end
      end
    end
    slots[#slots + 1] = entry
  end
  return json.encode({ item = { name = item.title or item.name, base = item.baseName, rarity = item.rarity,
    level = item.requirements and item.requirements.level, implicits = fixed, mods = mods, sockets = poe2_sockets(item),
    defences = poe2_defences(item), weapon = poe2_weapon(item) }, slots = slots })
end

-- Build open in PoB -> shape of a .build file, with the full text of the items
function A.export()
  local export = LoadModule("Modules/BuildExportPoE2")
  local t = export.BuildTable(build, {}, { specIndex = build.treeTab.activeSpec, skillSetId = build.skillsTab.activeSkillSetId,
    itemSetId = build.itemsTab.activeItemSetId })
  -- Neither class starts nor skills granted by an item: the game adds them itself
  local starts, granted, passives, skills = {}, {}, arr(), arr()
  for _, n in pairs(build.spec.allocNodes) do
    if n.stringId and (n.type == "ClassStart" or n.type == "AscendClassStart") then starts[n.stringId] = true end
  end
  for _, p in ipairs(t.passives) do if not starts[p.id] then passives[#passives + 1] = p end end
  for _, group in ipairs(build.skillsTab.socketGroupList) do
    local data = group.source and group.gemList[1] and group.gemList[1].gemData
    if data then granted[data.gameId] = (granted[data.gameId] or 0) + 1 end
  end
  for i = #t.skills, 1, -1 do
    local s = t.skills[i]
    if (granted[s.id] or 0) > 0 then granted[s.id] = granted[s.id] - 1 else table.insert(skills, 1, s) end
  end
  local items = arr()
  for name, slot in pairs(build.itemsTab.slots) do
    local item = build.itemsTab.items[slot.selItemId]
    if item and (not slot.nodeId or build.spec.allocNodes[slot.nodeId]) then items[#items + 1] = { slot = name, raw = item:BuildRaw() } end
  end
  return json.encode({ class = build.spec.curClassName, level = build.characterLevel, ascendancy = t.ascendancy or "",
    passives = passives, skills = skills, items = items })
end

-- Links between passives, and starting passives with the name of their class or ascendancy
function A.tree()
  local links, starts = {}, {}
  local function start(id, name) -- two classes can share one start
    if not id then return end
    id = tostring(id)
    starts[id] = starts[id] or arr()
    table.insert(starts[id], name)
  end
  for id, n in pairs(build.spec.nodes) do
    local l = arr()
    for _, m in ipairs(n.linked or {}) do l[#l + 1] = m.id end
    links[tostring(id)] = l
  end
  for index, class in pairs(build.spec.tree.classes) do
    start(class.startNodeId, class.name)
    for _, a in pairs(class.classes or {}) do start(a.startNodeId, a.id or a.name) end
  end
  return json.encode({ links = links, starts = starts })
end

-- Changes the values of the worn item. A unique stays within its ranges. Returns its new text, or an error
function A.reroll(slotName, values, quality)
  values = json.decode(values)
  local slot = build.itemsTab.slots[slotName]
  local item = slot and build.itemsTab.items[slot.selItemId]
  if not item then return json.encode({ error = "This slot is empty." }) end
  if quality and not (item.base and item.base.quality) then return json.encode({ error = "This item has no quality." }) end
  local wanted = {}
  for i, r in ipairs(poe2_rolls(item)) do
    local v = values[i] or {}
    for n, t in ipairs(r.rolls) do
      v[n] = v[n] or t.value
      if item.rarity == "UNIQUE" and r.known and v[n] ~= t.value and (not t.min or v[n] < t.min or v[n] > t.max) then
        return json.encode({ error = t.min and ("“" .. r.line .. "” rolls from " .. t.min .. " to " .. t.max .. ".")
          or ("“" .. r.line .. "” never changes on this unique.") })
      end
    end
    wanted[i] = v
  end
  return json.encode({ raw = reroll(item, wanted, quality) })
end

local function worn(slotName)
  local slot = build.itemsTab.slots[slotName]
  return slot and build.itemsTab.items[slot.selItemId]
end

-- Runes that fit socket number `index` of the worn item, from most to least useful
function A.runes(slotName, index, weight)
  local item = worn(slotName)
  local sockets = item and item.base and poe2_sockets(item)
  if not sockets or index < 1 or index > sockets.count then return end
  local used = {}
  for _, slot in pairs(build.itemsTab.slots) do
    local other = build.itemsTab.items[slot.selItemId]
    for i, n in ipairs(other and not slot.nodeId and other.runes or {}) do
      if not (other == item and i == index) then used[n] = (used[n] or 0) + 1 end
    end
  end
  local calc = build.calcsTab:GetMiscCalculator()
  local function with(name)
    local names = { unpack(sockets.runes) }
    names[index] = name
    local out = calc({ repSlotName = slotName, repItem = poe2_with_runes(item, names) }, false)
    return { CombinedDPS = out.CombinedDPS, TotalEHP = out.TotalEHP }
  end
  local from, list = with("None"), arr()
  for _, r in ipairs(poe2_valid_runes(item)) do
    local g = gain(from, with(r.name), weight)
    list[#list + 1] = { name = r.name, kind = r.type, level = r.req, limit = r.limit, used = used[r.name], lines = arr(r.lines),
      dps = g.dps, ehp = g.ehp, score = g.score }
  end
  table.sort(list, function(a, b) return a.score == b.score and a.name < b.name or a.score > b.score end)
  return json.encode(list)
end

-- Changes the sockets of the worn item. Returns its new text, or an error
function A.sockets(slotName, names)
  names = json.decode(names)
  local item = worn(slotName)
  local sockets = item and item.base and poe2_sockets(item)
  if not sockets then return json.encode({ error = "This item cannot have sockets." }) end
  if #names > sockets.limit then return json.encode({ error = "This item has at most " .. sockets.limit .. " sockets." }) end
  local valid = { None = true }
  for _, r in ipairs(poe2_valid_runes(item)) do valid[r.name] = true end
  for _, n in ipairs(sockets.runes) do valid[n] = true end
  for _, n in ipairs(names) do
    if not valid[n] then return json.encode({ error = "“" .. tostring(n) .. "” does not go in this item." }) end
  end
  local unknown = poe2_unknown_rune(item)
  if unknown then return json.encode({ error = "No rune Path of Building knows gives “" .. unknown .. "”, so changing the sockets would lose it. Copy the item again from the game." }) end
  return json.encode({ raw = poe2_with_runes(item, names):BuildRaw() })
end

function A.unique(name)
  local item = main.uniqueDB.list[name]
  return item and json.encode(uniqueText(item))
end

function A.gems()
  local out = arr()
  for _, gem in pairs(build.data.gems) do
    local e = gem.grantedEffect
    if gem.gameId and e and not e.hidden then out[#out + 1] = { id = gem.gameId, name = gem.name, support = e.support and true or false, triggered = gem.uniqueTriggered and true or nil } end
  end
  table.sort(out, function(a, b) return a.name == b.name and a.id < b.id or a.name < b.name end)
  return json.encode(out)
end
return A
'''

GEAR_SLOTS = ["Weapon 1", "Weapon 2", "Helmet", "Body Armour", "Gloves", "Boots", "Amulet", "Ring 1", "Ring 2", "Belt"]


def call(lua, name: str, *args):
    """Calls a Lua function that answers in JSON, from PoB's folder."""
    with _cwd(POB_SRC):
        raw = lua[name](*args)
    return json.loads(raw) if raw else None


class Advisor:
    def __init__(self, engine: PobEngine, special_bases: list[str] | None = None):
        self.engine = engine
        self._lua = engine.run(_LUA)
        self._call("setSpecial", json.dumps(special_bases or []))

    def _call(self, name: str, *args):
        return call(self._lua, name, *args)

    def bases(self) -> dict[str, dict]:
        return self._call("bases")

    def route(self, targets: set[int], points: int, weight: float, reach: int = 7, strict: bool = False) -> list[dict]:
        """Next passives to take in the target tree, in order. Without a target: the best notables up to `reach` points away."""
        return self._call("route", " ".join(map(str, sorted(targets))), points, weight, reach, strict)

    def nearby(self, targets: set[int], weight: float, reach: int = 4, count: int = 5) -> list[dict]:
        return self._call("nearby", " ".join(map(str, sorted(targets))), reach, count, weight)

    def path(self, node: int) -> list[str] | None:
        return self._call("path", node)

    def tree_sockets(self) -> list[int]:
        """Passives of the jewel sockets taken on the tree."""
        return [int(s.removeprefix("Jewel ")) for s in self._call("jewels")]

    def sockets_near(self, reach: int) -> list[dict]:
        return self._call("socketsNear", reach)

    def jewel(self, node: int, weight: float) -> dict | None:
        """The jewel to look for in a socket taken on the tree."""
        return self._call("gear", f"Jewel {node}", weight)

    def gear(self, weight: float) -> list[dict]:
        """Worn items and jewel sockets, from the most to the least useful to replace."""
        found = [g for s in [*GEAR_SLOTS, *self._call("jewels")] if (g := self._call("gear", s, weight))]
        return sorted(found, key=lambda g: -g["score"])

    def earlier(self, slot: str, level: int, sockets: int, best_rune: int, base_level: int) -> str | None:
        """Text of the loaded build's item as a character of this level could have it."""
        found = self._call("earlier", slot, level, sockets, best_rune, base_level)
        return found and found["raw"]

    def out_of_reach(self, base_level: int) -> set[str]:
        """Slots whose ring, amulet or belt has a base no one can count on by then."""
        return set(self._call("outOfReach", base_level))

    def self_found(self, slot: str, mods: int, base_level: int, swap: bool, weight: float) -> str | None:
        """Text of the item of the loaded build as a player finds it without trading, now worn. Nothing if it does not change."""
        found = self._call("selfFound", slot, mods, base_level, swap, weight)
        if found:
            self.engine.recalc()
        return found and found["raw"]

    def compare(self, text: str, weight: float) -> dict | None:
        return self._call("compare", game_text(text), weight)

    def reroll(self, slot: str, values: dict[int, list[float]], quality: int | None = None) -> dict:
        """Changes the values (and the quality) of the worn item: {"raw": text} or {"error": reason}."""
        top = max(values, default=0)
        return self._call("reroll", slot, json.dumps([values.get(i, []) for i in range(1, top + 1)]), quality)

    def runes(self, slot: str, index: int, weight: float) -> list[dict] | None:
        """Runes that fit a socket (numbered from 1), most useful first. The gain is counted from an empty socket."""
        return self._call("runes", slot, index, weight)

    def sockets(self, slot: str, names: list[str]) -> dict:
        """Changes the sockets of the worn item: {"raw": text} or {"error": reason}."""
        return self._call("sockets", slot, json.dumps(names))

    def top_base(self, slot: str, level: int) -> str | None:
        return self._call("topBase", slot, level)

    def unique(self, name: str) -> str | None:
        return self._call("unique", name)

    def export(self) -> dict:
        return self._call("export")

    def links(self) -> tuple[dict[int, set[int]], dict[int, set[str]]]:
        """Neighbours of each passive, and starts of the tree (class or ascendancy)."""
        t = self._call("tree")
        return {int(k): set(v) for k, v in t["links"].items()}, {int(k): set(v) for k, v in t["starts"].items()}

    def gems(self) -> list[dict]:
        return self._call("gems")
