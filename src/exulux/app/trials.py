"""Trying gems and items without changing the character, and reading them in screenshots."""
from __future__ import annotations

import base64
import binascii
import copy
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ..sheet.icons import delivered
from . import character as char
from . import screenshot, skill_panel
from .changes import Changes
from .core import in_engine


class Trials(Changes):
    def bank(self) -> dict:
        """Every gem, unique and base, for the pickers."""
        return {"gems": [self.gem_bank[k] for k in sorted(self.gem_bank, key=lambda k: k[1])], **self.item_bank}

    def picture(self, kind: str, name: str) -> Path | None:
        """Picture of a gem or item. It is downloaded the first time someone looks at it."""
        with self._pictures_lock:
            gem = self.gem_bank.get((kind, name))
            if not gem and kind not in ("unique", "base"):
                return None
            if kind == "skill":
                file = self.icons.get(gem.get("icon"))
                return file and delivered(self.assets, f"icons/{file}")
        file = self.pictures.get(kind, name)
        if not file and kind == "unique":  # too recent for the source: the picture of its base
            base = next((u["base"] for u in self.item_bank["uniques"] if u["name"] == name), None)
            file = base and self.pictures.get("base", base)
        return file and self.assets / "items" / file

    @in_engine
    def bench(self, id: int, skills: list[dict], index: int) -> dict:
        """What a skill does with these gems, and what it does on the character today."""
        state, draft = self.store.state(id), self._draft(self.store.state(id), skills)
        if type(index) is not int or not 0 <= index < len(skills):
            raise ValueError("Choose a skill first.")
        old = [s["name"] for s in self._skill_names(state)]
        name = skills[index]["name"]
        return {"now": self._measure(draft, index), "before": self._measure(state, old.index(name)) if name in old else None}

    @in_engine
    def supports(self, id: int, skills: list[dict], index: int, without: str = "") -> list[dict]:
        """Supports that work with a skill, most useful first. `without`: the support whose place is being filled."""
        state = self._draft(self.store.state(id), skills)

        def compute():
            self._load(state)
            self._loaded = None
            return self.workshop.supports(index + 1, without, char.FOCUS[state["focus"]], state["build"]["skills"][index].get("part"))
        if type(index) is not int or not 0 <= index < len(skills):
            raise ValueError("Choose a skill first.")
        return self._remember(state, f"supports {index} {without}", compute)

    @in_engine
    def uniques(self, id: int, slot: str) -> list[dict]:
        """Uniques that go in a slot, most useful first."""
        state = self.store.state(id)
        if not self._is_slot(slot):
            raise ValueError("This slot does not exist.")

        def compute():
            self._load(state)
            return self.workshop.uniques(slot, char.FOCUS[state["focus"]])
        return self._remember(state, f"uniques {slot}", compute)

    @in_engine
    def forge(self, id: int, slot: str, base: str, mods: list[str], level: int) -> dict:
        """A rare made of chosen modifiers, compared with the worn item, and what each other modifier would add."""
        if not isinstance(mods, list) or not all(isinstance(m, str) for m in mods) or type(level) is not int or not 1 <= level <= 100:
            raise ValueError("An item level goes from 1 to 100.")
        state = self.store.state(id)
        self._load(state)
        found = self.workshop.forge(slot if self._is_slot(slot) else "", base, mods, level, char.FOCUS[state["focus"]])
        if "error" in found:
            raise ValueError(found["error"])
        return found | {"found": self._compare(state, found["text"])}

    def screenshot(self, picture: str, what: str) -> dict:
        """Reads an item or gem names in a picture (base64). Nothing changes on the character."""
        try:
            data = base64.b64decode(picture, validate=True)
        except (binascii.Error, TypeError):
            raise ValueError("This picture cannot be read.") from None
        names = lambda kind: {n for k, n in self.gem_bank if k == kind}
        if what == "gems" and (rows := skill_panel.read(data, names("skill"))):
            return {"skills": [self._read_skill(row) for row in rows]}
        for invert in screenshot.TRIES:
            lines = screenshot.read_text(data, invert)
            if what == "gems":
                if found := screenshot.read_gems(lines, names("skill"), names("support")):
                    return {"skills": [s | {"level": None, "boosted": False, "cut": False, "supports": [
                        {"seen": None, "options": [n], "sure": True} for n in s["supports"]]} for s in found]}
                continue
            if not self._wordings:
                self._wordings = screenshot.Wordings(self._mod_lines())
            if found := screenshot.read_item(lines, self.item_bank["uniques"], [b["name"] for b in self.item_bank["bases"]], self._wordings):
                return found
        raise ValueError("No skill name was found in this picture. The game must be in English, with the names visible." if what == "gems"
                         else "No item was found in this picture. The game must be in English. Try again with only the item box in the picture.")

    def teach(self, icons: list[dict]) -> None:
        """Remembers which support the player saw in a socket: [{"seen": picture, "name": support}]."""
        taught = self.store.get("taught-icons", {})
        for icon in icons:
            if ("support", icon["name"]) not in self.gem_bank:
                raise ValueError("Path of Building does not know this support.")
            seen = screenshot.open_picture(base64.b64decode(icon["seen"])).convert("RGB")
            taught[icon["name"]] = (taught.get(icon["name"], []) + [skill_panel.taught(seen)])[-3:]
        self.store.set("taught-icons", taught)

    def _draft(self, state: dict, skills: list[dict]) -> dict:
        """The character with other gems: [{name, level, supports: [name]}]."""
        draft = copy.deepcopy(state)
        draft["build"]["skills"] = self._skill_list(skills, state)
        return draft

    def _measure(self, state: dict, index: int) -> dict | None:
        """Damage, cost and useless supports of skill number `index` of a character."""
        def compute():
            self._load(state)
            self._loaded = None  # the main skill of the engine changes
            return self.workshop.skill(index + 1, state["build"]["skills"][index].get("part"))
        return self._remember(state, f"skill {index}", compute)

    def _read_skill(self, row: dict) -> dict:
        """A skill of the game's panel, with the most likely names for each support icon. `others`: the rest of the supports it takes."""
        icons, supports, fitting = row.pop("icons"), [], self._fitting(row["name"])
        mine = self._icons(fitting) if icons else {}
        names = lambda file: sorted(self._shared[file] & set(fitting) or self._shared[file])
        for icon in icons:
            ranked = skill_panel.rank(icon, mine)[:6]
            if not ranked or ranked[0][0] < skill_panel.LIKELY + .05:  # Path of Building may be wrong about what works with this skill
                best = ranked[0][0] if ranked else 0
                stranger = skill_panel.rank(icon, self._icons([n for k, n in self.gem_bank if k == "support"]))[0]
                if stranger[0] > max(skill_panel.LIKELY, best + skill_panel.CLEAR):
                    ranked = [stranger, *ranked[:5]]
            first, second = ranked[0], ranked[1] if len(ranked) > 1 else (0, "")
            sure = first[0] > skill_panel.LIKELY and first[0] - second[0] > skill_panel.CLEAR and len(names(first[1])) == 1
            supports.append({"seen": skill_panel.as_text(icon), "options": [n for _, f in ranked for n in names(f)], "sure": sure})
        return row | {"supports": supports, "others": fitting if icons else []}

    def _icons(self, names: list[str]) -> dict[str, list]:
        """Icons of these supports, ready to compare, by file. Downloaded the first time."""
        with ThreadPoolExecutor(4) as pool:
            files = dict(zip(names, pool.map(lambda n: self.pictures.get("icon", n), names)))
        taught, out = self.store.get("taught-icons", {}), {}
        for name, file in files.items():
            if not file:
                continue
            if file not in self._prints:
                self._prints[file] = skill_panel.prints_of(Path(file))
            self._shared.setdefault(file, set()).add(name)
            out.setdefault(file, list(self._prints[file])).extend(taught.get(name, []))
        return out

    @in_engine
    def _fitting(self, skill: str) -> list[str]:
        """Supports that work with a skill on its own."""
        state = char.new("Reading", "Witch")
        state["build"]["skills"] = self._skill_list([{"name": skill}])

        def compute():
            self._load(state)
            self._loaded = None
            return self.workshop.fitting(1)
        return self._remember(state, "fitting", compute)
