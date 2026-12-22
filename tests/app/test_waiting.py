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
    while app._thread._work_queue.qsize() < count:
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
