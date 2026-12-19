"""Châsses d'un objet et runes (aussi : noyaux d'âme, idoles...) qu'on peut y mettre. Tout vient des règles de PoB."""

RUNES_LUA = r'''
-- { count, limit, runes = { nom ou "None" } }, ou rien si l'objet ne peut pas avoir de châsse.
-- `limit` est le maximum de la base, celui d'un objet exceptionnel ou corrompu.
function poe2_sockets(item)
  local limit = math.max(item.base.socketLimit or 0, item.itemSocketCount or 0)
  if limit == 0 then return end
  local runes = setmetatable({}, { __jsontype = "array" })
  for i = 1, item.itemSocketCount do runes[i] = item.runes[i] or "None" end
  return { count = item.itemSocketCount, limit = limit, runes = runes }
end

-- Runes acceptées par l'objet, sans celles qui sont attachées à un objet précis
function poe2_valid_runes(item)
  local list = {}
  for _, r in ipairs(build.itemsTab:GetValidRunesForItem(item)) do
    if r.name ~= "None" and not r.isSocketBound then list[#list + 1] = r end
  end
  return list
end

-- Le même objet avec ces châsses : { nom ou "None", ... }
function poe2_with_runes(item, names)
  local copy = new("Item"):Item(item:BuildRaw())
  copy.itemSocketCount, copy.runes = #names, {}
  for i, n in ipairs(names) do copy.runes[i] = n end
  copy:UpdateRunes()
  return new("Item"):Item(copy:BuildRaw())
end
'''
