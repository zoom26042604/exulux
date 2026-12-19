from poe2_builder.builds.share_code import decode_pob_code, encode_pob_code


def test_pob_code_roundtrip():
    xml = "<PathOfBuilding2><Build level=\"90\"/></PathOfBuilding2>"
    assert decode_pob_code(encode_pob_code(xml)) == xml
