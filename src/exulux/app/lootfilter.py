"""Loot filter of a build, act by act: a whole filter of our own, or the build's lines in front of the filter the player already uses.

The game reads filters from Documents/My Games/Path of Exile 2. Filters chosen on the website are kept in its
OnlineFilters folder; their first lines carry their name ("#name:")."""
from __future__ import annotations

import ctypes
import sys
import uuid
from pathlib import Path

NAME = "Exulux"
GENERAL = f"{NAME} for all.filter"
NO_FOLDER = "The folder of Path of Exile 2 was not found in your Documents. Start the game once, then try again."
# FilterBlade only opens a filter that has this comment near its top; its simulator then shows what ours does. The game ignores it
MARK = "# TYPE:     0-SOFT\n"
OWN = "own"  # the choice of a whole filter, instead of the file of another one
# White items of the right base are only marked: they drop often, and are worth an orb only now and then
QUIET = ["SetTextColor 64 224 208 255", "SetBorderColor 64 224 208 255"]
STYLE = ["SetFontSize 45", "SetTextColor 64 224 208 255", "SetBorderColor 64 224 208 255", "SetBackgroundColor 0 40 40 230",
         "PlayAlertSound 2 300", "PlayEffect Cyan", "MinimapIcon 0 Cyan Star"]


def _look(size: int, text: str, border: str = "", ground: str = "0 0 0 230", *more: str) -> list[str]:
    return [f"SetFontSize {size}", f"SetTextColor {text} 255", f"SetBorderColor {border or text} 255", f"SetBackgroundColor {ground}", *more]


# How our own filter shows things. Turquoise is always the build; the other colours are those the game uses
LOOKS = {
    "great": _look(45, "200 30 30", "200 30 30", "255 255 255 255", "PlayAlertSound 6 300", "PlayEffect Red", "MinimapIcon 0 Red Star"),
    "unique": _look(45, "222 120 50", "222 120 50", "50 25 8 240", "PlayAlertSound 3 300", "PlayEffect Brown", "MinimapIcon 0 Brown Star"),
    "good": _look(43, "30 22 10", "250 220 150", "225 180 100 255", "PlayAlertSound 1 250", "PlayEffect Yellow", "MinimapIcon 1 Yellow Circle"),
    "currency": _look(38, "225 190 130", "150 120 70"),
    "gem": _look(43, "120 230 220", "120 230 220", "10 40 60 240", "PlayAlertSound 1 250", "PlayEffect Blue", "MinimapIcon 1 Blue Triangle"),
    "quest": _look(43, "110 230 90", "110 230 90", "10 40 10 240", "PlayEffect Green", "MinimapIcon 1 Green Hexagon"),
    "map": _look(42, "235 235 235", "235 235 235", "50 50 60 240", "PlayAlertSound 4 250", "PlayEffect White", "MinimapIcon 1 White Square"),
    "rare": _look(42, "255 235 100", "64 224 208", "40 36 5 240", "PlayEffect Yellow Temp", "MinimapIcon 2 Yellow Diamond"),
    "magic": _look(38, "140 150 255", "64 224 208", "10 12 40 230"),
    "special": _look(43, "240 170 255", "240 170 255", "45 15 55 240", "PlayAlertSound 2 250", "PlayEffect Purple", "MinimapIcon 1 Purple Diamond"),
    "plain": ["SetFontSize 34", "SetBackgroundColor 0 0 0 200"],  # in the colours of the game
    "small": ["SetFontSize 28", "SetBackgroundColor 0 0 0 150"],
}


# What the page shows of these colours, in the order of the list
SHOWN = [("build", "Gear and runes of the build"), ("great", "The best currency"), ("good", "Good currency"), ("unique", "Uniques"),
         ("gem", "Uncut gems"), ("rare", "Rares of the kind you wear, jewels"), ("magic", "Magic items of the kind you wear"),
         ("map", "Maps and what opens them"), ("quest", "Quest items and keys"), ("special", "Exceptional items")]


def looks() -> list[dict]:
    """[{"name", "label", "text", "border", "ground"}]: the colours of our own filter, for the page."""
    def colour(lines: list[str], what: str) -> str:
        r, g, b, a = next(x for x in lines if x.startswith(what)).split()[1:]
        return f"rgb({r} {g} {b} / {int(a) / 255:.2f})"
    return [{"name": name, "label": label, **{k: colour(STYLE if name == "build" else LOOKS[name], what) for k, what in
                                (("text", "SetTextColor"), ("border", "SetBorderColor"), ("ground", "SetBackgroundColor"))}} for name, label in SHOWN]


def documents() -> Path:
    """The Documents folder, wherever Windows put it (OneDrive moves it)."""
    if sys.platform == "win32":
        guid = uuid.UUID("FDD39AD0-238F-46AF-ADB4-6C85480369C7")  # FOLDERID_Documents
        path = ctypes.c_wchar_p()
        buf = (ctypes.c_byte * 16).from_buffer_copy(guid.bytes_le)
        if ctypes.windll.shell32.SHGetKnownFolderPath(buf, 0, None, ctypes.byref(path)) == 0:
            try:
                return Path(path.value)
            finally:
                ctypes.windll.ole32.CoTaskMemFree(path)
    return Path.home() / "Documents"


def folder() -> Path:
    return documents() / "My Games" / "Path of Exile 2"


def _name(file: Path) -> str | None:
    with file.open(encoding="utf-8", errors="replace") as f:
        for _ in range(20):
            line = f.readline()
            if line.startswith("#name:"):
                return line[6:].strip()
    return None


def bases(where: Path | None = None) -> list[dict]:
    """Filters the player can keep after the build's own lines, the most recent first."""
    where = where or folder()
    found = [(f, f.stem) for f in where.glob("*.filter") if f.stem != NAME]
    found += [(f, f"{n} (website)") for f in (where / "OnlineFilters").glob("*") if f.is_file() and (n := _name(f))]
    used = _in_use(where)
    found.sort(key=lambda x: (x[0].name != used and x[0].stem != used, -x[0].stat().st_mtime))
    return [{"id": str(f.relative_to(where)), "name": f"{n}, in use" if used in (f.name, f.stem) else n} for f, n in found]


def _in_use(where: Path) -> str | None:
    """The filter the game loads, from its settings: the file of a website filter, or the name of one of the folder."""
    for config in where.glob("*_Config.ini"):
        for line in config.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("item_filter="):
                return line[12:].strip() or None
    return None


def _quoted(names) -> str:
    return " ".join(f'"{n}"' for n in sorted(set(names)))


def blocks(stages: list[dict]) -> str:
    """One block per act: the bases and runes of its gear to aim for, while the area level is that act's."""
    out = []

    def block(label, area, conditions, style):
        out.append("\n".join([f"Show # {NAME}: {label}", *(f"\t{x}" for x in area + conditions), *(f"\t{x}" for x in style)]))
    for s in stages:
        area = _area(s)
        if s["runes"]:
            block(f"runes of {s['label']}", area, [f"BaseType == {_quoted(s['runes'])}"], STYLE)
        if s.get("uniques"):
            block(f"uniques of {s['label']}", area, ["Rarity Unique", f"BaseType == {_quoted(s['uniques'])}"], STYLE)
        if s["bases"]:
            block(f"gear of {s['label']}", area, ["Rarity Magic Rare", f"BaseType == {_quoted(s['bases'])}"], STYLE)
            block(f"white bases of {s['label']}", area, ["Rarity Normal", f"BaseType == {_quoted(s['bases'])}"], QUIET)
    return "\n\n".join(out)


def whole(stages: list[dict], names: dict, special: list[str], flasks: dict[str, int], every: bool = False) -> str:
    """Everything after the build's own bases: what to notice, gear of the kind the build wears, and what to hide.
    With `every`, for all characters at once: rares of every kind are shown, in the maps the ones that rolled well stand out.

    Only known gear is ever hidden. What no line knows, such as an item of a new patch, stays as the game shows it.
    `names` is the loot.json of the league, `special` the bases that drop only in a mechanic of the maps, `flasks` {name: level}."""
    out: list[str] = []
    worn, maps = list(names["classes"].values()), next(s["from"] for s in stages if s["to"] is None)
    jewellery = [c for c in worn if c in ("Amulets", "Rings", "Belts")]
    armour = [c for c in worn if c in ("Body Armours", "Helmets", "Gloves", "Boots")]
    big = [c for c in worn if c in ("Body Armours", "Bows", "Crossbows", "Quarterstaves", "Staves", "Talismans", "Traps") or c.startswith("Two Hand")]

    def show(label: str, look: str | None, *conditions: str) -> None:
        out.append("\n".join([f"{'Show' if look else 'Hide'} # {label}", *(f"\t{x}" for x in [*conditions, *(LOOKS[look] if look else [])])]))

    def one_of(kind: str, values) -> str:
        return f"{kind} == {_quoted(values)}"

    show("quest items and keys", "quest", one_of("Class", names["quest"]))
    show("the best currency", "great", one_of("BaseType", names["great"]))
    show("good currency", "good", one_of("BaseType", names["good"]))
    for size, least in (("good", 1000), ("currency", 200)):
        show("gold", size, f"StackSize >= {least if size == 'good' else least // 4}", one_of("BaseType", ["Gold"]), f"AreaLevel < {maps}")
        show("gold in maps", size, f"StackSize >= {least * 3}", one_of("BaseType", ["Gold"]), f"AreaLevel >= {maps}")
    show("a little gold", "small", one_of("BaseType", ["Gold"]))
    show("orbs and scrolls used up fast", "small", one_of("BaseType", names["supplies"]), f"AreaLevel >= {maps}")
    show("other currency", "currency", one_of("Class", names["currency"]))
    show("uniques", "unique", "Rarity Unique")
    show("spirit gems", "gem", 'BaseType "Uncut Spirit Gem"')
    for s in stages:
        if s["gem"] > 1:  # an uncut gem under the level of the act teaches nothing new
            show(f"skill gems too low for {s['label']}", "small", 'BaseType "Uncut Skill Gem"', f"GemLevel < {s['gem']}", *_area(s))
    show("gems", "gem", 'BaseType "Uncut Skill Gem" "Uncut Support Gem"')
    show("gems already cut", "gem", one_of("Class", ["Skill Gems", "Support Gems"]))
    show("runes and other augments", "currency", one_of("Class", ["Augment"]))
    show("jewels", "rare", one_of("Class", ["Jewels"]))
    show("maps and what opens them", "map", one_of("Class", names["maps"]))
    if special:
        show("bases found only in maps", "special", "Rarity Normal Magic Rare", one_of("BaseType", special))
    show("exceptional sockets", "special", "Sockets >= 3", one_of("Class", big))
    show("exceptional sockets", "special", "Sockets >= 2", one_of("Class", [c for c in worn if c not in big + jewellery + ["Quivers"]]))
    show("exceptional quality", "special", "Quality > 20", one_of("Class", worn))

    for s in stages:
        old = [n for n, level in flasks.items() if level < max((v for v in flasks.values() if v <= s["from"]), default=0)]
        if old:
            show(f"flasks too weak for {s['label']}", None, "Rarity Normal Magic", one_of("BaseType", old), *_area(s))
    if every:
        show("rares of the campaign", "rare", "Rarity Rare", one_of("Class", worn), f"AreaLevel < {maps}")
        show("rares that rolled well", "rare", "Rarity Rare", "UnidentifiedItemTier >= 4", one_of("Class", worn))
        show("jewellery", "rare", "Rarity Rare", one_of("Class", jewellery))
        show("other rares", "plain", "Rarity Rare", one_of("Class", worn))
        show("magic gear of the campaign", "plain", "Rarity Magic", one_of("Class", worn), f"AreaLevel < {maps}")
    for s in [] if every else _joined(stages):
        at = _area(s)
        for look, rarity in [("rare", "Rarity Rare")] + ([("magic", "Rarity Magic")] if s["to"] else []):
            if s["arms"]:
                show(f"weapons and off hands for {s['label']}", look, rarity, one_of("Class", s["arms"]), *at)
            for defence in sorted(s["defences"]):  # the build's kind of armour: its attributes, and what its passives raise
                show(f"{defence.lower()} for {s['label']}", look, rarity, one_of("Class", armour), *_defences(defence), *at)
            show(f"jewellery for {s['label']}", look, rarity, one_of("Class", jewellery), *at)

    show("flasks and charms", "plain", one_of("Class", ["Life Flasks", "Mana Flasks", "Charms"]), f"AreaLevel < {maps}")
    if not every:
        show("other magic gear of the first zones", "plain", "Rarity Magic", one_of("Class", worn), "AreaLevel <= 6")
    show("white gear of the first zones", "small", "Rarity Normal", one_of("Class", worn), "AreaLevel <= 3")
    show("gear to salvage for sockets", "small", "Sockets > 0", one_of("Class", worn), f"AreaLevel < {maps}")
    show("gear to salvage for quality", "small", "Quality >= 10", one_of("Class", worn), f"AreaLevel < {maps}")
    if not every:
        show("rares of another kind that rolled well", "plain", "Rarity Rare", "UnidentifiedItemTier >= 4", one_of("Class", worn))
        show("rares of another kind, to sell or salvage", "plain", "Rarity Rare", one_of("Class", worn), f"AreaLevel < {maps}")
    show("other white and magic gear" if every else "gear that is not for this build", None, "Rarity Normal Magic Rare", one_of("Class", worn))
    out.append("# Anything else: as the game shows it\nShow")
    return "\n\n".join(out)


def _joined(stages: list[dict]) -> list[dict]:
    """The acts one after the other that want the same kinds of gear, as one. The maps stay apart."""
    out: list[dict] = []
    for s in stages:
        if out and s["to"] and (out[-1]["arms"], out[-1]["defences"]) == (s["arms"], s["defences"]):
            out[-1] = out[-1] | {"to": s["to"], "label": f"{out[-1]['label'].split(' to ')[0]} to {s['label']}"}
        else:
            out.append(s)
    return out


def _area(s: dict) -> list[str]:
    return [f"AreaLevel >= {s['from']}"] + ([f"AreaLevel <= {s['to']}"] if s.get("to") else [])


def _defences(kind: str) -> list[str]:
    """Conditions of a kind of armour of Path of Building, such as "Armour/Evasion"."""
    has = kind.split("/")
    return [f"Base{name.replace(' ', '')} {'> 0' if name in has else '0'}" for name in ("Armour", "Evasion", "Energy Shield")]


def general(rest: str) -> str:
    return f"# {NAME}: one filter for all your characters. Made by Exulux.\n{MARK}\n{rest}"


def save_general(text: str) -> Path:
    """Saves the filter for every character. It has its own file, so the one of a build stays."""
    where = folder()
    if not where.is_dir():
        raise ValueError(NO_FOLDER)
    target = where / GENERAL
    target.write_text(text, encoding="utf-8")
    return target


def write(build: str, stages: list[dict], base: str | None, where: Path | None = None, rest: str | None = None) -> Path:
    """Writes Exulux.filter: the build's lines first, then our own filter (`rest`) or the chosen one, unchanged."""
    where = where or folder()
    if not where.is_dir():
        raise ValueError(NO_FOLDER)
    kept = rest or ""
    if base and rest is None:
        file = (where / base).resolve()
        if where.resolve() not in file.parents or not file.is_file():
            raise ValueError("This filter was not found.")
        kept = file.read_text(encoding="utf-8", errors="replace")
    head = (f"# {NAME}: the gear to aim for in {build}, act by act. Made by Exulux; save it again after you change the build.\n"
            f"# Then: {'a whole filter for this build' if rest else 'the filter ' + _name_or(base, where) if base else 'the game shows everything else as usual'}.\n")
    target = where / f"{NAME}.filter"
    target.write_text(f"{head}{MARK if rest else ''}\n{blocks(stages)}\n\n{kept}", encoding="utf-8")
    return target


def _name_or(base: str, where: Path) -> str:
    return next((b["name"] for b in bases(where) if b["id"] == base), base)
