import pytest

from exulux.pob import PobEngine
from exulux.pob.tree import TreeIndex
from exulux.sheet.art import GameArt


@pytest.fixture(scope="session")
def engine():
    return PobEngine()


@pytest.fixture(scope="session")
def tree():
    # Fixed version: the builds of tests/fixtures do not follow the leagues.
    return TreeIndex("1_0")


@pytest.fixture(scope="session", autouse=True)
def no_network(tmp_path_factory):
    """No test downloads anything: item pictures are missing, and the page must do without them."""
    def refuse(path):
        raise OSError("network is off during tests")

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("exulux.sheet.art.download", refuse)
        mp.setattr(GameArt.__init__, "__defaults__", (tmp_path_factory.mktemp("repoe"),))
        yield
