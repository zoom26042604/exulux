"""Following the game through its own log: zone, level and passives taken. The player confirms every change."""
from __future__ import annotations

from pathlib import Path

from . import character as char
from . import game_log
from .changes import Changes
from .core import in_engine

ABOVE = 10  # an area this far above a character was entered by another one: they share the log
SCENE_TAIL = 400_000  # bytes read again at the end of the log to find the current zone


class Follow(Changes):
    def set_log(self, on: bool, path: str | None = None) -> None:
        missing = ValueError("The game log was not found. Give the full path of Client.txt, in the logs folder of the game.")
        if path:
            file = Path(path.strip().strip('"'))
            if file.name.lower() != "client.txt" or not file.is_file():
                raise missing
            self.store.set("log-path", str(file))
        log = self._log_path()
        if on and not log:
            raise missing
        self.store.set("log-on", bool(on))
        if on:
            for c in self.store.characters(self.league.id):  # we start from now
                self.store.set(f"log:{c['id']}", log.stat().st_size)

    def live(self, id: int) -> dict:
        """Current zone, and changes read in the log since the player's last answer."""
        log, state = self._log(), self.store.state(id)
        if not log:
            return {"on": False, "found": self._log_path() is not None}
        now = game_log.read(log, max(0, log.stat().st_size - SCENE_TAIL))
        here = [r for r in self.campaign.missing(state["quests"]) if now.scene and now.scene in (r["area"], r.get("turnIn"))]
        return {"on": True, "scene": now.scene, "sceneLevel": now.scene_level, "here": here, "changes": self._changes(id, state, log)}

    @in_engine
    def apply_log(self, id: int, end: int, accept: bool, attributes: dict, rewards: list[str]) -> None:
        """Applies (or dismisses) the changes shown, read up to position `end`."""
        log, state = self._log(), self.store.state(id)
        if not log:
            raise ValueError("The game log is not followed.")
        changes = accept and self._changes(id, state, log, end)
        if changes:
            usual = self._attribute(state)
            for r in rewards:
                self.campaign.check(r, True)

            def edit(s):
                s["level"] = changes["level"] or s["level"]
                s["penalty"] = s["penalty"] if changes["penalty"] is None else changes["penalty"]
                char.refund(s, [n["sid"] for n in changes["refunded"]])
                for n in changes["allocated"]:
                    choice = attributes.get(n["sid"], usual)
                    if choice not in char.ATTRIBUTES:
                        raise ValueError("Choose Strength, Dexterity or Intelligence.")
                    char.allocate(s, self.tree, [n["sid"]], choice)
                s["quests"] |= {r: True for r in rewards}
            self._change(id, "From the game log", edit)
        self.store.set(f"log:{id}", end)

    def _log_path(self) -> Path | None:
        if custom := self.store.get("log-path"):
            return Path(custom) if Path(custom).is_file() else None
        if not self._log_searched:
            self._default_log, self._log_searched = game_log.find(), True
        return self._default_log

    def _log(self) -> Path | None:
        """Log to read, if the player agreed to it."""
        return self._log_path() if self.store.get("log-on", False) else None

    def _changes(self, id: int, state: dict, log: Path, stop: int | None = None) -> dict | None:
        found = game_log.read(log, self.store.get(f"log:{id}", log.stat().st_size), stop)
        have = self._taken(state)
        ids = lambda names: [self.tree.by_string_id[i] for i in names if i in self.tree.by_string_id]
        refunded = [n for n in ids(found.refunded) if n in have]
        new = char.connected((have | self._starts_of(state)) - set(refunded), [n for n in ids(found.allocated) if n not in have], self.links)
        level = {n.casefold(): v for n, v in found.levels.items()}.get(state["name"].casefold(), 0)
        reached = [n for n in found.areas if n <= max(level, state["level"]) + ABOVE]
        penalty = min((self.campaign.penalty(n) for n in reached), default=0)
        node = lambda n: self._named(self.sid[n]) | {"attribute": bool(self.tree.nodes[str(n)].get("isAttribute"))}
        points = [{"scene": scene, "points": n, "rewards": r} for scene, n in found.points
                  if (r := self.campaign.points_from(state["quests"], scene, n))]
        out = {"end": found.end, "level": level if level > state["level"] else None,
               "penalty": penalty if penalty < state["penalty"] else None, "allocated": [node(n) for n in new],
               "refunded": [node(n) for n in refunded], "points": points}
        return out if any(out[k] for k in ("level", "penalty", "allocated", "refunded", "points")) else None
