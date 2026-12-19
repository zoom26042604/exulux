"""Conseils : chaque gain est un « et si » recalculé par PoB sur le personnage chargé dans le moteur."""
from __future__ import annotations

import json

from ..builds.rolls import ROLLS_LUA
from ..builds.runes import RUNES_LUA
from ..builds.tiers import TIERS_LUA
from ..pob import PobEngine

_LUA = TIERS_LUA + ROLLS_LUA + RUNES_LUA + r'''
local json = require "dkjson"
local function arr(t) return setmetatable(t or {}, { __jsontype = "array" }) end
local function finite(x) return type(x) == "number" and x == x and math.abs(x) < 1e300 and x or 0 end
local A = {}

-- Gain relatif, pondéré par la priorité du joueur (part des dégâts). `from` : résultat de départ.
local function gain(from, to, weight)
  local function up(key)
    local a, b = finite(from[key]), finite(to[key])
    return a > 0 and b / a - 1 or b > 0 and 1 or 0
  end
  local dps, ehp = up("CombinedDPS"), up("TotalEHP")
  return { dps = dps, ehp = ehp, score = weight * dps + (1 - weight) * ehp }
end

-- Chemins les plus courts depuis les passifs pris, en restant dans `allowed`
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

-- Itinéraire dans l'arbre visé : à chaque tour, le chemin qui rapporte le plus par point
function A.route(targets, limit, weight)
  local calc, base = build.calcsTab:GetMiscCalculator()
  local wanted = {}
  for id in targets:gmatch("%d+") do wanted[tonumber(id)] = true end
  local taken, steps, spent, current = {}, arr(), 0, base
  while spent < limit do
    local found, path, through = paths(taken, function(n) return wanted[n.id] end)
    local best
    for _, node in ipairs(found) do
      if big(node) or not through[node] then
        local way, add = path(node), {}
        for n in pairs(taken) do add[n] = true end
        for _, n in ipairs(way) do add[n] = true end
        local out = calc({ addNodes = add }, false)
        local g = gain(current, out, weight)
        local value = g.score / #way
        if not best or value > best.value + 1e-9 or math.abs(value - best.value) <= 1e-9 and #way < #best.way then
          -- calc réutilise parfois sa table de résultats : on garde des copies
          best = { value = value, way = way, g = g, out = { CombinedDPS = out.CombinedDPS, TotalEHP = out.TotalEHP } }
        end
      end
    end
    if not best then break end
    for _, n in ipairs(best.way) do taken[n] = true end
    spent, current = spent + #best.way, best.out
    steps[#steps + 1] = describe(best.way, best.g)
  end
  return json.encode(steps)
end

-- Passifs importants tout proches, hors de l'arbre visé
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

-- Plus court chemin vers un passif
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

-- Meilleur tier accessible au niveau du personnage, pour chaque série d'affixes de la base
local function reachable(item)
  local series = {}
  for id, mod in pairs(item.affixes or {}) do
    if (mod.type == "Prefix" or mod.type == "Suffix") and mod.weightKey and mod.level <= build.characterLevel
      and item:GetModSpawnWeight(mod) > 0 then
      local key = mod.type
      for _, line in ipairs(mod) do key = key .. "|" .. line:gsub("[%d%.]+", "#"):gsub("%(#%-#%)", "#") end
      local old = series[key]
      if not old or mod.level > old.mod.level or mod.level == old.mod.level and id > old.id then series[key] = { id = id, mod = mod } end
    end
  end
  local list = {}
  for _, s in pairs(series) do
    s.lines = {}
    for i, line in ipairs(s.mod) do s.lines[i] = itemLib.applyRange(line, 0.5) end
    list[#list + 1] = s
  end
  table.sort(list, function(a, b) return a.id < b.id end)
  return list
end

-- Le même objet, avec d'autres valeurs sur ses lignes : { [ligne] = { nombres } }
local function reroll(item, values)
  local copy = new("Item"):Item(item:BuildRaw())
  for i, l in ipairs(copy.explicitModLines) do
    local shown = poe2_shown(l)
    l.line, l.range = values[i] and poe2_set_rolls(shown, values[i]) or shown, nil
  end
  return copy:BuildRaw()
end

-- Ce qu'apporteraient les meilleures valeurs possibles d'un unique, dont les lignes ne changent pas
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

-- Une pièce : ce que vaut l'actuelle, ce que vaudrait une trouvaille correcte, et les mods à chercher
function A.gear(slotName, weight)
  local slot = build.itemsTab.slots[slotName]
  local item = slot and build.itemsTab.items[slot.selItemId]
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
    if #look < 6 then look[#look + 1] = { lines = arr(m.lines), kind = m.mod.type, dps = m.g.dps, ehp = m.g.ehp } end
  end
  local found = with(pick)
  local example = arr()
  for _, m in ipairs(pick) do for _, l in ipairs(m.lines) do example[#example + 1] = l end end
  local g = gain(base, found, weight)
  return json.encode({ slot = slotName, name = item.title or item.name, base = item.baseName, rarity = item.rarity,
    perfect = item.rarity == "UNIQUE" and perfect(slotName, item, calc, base, weight) or nil,
    sockets = poe2_sockets(item), look = look, example = example, dps = g.dps, ehp = g.ehp, score = g.score })
end

local KEYS = { "CombinedDPS", "TotalEHP", "Life", "EnergyShield", "Mana", "Spirit", "Armour", "Evasion", "FireResist", "ColdResist",
  "LightningResist", "ChaosResist", "MovementSpeedMod" }

-- Un objet collé, essayé dans chaque emplacement possible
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
    if not slot.nodeId and not name:find("Swap") and build.itemsTab:IsItemValidForSlot(item, name) then names[#names + 1] = name end
  end
  table.sort(names)
  for _, name in ipairs(names) do
    local old = build.itemsTab.items[build.itemsTab.slots[name].selItemId]
    local entry = { slot = name, current = old and (old.title or old.name), changes = arr(), lost = arr() }
    if not name:find("Flask") and not name:find("Charm") then
      local out = calc({ repSlotName = name, repItem = item }, false)
      local g = gain(base, out, weight)
      entry.dps, entry.ehp, entry.score = g.dps, g.ehp, g.score
      for _, k in ipairs(KEYS) do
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
    level = item.requirements and item.requirements.level, implicits = fixed, mods = mods, sockets = poe2_sockets(item) }, slots = slots })
end

-- Build ouvert dans PoB -> forme d'un fichier .build, avec le texte complet des objets
function A.export()
  local export = LoadModule("Modules/BuildExportPoE2")
  local t = export.BuildTable(build, {}, { specIndex = build.treeTab.activeSpec, skillSetId = build.skillsTab.activeSkillSetId,
    itemSetId = build.itemsTab.activeItemSetId })
  -- Ni les départs de classe, ni les compétences données par un objet : le jeu les ajoute lui-même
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
    if item and not slot.nodeId then items[#items + 1] = { slot = name, raw = item:BuildRaw() } end
  end
  return json.encode({ class = build.spec.curClassName, level = build.characterLevel, ascendancy = t.ascendancy or "",
    passives = passives, skills = skills, items = items })
end

-- Liens entre passifs, et passifs de départ avec le nom de leur classe ou ascendance
function A.tree()
  local links, starts = {}, {}
  for id, n in pairs(build.spec.nodes) do
    local l = arr()
    for _, m in ipairs(n.linked or {}) do l[#l + 1] = m.id end
    links[tostring(id)] = l
  end
  for index, class in pairs(build.spec.tree.classes) do
    if class.startNodeId then starts[tostring(class.startNodeId)] = class.name end
    for _, a in pairs(class.classes or {}) do if a.startNodeId then starts[tostring(a.startNodeId)] = a.id or a.name end end
  end
  return json.encode({ links = links, starts = starts })
end

-- Change les valeurs de l'objet porté. Un unique ne sort pas de ses plages. Renvoie son nouveau texte, ou une erreur
function A.reroll(slotName, values)
  values = json.decode(values)
  local slot = build.itemsTab.slots[slotName]
  local item = slot and build.itemsTab.items[slot.selItemId]
  if not item then return json.encode({ error = "This slot is empty." }) end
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
  return json.encode({ raw = reroll(item, wanted) })
end

local function worn(slotName)
  local slot = build.itemsTab.slots[slotName]
  return slot and build.itemsTab.items[slot.selItemId]
end

-- Runes possibles dans la châsse n° `index` de l'objet porté, de la plus utile à la moins utile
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

-- Change les châsses de l'objet porté. Renvoie son nouveau texte, ou une erreur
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
  return json.encode({ raw = poe2_with_runes(item, names):BuildRaw() })
end

-- Uniques connus de PoB, et texte de l'un d'eux avec des valeurs moyennes
function A.uniques()
  local out = arr()
  for name, item in pairs(main.uniqueDB.list) do if item.base then out[#out + 1] = name end end
  table.sort(out)
  return json.encode(out)
end
function A.unique(name)
  local item = main.uniqueDB.list[name]
  if not item then return end
  local t = { "Rarity: UNIQUE", item.title, item.baseName }
  local fixed, mods = {}, {}
  for _, l in ipairs(item.implicitModLines) do if item:CheckModLineVariant(l) then fixed[#fixed + 1] = poe2_shown(l) end end
  for _, l in ipairs(item.explicitModLines) do if item:CheckModLineVariant(l) then mods[#mods + 1] = poe2_shown(l) end end
  t[#t + 1] = "Implicits: " .. #fixed
  for _, list in ipairs({ fixed, mods }) do for _, l in ipairs(list) do t[#t + 1] = l end end
  return json.encode(table.concat(t, "\n"))
end

function A.gems()
  local out = arr()
  for _, gem in pairs(build.data.gems) do
    local e = gem.grantedEffect
    if gem.gameId and e and not e.hidden then out[#out + 1] = { id = gem.gameId, name = gem.name, support = e.support and true or false } end
  end
  table.sort(out, function(a, b) return a.name == b.name and a.id < b.id or a.name < b.name end)
  return json.encode(out)
end
return A
'''

GEAR_SLOTS = ["Weapon 1", "Weapon 2", "Helmet", "Body Armour", "Gloves", "Boots", "Amulet", "Ring 1", "Ring 2", "Belt"]


class Advisor:
    def __init__(self, engine: PobEngine):
        self.engine = engine
        self._lua = engine.run(_LUA)

    def _call(self, name: str, *args):
        from ..paths import POB_SRC
        from ..pob.engine import _cwd
        with _cwd(POB_SRC):
            raw = self._lua[name](*args)
        return json.loads(raw) if raw else None

    def route(self, targets: set[int], points: int, weight: float) -> list[dict]:
        """Prochains passifs à prendre dans l'arbre visé, dans l'ordre."""
        return self._call("route", " ".join(map(str, sorted(targets))), points, weight)

    def nearby(self, targets: set[int], weight: float, reach: int = 4, count: int = 5) -> list[dict]:
        return self._call("nearby", " ".join(map(str, sorted(targets))), reach, count, weight)

    def path(self, node: int) -> list[str] | None:
        return self._call("path", node)

    def gear(self, weight: float) -> list[dict]:
        """Pièces portées, de la plus utile à remplacer à la moins utile."""
        found = [g for s in GEAR_SLOTS if (g := self._call("gear", s, weight))]
        return sorted(found, key=lambda g: -g["score"])

    def compare(self, text: str, weight: float) -> dict | None:
        return self._call("compare", text.replace("\r\n", "\n"), weight)

    def reroll(self, slot: str, values: dict[int, list[float]]) -> dict:
        """Change les valeurs de l'objet porté : {"raw": texte} ou {"error": raison}."""
        top = max(values, default=0)
        return self._call("reroll", slot, json.dumps([values.get(i, []) for i in range(1, top + 1)]))

    def runes(self, slot: str, index: int, weight: float) -> list[dict] | None:
        """Runes possibles dans une châsse (n° à partir de 1), la plus utile d'abord. Le gain se compte depuis une châsse vide."""
        return self._call("runes", slot, index, weight)

    def sockets(self, slot: str, names: list[str]) -> dict:
        """Change les châsses de l'objet porté : {"raw": texte} ou {"error": raison}."""
        return self._call("sockets", slot, json.dumps(names))

    def uniques(self) -> list[str]:
        return self._call("uniques")

    def unique(self, name: str) -> str | None:
        return self._call("unique", name)

    def export(self) -> dict:
        return self._call("export")

    def links(self) -> tuple[dict[int, set[int]], dict[int, str]]:
        """Voisins de chaque passif, et départs de l'arbre (classe ou ascendance)."""
        t = self._call("tree")
        return {int(k): set(v) for k, v in t["links"].items()}, {int(k): v for k, v in t["starts"].items()}

    def gems(self) -> list[dict]:
        return self._call("gems")
