"""Reading the Skills panel: a drawn panel and drawn icons, without the text recognition of Windows."""
import io

import pytest
from PIL import Image, ImageDraw

from exulux.app import skill_panel
from exulux.app.screenshot import Line, Word

LEFT, ROWS = 167, {"Spark": 181, "Frost Bomb": 330, "Entangle": 478}


def icon(color, shape) -> Image.Image:
    im = Image.new("RGBA", (88, 88), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((0, 0, 87, 87), fill=color)
    shape(d)
    return im


ICONS = {
    "Cross": icon("#2040c0", lambda d: (d.rectangle((38, 10, 50, 78), fill="white"), d.rectangle((10, 38, 78, 50), fill="white"))),
    "Moon": icon("#c03020", lambda d: (d.ellipse((20, 15, 70, 65), fill="#ffe080"), d.ellipse((35, 10, 80, 55), fill="#c03020"))),
    "Bars": icon("#208030", lambda d: [d.rectangle((15 + 22 * i, 20, 25 + 22 * i, 68), fill="#e0ffe0") for i in range(3)]),
}


def panel(scale=1.0, height=560) -> bytes:
    im = Image.new("RGB", (900, 560), "#15120f")
    d = ImageDraw.Draw(im)
    for name, supports in {"Spark": ["Cross", "Moon", None], "Frost Bomb": [None], "Entangle": ["Bars"]}.items():
        for i, support in enumerate(supports):
            x, y = LEFT + 46 + 80 * i, ROWS[name] + 62
            d.ellipse((x - 20, y - 20, x + 20, y + 20), fill="#c8a050")
            d.ellipse((x - 16, y - 16, x + 16, y + 16), fill="#080605")
            if support:
                small = ICONS[support].resize((31, 31), Image.LANCZOS)
                im.paste(small, (x - 15, y - 15), small)
    im = im.crop((0, 0, 900, height)).resize((round(900 * scale), round(height * scale)), Image.LANCZOS)
    out = io.BytesIO()
    im.save(out, "PNG")
    return out.getvalue()


@pytest.fixture
def text(monkeypatch):
    """Windows would read these names. The scale is the one of the picture given first."""
    def use(scale=1.0):
        def scan(picture, invert=True, zoom=3):
            if picture.width < 200 * scale:
                return [Line([Word(0, 0, 10, 10, "1 3")])]
            shift = 0 if picture.width > 600 * scale else LEFT * scale - 12 * scale
            return [Line([Word(LEFT * scale - shift, (y - 8) * scale, 90 * scale, 16 * scale, n.upper().replace("FROST", "FR�ST")),
                          Word((LEFT + 188) * scale - shift, (y - 8) * scale, 40 * scale, 16 * scale, "LEV�L:")]) for n, y in ROWS.items()]
        monkeypatch.setattr(skill_panel, "scan", scan)
    return use


@pytest.mark.parametrize("scale", [1.0, 1.5, 2.0])
def test_names_levels_and_sockets(text, scale):
    text(scale)
    rows = skill_panel.read(panel(scale), {"Spark", "Frost Bomb", "Entangle", "Arc"})
    assert [(r["name"], r["level"], len(r["icons"]), r["cut"]) for r in rows] == [
        ("Spark", 13, 2, False), ("Frost Bomb", 13, 0, False), ("Entangle", 13, 1, False)]


def test_icons_are_recognised(text, tmp_path):
    text()
    known = {}
    for name, im in ICONS.items():
        im.save(tmp_path / f"{name}.png")
        known[name] = skill_panel.prints_of(tmp_path / f"{name}.png")
    rows = skill_panel.read(panel(), {"Spark", "Frost Bomb", "Entangle"})
    assert [skill_panel.rank(i, known)[0][1] for r in rows for i in r["icons"]] == ["Cross", "Moon", "Bars"]


def test_sockets_cut_by_the_edge_are_not_guessed(text):
    text()
    last = skill_panel.read(panel(height=542), {"Spark", "Frost Bomb", "Entangle"})[-1]
    assert last["name"] == "Entangle" and last["cut"] and not last["icons"]


def test_sockets_hidden_by_the_edge_are_not_empty_ones(text):
    text()
    last = skill_panel.read(panel(height=524), {"Spark", "Frost Bomb", "Entangle"})[-1]  # only the top of the ring shows
    assert last["name"] == "Entangle" and last["cut"] and not last["icons"]


def test_other_pictures_are_not_a_panel(monkeypatch):
    monkeypatch.setattr(skill_panel, "scan", lambda *_: [Line([Word(0, 0, 50, 10, "Spark")])])
    assert skill_panel.read(panel(), {"Spark"}) == []
