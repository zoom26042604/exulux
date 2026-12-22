"""Path of Building (PoE2) calculation engine, driven from Python.

We load PoB's real Lua code (vendor/PathOfBuilding-PoE2) into an embedded
LuaJIT (lupa), through its HeadlessWrapper. No formula is written again here:
every number (DPS, EHP, resistances...) comes from PoB itself.
"""
from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path

from lupa.luajit21 import LuaRuntime

from ..paths import POB_DIR, POB_SRC

SHIM_DIR = Path(__file__).resolve().parent / "lua"

# Path of Building only gives an item the line of its base (the resistance of a ring, the charm slots of a belt) when it is
# made in its own window. An item written as text without it gets it here, at the middle of its range.
_WHOLE = r'''
function poe2_whole(text)
  if not text or text:find("\nImplicits: ") or text:find("%(implicit%)") then return text end
  local ok, item = pcall(function() return new("Item"):Item(text) end)
  if not ok or not item.base or item.rarity == "UNIQUE" or not item.base.implicit or #(item.implicitModLines or {}) > 0 then return text end
  item.implicitModLines = {}
  for line in (item.base.implicit .. "\n"):gmatch("([^\n]*)\n") do
    if line ~= "" then table.insert(item.implicitModLines, { line = itemLib.applyRange(line, 0.5) }) end
  end
  return item:BuildRaw()
end
'''

# Each time, Path of Building calculates a build three times: its numbers, the ones of its Calcs tab, and the start of its
# comparisons. Only the first are read here. The comparisons are prepared when someone asks for them, the Calcs tab never.
_LIGHT = r'''
local tab = common.classes.CalcsTab
poe2_whole_output = tab.BuildOutput
function tab:BuildOutput(...)
  if poe2_reading then return end
  local calcs = self.calcs
  self.calcs = setmetatable({
    buildOutput = function(b, mode, ...)
      if mode == "CALCS" then return self.mainEnv end
      return calcs.buildOutput(b, mode, ...)
    end,
    getMiscCalculator = function() end,
  }, { __index = calcs })
  local ok, err = pcall(poe2_whole_output, self, ...)
  self.calcs, self.miscCalculator = calcs, nil
  if not ok then error(err, 0) end
end
function tab:GetMiscCalculator()
  if poe2_reading then return end
  if not self.miscCalculator then self.miscCalculator = { self.calcs.getMiscCalculator(self.build) } end
  return self.miscCalculator[1], self.miscCalculator[2]
end
function common.classes.TreeTab:Draw() end -- there is no screen to draw the tree on
function poe2_recalc()
  wipeGlobalCache()
  build.outputRevision, build.buildFlag = build.outputRevision + 1, false
  build.calcsTab:BuildOutput()
  build:RefreshSkillSelectControls(build.controls, build.mainSocketGroup, "") -- gives a skill the part it lacks
end
'''

_BOOT = r'''
-- PoB files start with a '#@' directive that the native loader ignores.
local function readsrc(path)
  local f = io.open(path, "rb")
  if not f and not path:match("^%a:") and not path:match("^/") then
    path = POB_SRC .. "/" .. path:gsub("^%.[/\\]", "")
    f = io.open(path, "rb")
  end
  assert(f, path .. ": No such file or directory"); local s = f:read("*a"); f:close()
  if s:sub(1, 3) == "\239\187\191" then s = s:sub(4) end
  return (s:gsub("^#[^\n]*", ""))
end
function loadfile(path) return loadstring(readsrc(path), "@" .. path) end
function dofile(path) return assert(loadfile(path))() end
-- No stdin when headless: PoB waits for "Enter" if it fails to start.
io.read = function() return "" end
arg = arg or {}
'''


@contextmanager
def _cwd(path: Path):
    old = Path.cwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(old)


class PobEngine:
    def __init__(self) -> None:
        if not POB_SRC.exists():
            raise RuntimeError("Path of Building is missing: run `uv run exulux setup` first.")
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        paths = ";".join(f"{p.as_posix()}/?.lua;{p.as_posix()}/?/init.lua" for p in (SHIM_DIR, POB_DIR / "runtime" / "lua"))
        self.lua.execute(f'package.path = "{paths};" .. package.path')
        self.lua.execute(f'POB_SRC = "{POB_SRC.as_posix()}"')
        self.lua.execute(_BOOT)
        with _cwd(POB_SRC):
            self.lua.execute('dofile("HeadlessWrapper.lua")')
        if self.lua.eval("__mainObject__.promptMsg"):
            raise RuntimeError(self.lua.eval("__mainObject__.promptMsg"))
        self.lua.execute(_WHOLE)
        self.lua.execute(_LIGHT)
        self.lua.execute("collectgarbage('collect')")  # what loading PoB's data left behind
        self.g = self.lua.globals()
        # The game gives plants a bonus while they are Overgrown. PoB reads its value but has no condition for it
        self.lua.execute('''data.skillStatMap["plant_skill_damage_+%_final_when_wet"] = {
          { name = "Damage", type = "MORE", flags = 0, keywordFlags = 0, { type = "Condition", var = "PlantsOvergrown" } } }''')

    # --- loading ----------------------------------------------------------
    def load_xml(self, xml: str, name: str = "build", calculate: bool = True) -> None:
        """`calculate`: False when the caller still has items to put on, and calculates once at the end."""
        # The build before leaves 100 MB or more of garbage. Lua would wait for its heap to double before collecting it,
        # and the memory it took is never given back to Windows: collecting first keeps the peak low. A collection takes
        # about 0.2 s, so only when the heap has grown well past PoB's own data (about 140 MB).
        self.lua.execute("if collectgarbage('count') > 250 * 1024 then collectgarbage('collect') end")
        self.g.poe2_reading = not calculate
        try:
            with _cwd(POB_SRC):
                self.g.loadBuildFromXML(xml, name)
        finally:
            self.g.poe2_reading = False

    def load_code(self, code: str) -> None:
        """PoB export code (base64 + zlib), the one you paste in 'Import'."""
        from ..builds.share_code import decode_pob_code
        self.load_xml(decode_pob_code(code))

    def run(self, lua_code: str):
        """Runs Lua in the PoB context (cwd = PoB's src/)."""
        with _cwd(POB_SRC):
            return self.lua.execute(lua_code)

    def recalc(self) -> None:
        """Forces a full recalculation: what a PoB frame does with buildFlag, without drawing its window."""
        with _cwd(POB_SRC):
            self.g.poe2_recalc()

    # --- reading the results ---------------------------------------------
    def stats(self, keys: list[str] | None = None) -> dict[str, float]:
        out = self.g.build.calcsTab.mainOutput
        if out is None:
            return {}
        items = {k: out[k] for k in keys} if keys else dict(out.items())
        return {k: v for k, v in items.items() if isinstance(v, (int, float))}

    def info(self) -> dict:
        b = self.g.build
        return {
            "class": b.spec.curClassName,
            "ascendancy": b.spec.curAscendClassName,
            "level": b.characterLevel,
        }
