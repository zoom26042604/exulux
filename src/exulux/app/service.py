"""The application: every part put together, with what its pages show first."""
from __future__ import annotations

from importlib.metadata import version

from ..sheet import extract
from ..sheet.assets import add_pictures, gem_cards, write_art
from . import character as char
from . import release
from .advice import Advice
from .copies import Copies
from .follow import Follow
from .trials import Trials


class App(Advice, Trials, Copies, Follow):
    def overview(self) -> dict:
        characters = [self._summary(c["id"]) for c in self.store.characters(self.league.id)]
        current = self.store.get("current")
        if current not in [c["id"] for c in characters]:
            current = characters[0]["id"] if characters else None
        return {"league": {"name": self.league.name, "gameVersion": self.league.game_version, "pobDate": self.league.pob_date,
                           "late": self.league.pob_may_be_late},
                "characters": characters, "current": current,
                "classes": (classes := sorted({c for c, _ in self.tree.ascendancies.values()})), "pictures": {c: self._picture(None, c) for c in classes},
                "conditions": char.CONDITIONS, "enemies": char.ENEMIES, "version": version("exulux"), "size": self.store.get("size", 85), "motion": self.store.get("motion"),
                "asks": {k: self.store.get(f"ask-{k}", True) for k in ("versions", "pictures")},
                "drops": {k: v for k, v in self.campaign.drops.items() if k in ("supportSockets", "supportTier", "jewels")},
                "acts": [{k: a[k] for k in ("act", "levels", "focus")} for a in self.campaign.acts]}

    def resize(self, size: int) -> None:
        """Keeps the size of the interface, in percent. The window of the application keeps nothing by itself."""
        if type(size) is not int or not 70 <= size <= 130:
            raise ValueError("The size goes from 70% to 130%.")
        self.store.set("size", size)

    def animate(self, on: bool | None) -> None:
        """Animations of the pages. None: the choice made in Windows."""
        if on is not None and type(on) is not bool:
            raise ValueError("Animations are on or off.")
        self.store.set("motion", on)

    def network(self, what: str, on: bool) -> None:
        """What Exulux may ask by itself: if there is a new version, and the pictures it lacks."""
        if what not in ("versions", "pictures") or type(on) is not bool:
            raise ValueError("This setting does not exist.")
        self.store.set(f"ask-{what}", on)
        if what == "pictures":
            self.pictures.allow(on)

    def character(self, id: int) -> dict:
        """Everything the character sheet shows."""
        state = self.store.state(id)

        def compute() -> dict:
            data = extract.loaded(self.engine, char.to_build(state, self.campaign), self._load(state))
            add_pictures(data, self.icons, self.pictures)
            names = {g["name"] for s in data["skills"] for g in s}
            return {"stage": data | {"label": state["name"], "text": "", "file": "character.build"},
                    "gems": gem_cards(self.engine, names, self.icons, self.pictures),
                    "art": write_art(data["ascendancy"] or "", data["class"], self.assets, self.icons)}
        return self._remember(state, "character", compute) | {
            "id": id, "plan": bool(state.get("plan")), "name": state["name"], "level": state["level"], "penalty": state["penalty"], "focus": state["focus"],
            "conditions": state["conditions"], "enemy": state.get("enemy", char.ENEMY), "points": char.points(state, self.campaign),
            "quests": state["quests"], "rewards": self.campaign.rewards, "skills": self._skill_names(state),
            "attributes": self._attributes(state), "follow": state.get("guide"), "target": self._target(state),
            "ascendancy": state["build"]["ascendancy"],
            "ascendancies": sorted(([i, a, self._picture(a, c)] for i, (c, a) in self.tree.ascendancies.items() if c == state["class"]), key=lambda x: x[1]),
            "history": self.store.history(id)}

    def newer(self, now: bool = False) -> dict:
        """The version to install, if there is one, and how its installation is going."""
        found = release.newer(self.store, now) or {}
        updated, self._updated = self._updated, None
        possible = "file" in found and self.updater.possible()
        return found | {"update": self.updater.state, "possible": possible, "weight": self.updater.weight(found) if possible else None, "updated": updated}

    def update_program(self) -> None:
        found = release.newer(self.store)
        if not found or "file" not in found or not self.updater.possible():
            raise ValueError("This version cannot be installed from here. Open its download page instead.")
        self.updater.start(found)

    def restart_program(self) -> None:
        if self.updater.state["step"] != "ready" or not self.updater.restart:
            raise ValueError("There is nothing to install yet.")
        self.updater.restart()

    def _summary(self, id: int) -> dict:
        s = self.store.state(id)
        target = self._target(s)
        ascendancy = self.tree.ascendancies.get(s["build"]["ascendancy"], (None, None))[1]
        return {"id": id, "name": s["name"], "plan": bool(s.get("plan")), "level": s["level"], "class": s["class"], "ascendancy": ascendancy,
                "art": self._picture(ascendancy, s["class"]), "aim": target and target["name"],
                "last": self.store.history(id, 1)[0]["at"]}
