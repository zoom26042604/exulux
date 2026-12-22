from exulux.builds.build_file import BuildFile
from exulux.builds.importer import load_into_engine
from exulux.paths import ROOT


def test_sample_build_is_calculated(engine, tree):
    load_into_engine(engine, BuildFile.load(ROOT / "tests/fixtures/builds/sample/late.build"), tree, level=90)
    assert engine.info()["ascendancy"] == "Oracle"
    s = engine.stats(["EnergyShield", "CombinedDPS"])
    assert s["EnergyShield"] > 0 and s["CombinedDPS"] > 0


def test_only_the_numbers_that_are_read_are_calculated(engine, tree):
    """Path of Building also calculates its Calcs tab and its comparisons each time. The numbers must not change without them."""
    build = BuildFile.load(ROOT / "tests/fixtures/builds/sample/late.build")
    load_into_engine(engine, build, tree, level=90)
    light = {k: v for k, v in engine.stats().items() if not isinstance(v, bool)}
    calculator = engine.run("""
      local tab = build.calcsTab
      assert(tab.miscCalculator == nil, "the comparisons wait until they are asked for")
      local _, base = tab:GetMiscCalculator()
      return base.TotalEHP""")
    whole = engine.run("""
      local tab, done = build.calcsTab, {}
      build.buildFlag = true
      wipeGlobalCache()
      poe2_whole_output(tab)
      for k, v in pairs(tab.mainOutput) do if type(v) == "number" then done[k] = v end end
      return done""")
    whole = dict(whole.items())
    assert light.keys() == whole.keys() and len(light) > 300
    assert [k for k in light if light[k] != whole[k] and light[k] == light[k]] == []
    assert calculator == whole["TotalEHP"]
