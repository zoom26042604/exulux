"""Moteur de calcul Path of Building (PoE2) piloté depuis Python.

On charge le vrai code Lua de PoB (vendor/PathOfBuilding-PoE2) dans un LuaJIT
embarqué (lupa), via son HeadlessWrapper. Aucune réimplémentation des formules :
tous les chiffres (DPS, EHP, résistances...) viennent de PoB lui-même.
"""
from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path

from lupa.luajit21 import LuaRuntime

from ..paths import POB_DIR, POB_SRC

SHIM_DIR = Path(__file__).resolve().parent / "lua"

_BOOT = r'''
-- Les fichiers PoB commencent par une directive '#@' que le chargeur natif ignore.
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
-- Pas de stdin en headless : PoB attend "Entrée" en cas d'erreur de démarrage.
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
            raise RuntimeError("Path of Building absent : lance d'abord `uv run exulux setup`.")
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        paths = ";".join(f"{p.as_posix()}/?.lua;{p.as_posix()}/?/init.lua" for p in (SHIM_DIR, POB_DIR / "runtime" / "lua"))
        self.lua.execute(f'package.path = "{paths};" .. package.path')
        self.lua.execute(f'POB_SRC = "{POB_SRC.as_posix()}"')
        self.lua.execute(_BOOT)
        with _cwd(POB_SRC):
            self.lua.execute('dofile("HeadlessWrapper.lua")')
        if self.lua.eval("__mainObject__.promptMsg"):
            raise RuntimeError(self.lua.eval("__mainObject__.promptMsg"))
        self.g = self.lua.globals()

    # --- chargement -------------------------------------------------------
    def load_xml(self, xml: str, name: str = "build") -> None:
        with _cwd(POB_SRC):
            self.g.loadBuildFromXML(xml, name)

    def load_code(self, code: str) -> None:
        """Code d'export PoB (base64 + zlib), celui qu'on colle dans 'Import'."""
        from ..builds.share_code import decode_pob_code
        self.load_xml(decode_pob_code(code))

    def run(self, lua_code: str):
        """Exécute du Lua dans le contexte PoB (cwd = src/ de PoB)."""
        with _cwd(POB_SRC):
            return self.lua.execute(lua_code)

    def recalc(self) -> None:
        """Force le recalcul complet (équivalent d'une frame PoB avec buildFlag)."""
        with _cwd(POB_SRC):
            self.lua.execute("build.buildFlag = true")
            self.g.runCallback("OnFrame")
            self.lua.execute("if build.buildFlag then build.calcsTab:BuildOutput() end")

    # --- lecture des résultats -------------------------------------------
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
