import pytest

from poe2_builder.pob import PobEngine
from poe2_builder.pob.tree import TreeIndex


@pytest.fixture(scope="session")
def engine():
    return PobEngine()


@pytest.fixture(scope="session")
def tree():
    # Version fixe : les builds de tests/fixtures ne suivent pas les leagues.
    return TreeIndex("1_0")
