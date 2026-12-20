"""Links to the official trade site for the items of a build, made like Path of Building's "Buy similar"."""
import base64
import gzip
import json
from urllib.parse import quote

from ..builds.rolls import ROLLS_LUA
from ..builds.tiers import TIERS_LUA
from ..pob import PobEngine

SITE = "https://www.pathofexile.com/trade2/search/poe2"

# One search per item of the build loaded in PoB: its kind of item and its modifiers, each from the bottom of the range
# shown on the Gear page. A unique is searched by its name.
_LUA = TIERS_LUA + ROLLS_LUA + r'''
local dkjson = require "dkjson"
local helpers = LoadModule("Classes/TradeHelpers")
local known = {}
for _, cat in ipairs(helpers.getTradeStats() or {}) do
  for _, entry in ipairs(cat.entries) do known[entry.id] = true end
end
local out = {}
for slotName, slot in pairs(build.itemsTab.slots) do
  local item = build.itemsTab.items[slot.selItemId]
  if item and (not slot.nodeId or build.spec.allocNodes[slot.nodeId]) then
    local query = { status = { option = "available" }, stats = { { type = "and", filters = {} } } }
    if item.rarity == "UNIQUE" or item.rarity == "RELIC" then
      query.name, query.type = item.title, item.baseName
    else
      local category = helpers.getTradeCategory(slotName, item)
      if category then query.filters = { type_filters = { filters = { category = { option = category } } } } end
      local tiers, wanted = poe2_tiers(item, item.explicitModLines or {}), {}
      for i, l in ipairs(item.explicitModLines or {}) do
        local t = tiers[i] and tiers[i].mods
        local line = t and #t == 1 and t[1].range and itemLib.applyRange(t[1].range, 0) or poe2_shown(l)
        local ok, hashes, value, invert = pcall(helpers.findTradeHash, line)
        local id
        for _, h in ipairs(ok and hashes or {}) do
          if not id and known["explicit.stat_" .. h] then id = "explicit.stat_" .. h end
        end
        if id then
          local filter = { id = id }
          if value then filter.value = invert and { max = -value } or { min = value } end
          wanted[#wanted + 1] = filter
        end
      end
      -- an item with most of these is already good: ask for all but one, three at most
      if #wanted > 0 then
        query.stats = { { type = "count", value = { min = math.max(1, math.min(3, #wanted - 1)) }, filters = wanted } }
      end
    end
    if query.name or #query.stats[1].filters > 0 then out[slotName] = dkjson.encode(query) end
  end
end
return dkjson.encode(out)
'''


def link(league: str, query: str) -> str:
    packed = base64.b64encode(gzip.compress(query.encode())).decode().replace("+", "-").replace("/", "_")
    return f"{SITE}/{quote(league, safe='')}/{packed}"


def links(eng: PobEngine, league: str) -> dict[str, str]:
    """Trade search of each item of the build just loaded, by slot."""
    found = json.loads(eng.run(_LUA)) or {}  # an empty Lua table comes back as a list
    return {slot: link(league, q) for slot, q in found.items()}
