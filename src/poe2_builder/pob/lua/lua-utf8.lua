-- Shim pur Lua de 'lua-utf8' pour faire tourner PoB en headless sous lupa.
-- PoB ne l'utilise que pour du formatage de nombres et l'édition de texte (UI) :
-- les fonctions string standard suffisent (les séparateurs de milliers sont ASCII).
local M = {}
M.reverse = string.reverse
M.gsub = string.gsub
M.match = string.match
M.sub = string.sub
M.find = string.find
M.len = string.len
function M.next(s, i, dir)
  i = (i or 0) + (dir or 1)
  if i < 1 or i > #s then return nil end
  return i
end
return M
