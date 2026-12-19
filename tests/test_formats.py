from pathlib import Path

from poe2_builder.formats.buildplanner import BuildFile, TreeIndex, to_pob_xml
from poe2_builder.formats.pob_code import decode_pob_code, encode_pob_code

BUILDS = Path(__file__).resolve().parents[1] / "data" / "builds"


def test_pob_code_roundtrip():
    xml = "<PathOfBuilding2><Build level=\"90\"/></PathOfBuilding2>"
    assert decode_pob_code(encode_pob_code(xml)) == xml


def test_buildfile_maps_to_known_tree_nodes():
    b = BuildFile.load(BUILDS / "raxx-plant-oracle-druid" / "endgame" / "2-endgame.build")
    xml, warnings = to_pob_xml(b, TreeIndex())
    assert 'className="Druid"' in xml and 'ascendClassName="Oracle"' in xml
    assert not [w for w in warnings if "passif" in w]
