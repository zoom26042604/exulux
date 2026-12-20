"""Sockets of an item and the runes (also: soul cores, idols...) that fit in them. Everything comes from PoB's rules."""

RUNES_LUA = r'''
-- { count, limit, runes = { name or "None" } }, or nothing if the item cannot have sockets.
-- `limit` is the maximum of the base, that of an exceptional or corrupted item.
function poe2_sockets(item)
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
  local copy = new("Item"):Item(item:BuildRaw())
  copy.itemSocketCount, copy.runes = #names, {}
  for i, n in ipairs(names) do copy.runes[i] = n end
  copy:UpdateRunes()
  return new("Item"):Item(copy:BuildRaw())
end
'''
