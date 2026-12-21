"""Search text for the game's vendor and stash windows, made from the gear of a build.

The game's search box reads quoted terms; all of them must match, and each is a regular expression, without case.
The text has three terms, as players write it: the rarity, the item class, and one of the modifiers the build wants.
Each modifier is found by the shortest piece of its text that no other modifier of the game contains, so that an item
lights up only for what the build uses."""
from __future__ import annotations

import re
from collections import Counter

LIMIT = 250  # characters the search box takes
NUMBER = re.compile(r"\((-?[\d.]+)-(-?[\d.]+)\)|\d+(?:\.\d+)?")
# Lines of an item's own numbers, not of its modifiers: a piece must not light them up either
PROPERTIES = ["Armour: #", "Evasion Rating: #", "Energy Shield: #", "Physical Damage: #-#", "Fire Damage: #-#",
              "Cold Damage: #-#", "Lightning Damage: #-#", "Chaos Damage: #-#", "Critical Hit Chance: #%",
              "Attacks per Second: #", "Reload Time: #", "Block chance: #%", "Spirit: #", "Item Level: #", "Quality: +#%",
              "Requires: Level #", "Charm Slots: #", "Sockets: S S", "Limited to: #", "Rarity: Rare", "Rarity: Magic"]


def template(line: str) -> str:
    """A modifier's text with each number or range as #, so that every roll of it reads the same, whatever its sign."""
    return re.sub(r"[+\-\u2212]#", "#", NUMBER.sub("#", line)).strip()


def _render(piece: str) -> str:
    return "\\d+".join(re.escape(x).replace("\\ ", " ") for x in piece.split("#"))


def _example(t: str) -> str:
    return t.replace("#", "10")


def piece(wanted: str, allowed: set[str], pool: list[str]) -> str:
    """Shortest regular expression that finds `wanted` and no line of `pool` outside `allowed`. A line that holds the
    whole of a wanted modifier ("... to Fire Resistance while on Low Life") is the same stat with a condition: it may light up."""
    low = wanted.lower()
    keep = [a.lower() for a in allowed]
    others = [o for o in (p.lower() for p in pool) if not any(k in o for k in keep)]
    for size in range(3, len(low) + 1):
        found = [low[i:i + size] for i in range(len(low) - size + 1)]
        found = [f for f in dict.fromkeys(found) if "#" not in f and f.strip() == f and not any(f in o for o in others)]
        if found:
            return min(found, key=lambda f: (len(_render(f)), f))
    return _render(low)


def classes(names: list[str], every: list[str]) -> list[str]:
    """Shortest start of each item class that no other class of the game starts with (Ring and Rings alike)."""
    out = []
    for n in dict.fromkeys(x.lower() for x in names):
        rest = [e.lower() for e in every if e.lower() != n]
        size = next((s for s in range(2, len(n) + 1) if not any(r.startswith(n[:s]) for r in rest)), len(n))
        out.append(n[:size])
    return out


def searches(items: list[dict], every_class: list[str], pool: list[str]) -> list[dict]:
    """One search for the weapons, one for the armour and jewellery: together they would not fit in the box."""
    weapons = [i for i in items if i.get("slot", "").startswith(("Weapon", "Offhand"))]
    others = [i for i in items if i not in weapons]
    return [r | {"label": label} for label, group in (("Weapons", weapons), ("Armour and jewellery", others))
            if group and (r := search(group, every_class, pool))["found"]]


def search(items: list[dict], every_class: list[str], pool: list[str]) -> dict:
    """The search text of a build's gear: items are those of App.goal, with their class and modifiers."""
    counts = Counter(template(a.get("range") or m["line"]) for i in items for m in i.get("mods", [])
                     for a in (m.get("affixes") or [{}])[:1])
    wanted = [t for t, _ in counts.most_common()]  # a modifier the build wants on many slots comes first
    allowed = set(wanted)
    pool = sorted(set(map(template, pool + PROPERTIES)))
    rarity = '"y: (r|m)"'
    kinds = classes([i["class"] for i in items if i.get("class")], every_class)
    kind = f'"ss: ({"|".join(kinds)})"' if kinds else ""
    pieces, left = [], LIMIT - len(rarity) - len(kind) - 4
    for t in wanted:
        if any(re.search(p, _example(t), re.I) for p in pieces):
            continue  # already found by a shorter piece
        p = piece(t, allowed, pool)
        if len("|".join(pieces + [p])) > left:
            continue  # too long for what is left: a shorter one further down may still fit
        pieces.append(p)
    found = [t for t in wanted if any(re.search(p, _example(t), re.I) for p in pieces)]
    text = " ".join(x for x in (rarity, kind, f'"{"|".join(pieces)}"' if pieces else "") if x)
    return {"text": text, "found": found, "missed": [t for t in wanted if t not in found], "classes": kinds}
