-- Pure Lua shim of 'lua-utf8' to run PoB headless under lupa.
-- PoB only uses it to format numbers and edit text (UI):
-- the standard string functions are enough (thousands separators are ASCII).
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
