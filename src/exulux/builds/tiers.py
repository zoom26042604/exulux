"""Finds the tier of the modifiers of an item from PoB's data.

T1 is the best tier, as in the game. The number of tiers depends on the item type: a ring cannot get the
highest life tiers of a body armour. A .build file only gives the lines of the item, not its affixes,
so we look for which affix possible on this base gives this value. Without a single answer, we say nothing.
"""
from __future__ import annotations

TIERS_LUA = r'''
local RANGE = "%((%-?[%d%.]+)%-(%-?[%d%.]+)%)"

-- "+(10-19) to maximum Life" -> "+# to maximum Life", {{10, 19}}
local function parse(line)
  local ranges, text = {}, ""
  local pos = 1
  while pos <= #line do
    local s, e, lo, hi = line:find(RANGE, pos)
    local s2, e2, n = line:find("(%d+%.?%d*)", pos)
    if s and s <= (s2 or s) then
      text = text .. line:sub(pos, s - 1) .. "#"
      ranges[#ranges + 1], pos = { tonumber(lo), tonumber(hi) }, e + 1
    elseif s2 then
      text = text .. line:sub(pos, s2 - 1) .. "#"
      ranges[#ranges + 1], pos = { tonumber(n), tonumber(n) }, e2 + 1
    else
      return text .. line:sub(pos), ranges
    end
  end
  return text, ranges
end

-- Affixes possible on the base, grouped by series (same stats), from the lowest tier to the highest
local function possible(item)
  local series, list = {}, {}
  local function add(id, mod, desecrated)
    if (mod.type == "Prefix" or mod.type == "Suffix") and mod.weightKey and item:GetModSpawnWeight(mod) > 0 then
      local entry = { id = id, mod = mod, lines = {}, desecrated = desecrated }
      local key = mod.type .. (desecrated and "*" or "")
      for i, line in ipairs(mod) do
        local text, ranges = parse(line)
        entry.lines[i] = { text = text, ranges = ranges }
        key = key .. "|" .. text
      end
      series[key] = series[key] or {}
      table.insert(series[key], entry)
      list[#list + 1] = entry
    end
  end
  for id, mod in pairs(item.affixes or {}) do add(id, mod) end
  for id, mod in pairs(data.itemMods.Desecrated) do add(id, mod, true) end
  for _, s in pairs(series) do
    table.sort(s, function(a, b) return a.mod.level == b.mod.level and a.id < b.id or a.mod.level < b.mod.level end)
    for i, entry in ipairs(s) do entry.tier, entry.of, entry.best = #s - i + 1, #s, s[#s] end
  end
  table.sort(list, function(a, b) return a.id < b.id end)
  return list
end

local function describe(entry, lineIndex)
  local best = entry.best
  return { tier = entry.tier, of = entry.of, kind = entry.mod.type, level = entry.mod.level,
    range = entry.mod[lineIndex], best = best.mod[lineIndex], bestLevel = best.mod.level,
    hybrid = #entry.lines > 1 or nil, desecrated = entry.desecrated, affix = entry.mod.affix,
    tags = entry.mod.modTags and #entry.mod.modTags > 0 and setmetatable(copyTable(entry.mod.modTags), { __jsontype = "array" }) or nil }
end

local function fits(value, ranges)
  if #value ~= #ranges then return false end
  for i, r in ipairs(ranges) do if value[i][1] < r[1] or value[i][1] > r[2] then return false end end
  return true
end

-- Only possible answer, or nothing. The values of a guide are often the minimums of the tiers:
-- between several answers, we keep the one that falls exactly on a minimum.
local function only(found)
  local exact = {}
  for _, f in ipairs(found) do if f.exact then exact[#exact + 1] = f end end
  if #exact > 0 then found = exact end
  return #found == 1 and found[1] or nil
end

-- For each line: { mods = affixes it is made of } (two when their values add up),
-- or { above = best tier } if the value is beyond what PoB knows on this base.
function poe2_tiers(item, modLines)
  local out, lines = {}, {}
  if item.rarity ~= "RARE" and item.rarity ~= "MAGIC" then return out end
  for i, l in ipairs(modLines) do
    local text, values = parse(l.line)
    lines[i] = { text = text, values = values, value = #values == 1 and values[1][1] }
  end
  local simple, hybrid = {}, {}
  for _, e in ipairs(possible(item)) do
    if #e.lines == 1 then
      local text = e.lines[1].text
      simple[text] = simple[text] or {}
      table.insert(simple[text], e)
    elseif #e.lines == 2 then
      hybrid[#hybrid + 1] = e
    end
  end
  local function low(e, side) return e.lines[side or 1].ranges[1][1] end

  local function single(line)
    local found = {}
    for _, e in ipairs(simple[line.text] or {}) do
      if fits(line.values, e.lines[1].ranges) then
        found[#found + 1] = { mods = { describe(e, 1) }, exact = #line.values == 0 or line.values[1][1] == low(e) }
      end
    end
    return only(found)
  end
  local function pair(line)
    local found, list = {}, line.value and simple[line.text] or {}
    for a = 1, #list do
      for b = a + 1, #list do
        if list[a].best ~= list[b].best and low(list[a]) + low(list[b]) == line.value then
          found[#found + 1] = { mods = { describe(list[a], 1), describe(list[b], 1) } }
        end
      end
    end
    return only(found)
  end
  -- The hybrid also explains another line of the item, still free
  local function withHybrid(i)
    local line, found = lines[i], {}
    if not line.value then return end
    for _, h in ipairs(hybrid) do
      for side = 1, 2 do
        local here, there = h.lines[side], h.lines[3 - side]
        if here.text == line.text and #here.ranges == 1 then
          for j, other in ipairs(lines) do
            if j ~= i and not out[j] and other.text == there.text and fits(other.values, there.ranges) then
              local partner = { mods = { describe(h, 3 - side) } }
              local exact = other.value == low(h, 3 - side)
              if fits(line.values, here.ranges) then
                found[#found + 1] = { mods = { describe(h, side) }, j = j, partner = partner, exact = exact and line.value == low(h, side) }
              end
              for _, p in ipairs(simple[line.text] or {}) do
                if low(p) + low(h, side) == line.value then
                  found[#found + 1] = { mods = { describe(p, 1), describe(h, side) }, j = j, partner = partner, exact = exact }
                end
              end
            end
          end
        end
      end
    end
    return only(found)
  end

  for i, line in ipairs(lines) do
    if not out[i] and not single(line) then
      local found = withHybrid(i)
      if found then out[i], out[found.j] = { mods = found.mods }, found.partner end
    end
  end
  for i, line in ipairs(lines) do
    out[i] = out[i] or single(line) or pair(line) or nil
    if out[i] then out[i].exact = nil end
  end
  for i, line in ipairs(lines) do
    local list = line.value and simple[line.text]
    if not out[i] and list then
      local best
      for _, e in ipairs(list) do
        if not best or e.lines[1].ranges[1][2] > best.lines[1].ranges[1][2] then best = e end
      end
      local max = best.lines[1].ranges[1][2]
      if line.value > max then
        out[i] = { above = describe(best, 1) }
        -- Even when too high, the value may include a hybrid: the other line then falls exactly on its minimum
        local found = {}
        for _, h in ipairs(hybrid) do
          for side = 1, 2 do
            for j, other in ipairs(lines) do
              if j ~= i and h.lines[side].text == line.text and other.text == h.lines[3 - side].text
                and other.value == low(h, 3 - side) and line.value - low(h, side) > max then
                found[#found + 1] = { j = j, mods = { describe(h, 3 - side) } }
              end
            end
          end
        end
        if #found == 1 then out[found[1].j] = { mods = found[1].mods } end
      end
    end
  end
  return out
end
'''
