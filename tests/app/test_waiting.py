"""Pages that need no calculation do not wait for the ones that do."""
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

import pytest

from exulux.app.service import App
from exulux.app.store import Store


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    folder = tmp_path_factory.mktemp("waiting")
    app = App(folder / "assets", Store(folder / "c.db"), log=folder / "none.txt")
    yield app
    app.close()


@contextmanager
def busy(app):
    """Path of Building is in the middle of a long calculation."""
    end = threading.Event()
    app._thread.submit(end.wait, 60)
    with ThreadPoolExecutor(8) as others:
        try:
            yield others, end
        finally:
            end.set()


def queued(app, count):
    limit = time.monotonic() + 10
    while app._thread.waiting() < count:
        assert time.monotonic() < limit, "nothing was asked to Path of Building"
        time.sleep(.01)


def test_pages_already_calculated_open_during_a_calculation(app):
    plan = app.create("Plan", "Druid", plan=True)
    id = app.create("Ada", "Druid", guide={"plan": plan})
    pages = {"overview": app.overview} | {
        name: lambda name=name: getattr(app, name)(id) for name in ("character", "advice", "route", "gear", "road", "goal")}
    before = {name: page() for name, page in pages.items()}
    with busy(app) as (others, _):
        asked = {name: others.submit(page) for name, page in pages.items()}
        time.sleep(3)
        late = [name for name, answer in asked.items() if not answer.done()]
    assert not late
    assert {name: answer.result() for name, answer in asked.items()} == before


def test_a_result_is_not_kept_for_a_build_that_changed_while_it_waited(app):
    plan = app.create("Moving", "Druid", plan=True)
    id = app.create("Bea", "Druid", guide={"plan": plan})
    app.update(plan, {"level": 30})
    with busy(app) as (others, end):
        change = others.submit(app.update, plan, {"level": 31})
        queued(app, 1)
        page = others.submit(app.route, id)
        queued(app, 2)
        end.set()
        change.result()
        page.result()
    app.update(plan, {"level": 30})
    assert app.route(id)["target"]["level"] == 30


def test_the_page_asked_last_is_calculated_first_and_changes_before_pages(app):
    """The player already left the pages asked before: they wait, and nothing is lost."""
    id, done = app.create("Cleo", "Druid"), []
    with busy(app) as (others, end):
        for count, (name, ask) in enumerate({
                "route": lambda: app.route(id), "gear": lambda: app.gear(id),
                "level": lambda: app.update(id, {"level": 5}), "name": lambda: app.update(id, {"name": "Cleopatra"})}.items(), 1):
            others.submit(ask).add_done_callback(lambda answer, name=name: done.append((name, answer.exception())))
            queued(app, count)
        end.set()
    assert done == [("level", None), ("name", None), ("gear", None), ("route", None)]


def test_road_loads_the_whole_build_once(app, monkeypatch):
    """Loading a build takes most of the time of the road."""
    plan = app.create("Long road", "Druid", plan=True)
    app.update(plan, {"level": 70})
    loaded, load = [], app.engine.load_xml
    monkeypatch.setattr(app.engine, "load_xml", lambda *args, **how: (loaded.append(1), load(*args, **how))[1])
    app.road(plan)
    assert 0 < len(loaded) <= len(app.campaign.acts) + 1


def test_what_is_calculated_in_advance_gives_way_and_ends_up_known(tmp_path):
    app = App(tmp_path / "assets", Store(tmp_path / "c.db"), log=tmp_path / "none.txt")
    try:
        plan = app.create("Ahead", "Druid", plan=True)
        id = app.create("Dora", "Druid", guide={"plan": plan})
        app.select(id)
        asked, wait = [], threading.Event()
        compute = app._compute

        def slow(state, what, f):  # the player asks for something as soon as the first act is on its way
            if app._thread.ahead() and what.startswith("goal") and not asked:
                asked.append(app._thread.submit(lambda: wait.set() or "changed"))
            return compute(state, what, f)
        app._compute = slow
        app.ahead.start()
        assert wait.wait(60) and asked[0].result(10) == "changed"
        state, limit = app.store.state(id), time.monotonic() + 90
        while app._known(app._result_key(state, "gear")) is None:  # the last page of the list
            assert time.monotonic() < limit, "the pages were not calculated in advance"
            time.sleep(.1)
        loaded, load = [], app.engine.load_xml
        app.engine.load_xml = lambda *args, **how: (loaded.append(1), load(*args, **how))[1]
        for page in (lambda: app.character(id), lambda: app.goal(id, 1), lambda: app.goal(id, 0), lambda: app.goal(id, 6), lambda: app.gear(id)):
            page()
        assert not loaded  # every page opens at once
    finally:
        app.close()


def test_closing_does_not_wait_for_what_is_calculated_in_advance(tmp_path):
    app = App(tmp_path / "assets", Store(tmp_path / "c.db"), log=tmp_path / "none.txt")
    app.select(app.create("Ends", "Druid", plan=True))
    app.ahead.start()
    time.sleep(.5)
    before = time.monotonic()
    app.close()
    assert time.monotonic() - before < 5


def test_a_change_does_not_wait_for_a_whole_page_calculated_in_advance(tmp_path):
    app = App(tmp_path / "assets", Store(tmp_path / "c.db"), log=tmp_path / "none.txt")
    try:
        id, started = app.create("Eve", "Druid"), threading.Event()
        app.select(id)
        asked = []
        app.advisor.gear = lambda weight: [started.set() or time.sleep(.1) or asked.append(1) or app.advisor.tree_sockets() for _ in range(100)]
        app.ahead.start()
        assert started.wait(60)
        app.update(id, {"level": 5})
        assert len(asked) < 20  # stopped between two questions
    finally:
        app.close()


def test_a_page_lets_a_change_go_first_and_is_still_answered(app):
    id, turns, inside = app.create("Fay", "Druid"), [], threading.Event()

    def compute():
        turns.append(1)
        inside.set()
        for _ in range(100 if len(turns) == 1 else 1):
            time.sleep(.05)
            app._give_way()
        return ["done"]
    with ThreadPoolExecutor(1) as other:
        page = other.submit(app._remember, app.store.state(id), "slow page", compute)
        assert inside.wait(10)
        before = time.monotonic()
        app.update(id, {"level": 7})
        assert time.monotonic() - before < 4
        assert page.result(20) == ["done"] and len(turns) == 2


def test_after_a_click_the_page_asks_first(tmp_path):
    app = App(tmp_path / "assets", Store(tmp_path / "c.db"), log=tmp_path / "none.txt")
    try:
        id, begun = app.create("Gus", "Druid"), []
        app.select(id)
        app.ahead.pages = lambda: [lambda: begun.append(time.monotonic())]
        app.ahead.start()
        for _ in range(4):  # clicks closer to each other than the calm it waits for
            time.sleep(.4)
            app.ahead.look()
        last, limit = time.monotonic(), time.monotonic() + 10
        assert not begun
        while not begun:
            assert time.monotonic() < limit
            time.sleep(.05)
        assert begun[0] - last > .8
    finally:
        app.close()
