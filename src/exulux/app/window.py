"""Exulux as a real program: its own window, without browser or terminal (`uv run exulux app`, or installed)."""
from __future__ import annotations

import ctypes
import hashlib
import html
import os
import sys
import threading
import traceback
from contextlib import suppress
from importlib.metadata import version
from pathlib import Path

from ..paths import DATA, FROZEN, OUTPUT
from . import patch
from .store import Store

TITLE = "Exulux"
PROGRAM = Path(sys.executable).parent  # once installed
# The installer waits for this name to be free. Another data folder is another Exulux, for trials
MUTEX = "ExuluxWindow" + (hashlib.md5(str(DATA).encode()).hexdigest() if os.environ.get("EXULUX_DATA_DIR") else "")
GROUND = "#171513"  # same ground as tokens.css, so the window does not flash
_PAGE = """<!doctype html><meta charset="utf-8"><style>html{{height:100%;background:{ground};color:#e4ddd3;font:18px/1.5 Constantia,serif}}
body{{height:100%;margin:0;display:grid;place-content:center;padding:0 2rem;box-sizing:border-box}}p{{margin:.25rem 0;max-width:40rem}}
small{{color:#aaa196}}</style>{body}"""


def _update() -> bool:
    """Puts the downloaded version in place, if there is one, and starts it. True: this version has nothing left to do."""
    if not patch.waiting(PROGRAM):
        return False
    _let_go()
    if patch.apply(PROGRAM):
        return True
    _already_open()  # this version goes on
    return False


def _page(body: str) -> str:
    return _PAGE.format(ground=GROUND, body=body)


def _already_open() -> bool:
    """One window at a time: if it already exists, bring it to the front."""
    if sys.platform != "win32":
        return False
    kernel, user = ctypes.WinDLL("kernel32", use_last_error=True), ctypes.windll.user32
    _already_open.mutex = kernel.CreateMutexW(None, False, MUTEX)  # type: ignore[attr-defined]
    if ctypes.get_last_error() != 183:  # ERROR_ALREADY_EXISTS
        return False
    if window := user.FindWindowW(None, TITLE):
        user.ShowWindow(window, 9)  # SW_RESTORE
        user.SetForegroundWindow(window)
    return True


def _let_go() -> None:
    """The version that takes over must not believe that a window is open."""
    ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(_already_open.mutex))  # type: ignore[attr-defined]


def _placement(window, wanted: list[int] | None = None) -> list[int]:
    """Place, size and state of the window, as Windows keeps them; `wanted` puts them back. Windows brings a window left on a screen
    that is gone back into sight."""
    place = (ctypes.c_int * 11)(44)  # WINDOWPLACEMENT: size, flags, state, two points, then the four sides
    handle = ctypes.c_void_p(window.native.Handle.ToInt64())
    if wanted:
        place[:] = [44, 0, 3 if wanted[2] == 3 else 1, *wanted[3:]]  # maximized or normal, never minimized
        ctypes.windll.user32.SetWindowPlacement(handle, place)
    ctypes.windll.user32.GetWindowPlacement(handle, place)
    return [*place]


def _is_placement(value) -> bool:
    return isinstance(value, list) and len(value) == 11 and all(type(x) is int and abs(x) < 1 << 31 for x in value)


def run() -> None:
    if _already_open():
        return
    DATA.mkdir(parents=True, exist_ok=True)
    log = DATA / "exulux.log"
    if FROZEN:  # no terminal: messages go to a file, emptied at each start
        sys.stdout = sys.stderr = log.open("w", encoding="utf-8", buffering=1)
        if _update():
            return

    import webview
    webview.settings["ALLOW_DOWNLOADS"] = True
    try:
        store = Store()
    except Exception:  # `start` meets it again, and says it in the window
        store = None
    window = webview.create_window(TITLE, html=_page("<p>Starting Path of Building</p>"), width=1380, height=920,
                                   min_size=(400, 600), background_color=GROUND, text_select=True)
    assert window is not None
    placed = store.get("window") if store else None
    if store and sys.platform == "win32":
        window.events.before_show += lambda: _placement(window, placed) if _is_placement(placed) else None
        window.events.closing += lambda: store.set("window", _placement(window))
    running: list = []
    broken = threading.Event()
    restart = threading.Event()
    update: list[Path] = []  # installer to start once everything is closed

    def install(path: Path) -> None:
        update.append(path)
        window.destroy()

    def restart_now() -> None:
        restart.set()
        window.destroy()

    def start() -> None:
        try:
            from .server import make_server
            from .service import App
            app = App(OUTPUT / "app", store)
            app.updater.install, app.updater.restart = install, restart_now
            server = make_server(app, 0)  # free port chosen by Windows
            running.extend([server, app])
            threading.Thread(target=server.serve_forever, daemon=True).start()
            app.ahead.start()
            window.load_url(f"http://127.0.0.1:{server.server_address[1]}/")
        except Exception as e:
            traceback.print_exc()
            broken.set()
            window.load_html(_page(f"<p>Exulux could not start.</p><p>{html.escape(str(e))}</p><p><small>Details are in {html.escape(str(log))}</small></p>"))
            return
        if FROZEN:
            with suppress(OSError):
                patch.started(PROGRAM)
                patch.rename_in_windows(PROGRAM, version("exulux"))

    webview.start(start, gui="edgechromium")
    if running:
        server, app = running
        server.shutdown()
        app.close()
    if update:
        from .release import run_installer
        run_installer(update[0])
    elif restart.is_set():
        if not _update():
            _let_go()
            patch.launch(PROGRAM)
    elif broken.is_set():
        sys.exit(1)  # after an update, tells the version before to come back
