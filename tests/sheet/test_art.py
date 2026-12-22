import io
import json

from exulux.sheet import art

real_download = art.download  # read before the suite turns downloads off


def item(name, cls, file):
    return {"name": name, "item_class": cls, "is_alternate_art": False, "visual_identity": {"dds_file": file}}


def test_art_is_downloaded_once_and_missing_names_are_accepted(tmp_path, monkeypatch):
    files = {
        "base_items.min.json": json.dumps({"a": item("Iron Ring", "Ring", "Art/Ring.dds"),
                                           "b": item("Heft", "Support Skill Gem", "Art/Heft.dds"),
                                           "c": item("Blank", "Active Skill Gem", "Art/BlankGem.dds")}).encode(),
        "uniques.min.json": json.dumps({"x": item("Blackheart", "Ring", "Art/Blackheart.dds")}).encode(),
        "skill_gems.min.json": json.dumps({
            "x": {"base_item": {"display_name": "Heft"}, "gem_type": "support", "icon_dds_file": "Art/HeftIcon.dds"},
            "y": {"base_item": {"display_name": "Nameless"}, "gem_type": "support", "icon_dds_file": "4k/"}}).encode(),
        "Art/Ring.webp": b"ring", "Art/HeftIcon.webp": b"heft", "Art/Blackheart.webp": b"heart",
    }
    asked = []

    def fake(path):
        asked.append(path)
        return files[path]

    monkeypatch.setattr(art, "download", fake)
    for _ in range(2):
        g = art.GameArt(tmp_path / "out", tmp_path / "cache")
        assert (g.out / g.get("base", "Iron Ring")).read_bytes() == b"ring"
        assert g.get("unique", "Blackheart") and g.get("support", "Heft")
        assert (g.out / g.get("support", "Heft")).read_bytes() == b"heft" and g.get("icon", "Nameless") is None
        assert g.get("gem", "Blank") is None and g.get("base", "Unknown") is None
    assert len(asked) == len(files)


def test_page_survives_without_network(tmp_path):
    assert art.GameArt(tmp_path / "out", tmp_path / "cache").get("base", "Iron Ring") is None


def test_an_address_with_a_space_is_valid(monkeypatch):
    asked = []

    def fake(request, timeout):
        asked.append(request.full_url)
        return io.BytesIO(b"auspex")

    monkeypatch.setattr(art.urllib.request, "urlopen", fake)
    assert real_download("Art/The Auspex.webp") == b"auspex" and asked == [art.URL + "Art/The%20Auspex.webp"]


def test_quote_of_an_ascendancy(tmp_path, monkeypatch):
    table = {"a": {"characters": [{"name": "Oracle", "flavour_text": "There are many paths\r\nto achieve your goals...", "flavour_text_colour": "199,213,255"}]}}
    monkeypatch.setattr(art, "download", lambda path: json.dumps(table).encode())
    pictures = art.GameArt(tmp_path / "out", tmp_path / "cache")
    assert pictures.quote("Oracle") == {"text": "There are many paths to achieve your goals...", "colour": "199,213,255"}
    assert pictures.quote("Unknown") is None


def test_no_quote_without_network(tmp_path):
    assert art.GameArt(tmp_path / "out", tmp_path / "cache").quote("Oracle") is None


def test_no_picture_is_downloaded_when_the_player_turned_it_off(tmp_path, monkeypatch):
    asked = []

    def fake(path):
        asked.append(path)
        raise OSError

    monkeypatch.setattr(art, "download", fake)
    pictures = art.GameArt(tmp_path / "out", tmp_path / "cache")
    pictures.allow(False)
    assert pictures.get("base", "Iron Ring") is None and pictures.quote("Oracle") is None and not asked
    pictures.allow(True)
    assert pictures.get("base", "Iron Ring") is None and asked
