import pytest

from poe2_builder.pob import PobEngine
from poe2_builder.pob.tree import TreeIndex
from poe2_builder.site.art import GameArt


@pytest.fixture(scope="session")
def engine():
    return PobEngine()


@pytest.fixture(scope="session")
def tree():
    # Version fixe : les builds de tests/fixtures ne suivent pas les leagues.
    return TreeIndex("1_0")


@pytest.fixture(scope="session", autouse=True)
def no_network(tmp_path_factory):
    """Aucun test ne télécharge : les images d'objets manquent, et la page doit s'en passer."""
    def refuse(path):
        raise OSError("réseau coupé pendant les tests")

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr("poe2_builder.site.art.download", refuse)
        mp.setattr(GameArt.__init__, "__defaults__", (tmp_path_factory.mktemp("repoe"),))
        yield
