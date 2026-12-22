"""Calculates in advance the pages of the open character, while the player reads or plays."""
from __future__ import annotations

import traceback
from threading import Event, Thread, local

from .worker import Paused

CALM = 1.0  # seconds without a request before going on: after a click, a page asks for several things in a row


class Ahead:
    """Asks for the same pages as the player would, one at a time, always behind what the player asks for."""

    def __init__(self, app) -> None:
        self._app, self._look, self._free, self._stop = app, Event(), Event(), False
        self._thread: Thread | None = None

    def start(self) -> None:
        """Not started by itself: a program that only wants a few numbers does not need the other pages."""
        if not self._thread:
            self._thread = Thread(target=self._run, name="Calculations in advance", daemon=True)
            self._thread.start()
            self.look()

    def look(self) -> None:
        """The character or the build may have changed: start again from what is open now. What is known costs nothing."""
        self._look.set()

    def stop(self) -> None:
        self._stop = True
        self._look.set()

    def pages(self) -> list:
        """The most likely first: the act being played, then the complete build, then the rest."""
        app = self._app
        id = app.store.get("current")
        try:
            state = app.store.state(id)
        except LookupError:
            return []
        out = [lambda: app.character(id)]
        if app._plan(state):
            acts = app.campaign.acts
            now = 0 if state.get("plan") else next((a["act"] for a in acts if state["level"] <= a["levels"][1]), 0)
            order = [now, 0, *(a["act"] for a in acts if a["act"] > now > 0), *(a["act"] for a in acts if a["act"] < now or not now)]
            out += [lambda act=act: app.goal(id, act) for act in dict.fromkeys(order)]
            out += [lambda: app.goal_uniques(id, now)]
        if not state.get("plan"):
            out += [lambda: app.advice(id)]
        return [*out, lambda: app.gear(id)]

    def _run(self) -> None:
        self._app.behind.on = True  # everything this thread asks waits behind the player
        while True:
            self._look.wait()
            while self._look.is_set() and not self._stop:
                self._look.clear()
                self._look.wait(CALM)
            if self._stop:
                return
            for page in self.pages():
                while not self._look.is_set():
                    try:
                        page()
                    except Paused:  # the player asked for something: go on after it
                        self._look.wait(CALM)
                        continue
                    except Exception:  # said to the player if this page is opened
                        if not self._stop:
                            traceback.print_exc()
                    break


class Behind(local):
    on = False
