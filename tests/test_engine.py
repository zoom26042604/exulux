from pathlib import Path

import pytest

from poe2_builder.engine import PobEngine
from poe2_builder.formats.buildplanner import BuildFile, TreeIndex, load_into_engine

BUILD = Path(__file__).resolve().parents[1] / "data/builds/raxx-plant-oracle-druid/endgame/2-endgame.build"


@pytest.fixture(scope="module")
def engine():
    return PobEngine()


def test_reference_build_is_calculated(engine):
    load_into_engine(engine, BuildFile.load(BUILD), TreeIndex(), level=90)
    assert engine.info()["ascendancy"] == "Oracle"
    s = engine.stats(["EnergyShield", "CombinedDPS"])
    assert s["EnergyShield"] > 3000 and s["CombinedDPS"] > 0
