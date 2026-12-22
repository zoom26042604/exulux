"""Exulux as a real program: its own window, without browser or terminal (`uv run exulux app`, or installed)."""
from __future__ import annotations

import ctypes
import html
import sys
import threading
import traceback
from pathlib import Path

from ..paths import DATA, FROZEN, OUTPUT

TITLE = "Exulux"
GROUND = "#171513"  # same ground as tokens.css, so the window does not flash
_PAGE = """<!doctype html><meta charset="utf-8"><style>html{{height:100%;background:{ground};color:#e4ddd3;font:18px/1.5 Constantia,serif}}
body{{height:100%;margin:0;display:grid;place-content:center;padding:0 2rem;box-sizing:border-box}}p{{margin:.25rem 0;max-width:40rem}}
small{{color:#aaa196}}</style>{body}"""


def _page(body: str) -> str:
    return _PAGE.format(ground=GROUND, body=body)


def _already_open() -> bool:
    """One window at a time: if it already exists, bring it to the front."""
    if sys.platform != "win32":
        return False
    kernel, user = ctypes.WinDLL("kernel32", use_last_error=True), ctypes.windll.user32
    _already_open.mutex = kernel.CreateMutexW(None, False, "ExuluxWindow")  # type: ignore[attr-defined]
    if ctypes.get_last_error() != 183:  # ERROR_ALREADY_EXISTS
        return False
    if window := user.FindWindowW(None, TITLE):
        user.ShowWindow(window, 9)  # SW_RESTORE
        user.SetForegroundWindow(window)
    return True


def run() -> None:
    if _already_open():
        return
    DATA.mkdir(parents=True, exist_ok=True)
    log = DATA / "exulux.log"
    if FROZEN:  # no terminal: messages go to a file, emptied at each start
        sys.stdout = sys.stderr = log.open("w", encoding="utf-8", buffering=1)

    import webview
    webview.settings["ALLOW_DOWNLOADS"] = True
    window = webview.create_window(TITLE, html=_page("<p>Starting Path of Building</p>"), width=1380, height=920,
                                   min_size=(400, 600), background_color=GROUND, text_select=True)
    assert window is not None
    running: list = []
    update: list[Path] = []  # installer to start once everything is closed

    def install(path: Path) -> None:
        update.append(path)
        window.destroy()

    def start() -> None:
        try:
            from .server import make_server
            from .service import App
            app = App(OUTPUT / "app")
            app.updater.install = install
            server = make_server(app, 0)  # free port chosen by Windows
            running.extend([server, app])
            threading.Thread(target=server.serve_forever, daemon=True).start()
            app.ahead.start()
            window.load_url(f"http://127.0.0.1:{server.server_address[1]}/")
        except Exception as e:
            traceback.print_exc()
            window.load_html(_page(f"<p>Exulux could not start.</p><p>{html.escape(str(e))}</p><p><small>Details are in {html.escape(str(log))}</small></p>"))

    webview.start(start, gui="edgechromium")
    if running:
        server, app = running
        server.shutdown()
        app.close()
    if update:
        from .release import run_installer
        run_installer(update[0])
