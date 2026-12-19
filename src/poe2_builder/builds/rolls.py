"""Valeurs tirées sur les modificateurs d'un objet, et plages possibles.

Les lignes d'un unique ne changent jamais : seules leurs valeurs varient, dans une plage fixe. Cette plage vient de la base
d'uniques de PoB, ou du texte copié avec Ctrl+Alt+C, que PoB lit aussi (utile pour un unique qu'il ne connaît pas encore).
"""

# `poe2_rolls(item)` : pour chaque ligne explicite, { line, rolls = { { value, min?, max? } }, known, ignored }
ROLLS_LUA = r'''
local RANGE = "%(%-?[%d%.]+%-%-?[%d%.]+%)"

-- Découpe une ligne : nombres (avec leur plage s'ils en ont une), et texte où chacun est remplacé par #
local function tokens(line)
  local found, key, pos = {}, {}, 1
  while true do
    local rs, re = line:find(RANGE, pos)
    local ns, ne = line:find("%-?%d[%d%.]*", pos)
    if ns and line:sub(ne, ne) == "." then ne = ne - 1 end
    if not ns then break end
    if rs and rs <= ns then
      local min, max = line:sub(rs, re):match("%((%-?[%d%.]+)%-(%-?[%d%.]+)%)")
      min, max = tonumber(min), tonumber(max)
      if rs > 1 and line:sub(rs - 1, rs - 1) == "-" then min, max, rs = -max, -min, rs - 1 end -- « -(8-10)% »
      found[#found + 1] = { min = math.min(min, max), max = math.max(min, max), from = rs, to = re }
    else
      found[#found + 1] = { value = tonumber(line:sub(ns, ne)), from = ns, to = ne }
    end
    local t = found[#found]
    key[#key + 1] = line:sub(pos, t.from - 1)
    pos = t.to + 1
  end
  key[#key + 1] = line:sub(pos)
  return found, (table.concat(key, "#"):gsub("%+#", "#"))
end
poe2_tokens = tokens

function poe2_shown(l)
  return l.line:find(RANGE) and itemLib.applyRange(l.line, l.range or 0.5, l.valueScalar, l.corruptedRange) or l.line
end

function poe2_rolls(item)
  local out, templates = {}, {}
  local db = item:GetUniqueDBItem()
  for _, l in ipairs(db and db.explicitModLines or {}) do
    if db:CheckModLineVariant(l) then
      local found, key = tokens(l.line)
      templates[key] = templates[key] or {}
      table.insert(templates[key], found)
    end
  end
  for i, l in ipairs(item.explicitModLines or {}) do
    local shown = poe2_shown(l)
    local values, key = tokens(shown)
    local limits = l.line:find(RANGE) and tokens(l.line) or templates[key] and table.remove(templates[key], 1)
    local rolls = setmetatable({}, { __jsontype = "array" })
    for n, t in ipairs(values) do
      local limit = limits and limits[n]
      rolls[n] = { value = t.value, min = limit and limit.min, max = limit and limit.max }
    end
    out[i] = { line = shown, rolls = rolls, known = limits and true or false,
      ignored = l.extra and #(l.modList or {}) == 0 and true or nil }
  end
  return out
end

-- Remplace les nombres d'une ligne affichée
function poe2_set_rolls(line, values)
  local out, pos = {}, 1
  for n, t in ipairs((tokens(line))) do
    out[#out + 1] = line:sub(pos, t.from - 1)
    out[#out + 1] = tostring(values[n] or t.value)
    pos = t.to + 1
  end
  return table.concat(out) .. line:sub(pos)
end
'''
