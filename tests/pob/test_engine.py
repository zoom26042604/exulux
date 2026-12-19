from poe2_builder.builds.build_file import BuildFile
from poe2_builder.builds.importer import load_into_engine
from poe2_builder.paths import ROOT


def test_sample_build_is_calculated(engine, tree):
    load_into_engine(engine, BuildFile.load(ROOT / "tests/fixtures/builds/sample/late.build"), tree, level=90)
    assert engine.info()["ascendancy"] == "Oracle"
    s = engine.stats(["EnergyShield", "CombinedDPS"])
    assert s["EnergyShield"] > 0 and s["CombinedDPS"] > 0
