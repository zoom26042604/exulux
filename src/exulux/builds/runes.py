"""Sockets of an item and the runes (also: soul cores, idols...) that fit in them. Everything comes from PoB's rules."""

RUNES_LUA = r'''
-- { count, limit, runes = { name or "None" } }, or nothing if the item cannot have sockets.
-- `limit` is the maximum of the base, that of an exceptional or corrupted item.
-- Some exports give the effect of a rune but not its socket. The same item with the sockets and runes that give this effect, if they exist
local function recorded(item)
  if item.itemSocketCount > 0 or #(item.runeModLines or {}) == 0 then return item end
  for n = 1, item.base.socketLimit or 0 do
    local ok, try = pcall(function() return new("Item"):Item((item:BuildRaw():gsub("\nImplicits: ", "\nSockets: " .. ("S "):rep(n) .. "\nImplicits: ", 1))) end)
    if ok and try.base and try.itemSocketCount == n and #try.runes == n then return try end
  end
  return item
end

-- An effect that no rune of the game gives, or nothing. Changing the sockets would lose it
function poe2_unknown_rune(item)
  item = recorded(item)
  return item.itemSocketCount == 0 and item.runeModLines[1] and item.runeModLines[1].line
end

function poe2_sockets(item)
  item = recorded(item)
  local limit = math.max(item.base.socketLimit or 0, item.itemSocketCount or 0)
  if limit == 0 then return end
  local runes = setmetatable({}, { __jsontype = "array" })
  for i = 1, item.itemSocketCount do runes[i] = item.runes[i] or "None" end
  return { count = item.itemSocketCount, limit = limit, runes = runes }
end

-- Runes the item accepts, without those bound to one specific item
function poe2_valid_runes(item)
  local list = {}
  for _, r in ipairs(build.itemsTab:GetValidRunesForItem(item)) do
    if r.name ~= "None" and not r.isSocketBound then list[#list + 1] = r end
  end
  return list
end

-- The same item with these sockets: { name or "None", ... }
function poe2_with_runes(item, names)
  item = recorded(item)
  local copy = new("Item"):Item(item:BuildRaw())
  copy.itemSocketCount, copy.runes = #names, {}
  for i, n in ipairs(names) do copy.runes[i] = n end
  copy:UpdateRunes()
  return new("Item"):Item(copy:BuildRaw())
end
'''
