"""Local web server of the application. It only listens on this computer."""
from __future__ import annotations

import json
import mimetypes
import re
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlsplit

from .. import paths
from ..paths import WEB
from . import lootfilter
from .service import App

# Assembly order. main.js starts the application.
SCRIPTS = ["core", "details", "equipment", "tree", "api", "size", "motion", "panels", "hud", "now", "bench", "plan", "gear", "item", "runes", "forge", "loot", "merchants", "goal", "gems", "sheet", "screenshot", "campaign", "builds",
           "guide", "settings", "update", "main"]
STYLES = ["tokens", "frame", "pieces", "tree", "campaign", "guide", "now", "gems", "sheet", "gear", "tools", "builds", "over"]
MAX_BODY = 20_000_000
mimetypes.add_type("image/webp", ".webp")
mimetypes.add_type("font/woff2", ".woff2")
mimetypes.add_type("text/javascript", ".js")  # the Windows registry may say otherwise

GET = {
    "overview": lambda app, id: app.overview(),
    "character": lambda app, id: app.character(id),
    "advice": lambda app, id: app.advice(id),
    "route": lambda app, id: app.route(id),
    "gear": lambda app, id: app.gear(id),
    "live": lambda app, id: app.live(id),
    "bank": lambda app, id: app.bank(),
    "goal": lambda app, id, act=0: app.goal(id, act),
    "goal-uniques": lambda app, id, act=0: app.goal_uniques(id, act),
    "extras": lambda app, id, act=0: app.extras(id, act),
    "road": lambda app, id: app.road(id),
    "jewels": lambda app, id: app.jewels(id),
    "release": lambda app, id: app.newer(),
    "filters": lambda app, id: {"list": lootfilter.bases() if lootfilter.folder().is_dir() else [], "looks": lootfilter.looks(), "own": bool(app.campaign.loot)},
    "vendor-search": lambda app, id, act=None: app.vendor_search(id, act),
}
POST = {
    "create": lambda app, id, d: {"id": app.create(
        d.get("name"), d.get("class", ""), d.get("text"), d.get("copy"), bool(d.get("plan")), d.get("guide"))},
    "release": lambda app, id, d: app.newer(bool(d.get("now"))),
    "update-start": lambda app, id, d: app.update_program(),
    "update-restart": lambda app, id, d: app.restart_program(),
    "update-cancel": lambda app, id, d: app.updater.cancel(),
    "select": lambda app, id, d: app.select(id),
    "delete": lambda app, id, d: app.delete(id),
    "update": lambda app, id, d: app.update(id, d),
    "size": lambda app, id, d: app.resize(d.get("size")),
    "motion": lambda app, id, d: app.animate(d.get("on")),
    "network": lambda app, id, d: app.network(d.get("what"), d.get("on")),
    "quest": lambda app, id, d: app.quest(id, d["reward"], d["value"]),
    "take": lambda app, id, d: app.take(id, d.get("nodes"), d.get("node")),
    "refund": lambda app, id, d: app.refund(id, d["node"]),
    "attribute": lambda app, id, d: app.attribute(id, d["node"], d["attribute"]),
    "compare": lambda app, id, d: app.compare(id, d["text"]),
    "equip": lambda app, id, d: app.equip(id, d["slot"], d.get("text")),
    "unique": lambda app, id, d: app.unique(d["name"]),
    "reroll": lambda app, id, d: app.reroll(id, d["slot"], d["values"], d.get("quality")),
    "runes": lambda app, id, d: app.runes(id, d["slot"], d["index"]),
    "sockets": lambda app, id, d: app.sockets(id, d["slot"], d["runes"]),
    "skills": lambda app, id, d: app.skills(id, d["skills"]),
    "bench": lambda app, id, d: app.bench(id, d["skills"], d["index"]),
    "supports": lambda app, id, d: app.supports(id, d["skills"], d["index"], d.get("without", "")),
    "uniques": lambda app, id, d: app.uniques(id, d["slot"]),
    "forge": lambda app, id, d: app.forge(id, d.get("slot", ""), d["base"], d["mods"], d["level"]),
    "screenshot": lambda app, id, d: app.screenshot(d["picture"], d["what"]),
    "teach": lambda app, id, d: app.teach(d["icons"]),
    "step": lambda app, id, d: app.step(id, d["step"], bool(d["done"])),
    "general-filter": lambda app, id, d: app.general_filter(),
    "loot-filter": lambda app, id, d: app.loot_filter(id, d.get("base")),
    "play": lambda app, id, d: app.play(id, d["play"]),
    "import": lambda app, id, d: app.import_build(id, d["text"]),
    "restore": lambda app, id, d: app.restore(id, d["entry"]),
    "add-backup": lambda app, id, d: app.add_backup(d["text"]),
    "log": lambda app, id, d: app.set_log(d["on"], d.get("path")),
    "apply-log": lambda app, id, d: app.apply_log(id, d["end"], d["accept"], d.get("attributes", {}), d.get("rewards", [])),
}


def bundle() -> dict[str, str]:
    """Script and style of the application, assembled in order."""
    read = lambda kind, names: "\n".join((WEB / kind / f"{n}.{'js' if kind == 'scripts' else 'css'}").read_text(encoding="utf-8") for n in names)
    return {"app.js": f"(() => {{\n{read('scripts', SCRIPTS)}\n}})();\n", "app.css": read("styles", STYLES)}


class Handler(BaseHTTPRequestHandler):
    app: App
    protocol_version = "HTTP/1.1"

    def log_message(self, format, *args) -> None:
        pass

    def _send(self, status: int, body: bytes, kind: str, **headers) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-cache")
        for k, v in headers.items():
            self.send_header(k.replace("_", "-"), v)
        try:
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)
        except ConnectionError:  # the page moved on before the answer
            self.close_connection = True

    def _json(self, status: int, data) -> None:
        self._send(status, json.dumps(data, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def _local(self) -> bool:
        """Refuses other sites open in the browser: hijacked domain name, or request coming from elsewhere."""
        port = self.server.server_address[1]
        allowed = {f"127.0.0.1:{port}", f"localhost:{port}"}
        origin = self.headers.get("Origin")
        return self.headers.get("Host") in allowed and (not origin or origin in {f"http://{h}" for h in allowed})

    def _api(self, call) -> None:
        try:
            self._json(200, call() if callable(call) else call)
        except LookupError as e:
            self._json(404, {"error": str(e) if not isinstance(e, KeyError) else f"Missing value: {e}"})
        except ValueError as e:
            self._json(400, {"error": str(e)})
        except Exception:  # unexpected PoB error: the tool keeps going, details are in the terminal
            traceback.print_exc()
            self._json(500, {"error": "Path of Building could not calculate this. Nothing was changed."})

    def do_GET(self) -> None:
        if not self._local():
            return self._json(403, {"error": "Local use only."})
        url = urlsplit(self.path)
        path, query = unquote(url.path), parse_qs(url.query)
        id = int(query["id"][0]) if re.fullmatch(r"\d+", query.get("id", [""])[0]) else 0
        if path == "/api/quote":
            return self._api(lambda: {"quote": self.app.pictures.quote(query.get("ascendancy", [""])[0])})
        if path.startswith("/api/"):
            action = GET.get(path[5:])
            more = [int(query["act"][0])] if re.fullmatch(r"\d", query.get("act", [""])[0]) and path in ("/api/goal", "/api/goal-uniques", "/api/extras", "/api/vendor-search") else []
            return self._api(lambda: action(self.app, id, *more)) if action else self._json(404, {"error": "Unknown request."})
        if path == "/":
            return self._file(WEB, "index.html")
        if path in ("/app.js", "/app.css"):
            return self._send(200, bundle()[path[1:]].encode(), f"{mimetypes.guess_type(path)[0]}; charset=utf-8")
        if path == "/app/files/character.build":
            return self._download(lambda: self.app.export(id))
        if path == "/app/files/builds.json":
            return self._download(lambda: ("exulux-builds.json", self.app.backup()))
        if path == "/app/files/loot.filter":
            return self._download(self.app.general_file, "text/plain")
        if found := re.fullmatch(r"/art/(skill|support|unique|base)/(.+)", path):
            file = self.app.picture(*found.groups())
            return self._picture(file)
        if found := re.fullmatch(r"/centre/([a-z-]+)", path):
            file = self.app.centre.picture(found[1])
            return self._picture(file)
        if path.startswith("/assets/"):
            ready = (paths.READY / path[8:]).is_file()
            return self._file(paths.READY if ready else self.app.assets, path[8:])
        self._json(404, {"error": "Unknown page."})

    do_HEAD = do_GET

    def do_POST(self) -> None:
        size = self.headers.get("Content-Length", "")
        if not size.isdigit() or int(size) > MAX_BODY:
            self.close_connection = True
            return self._json(413, {"error": "This is too long."})
        body = self.rfile.read(int(size))
        if not self._local() or not self.headers.get("Content-Type", "").startswith("application/json"):
            return self._json(403, {"error": "Local use only."})
        try:
            data = json.loads(body)
            id = data.pop("id", 0)
        except (ValueError, AttributeError, TypeError):
            return self._json(400, {"error": "This request cannot be read."})
        action = POST.get(self.path.removeprefix("/api/"))
        if not action:
            return self._json(404, {"error": "Unknown request."})
        self._api(lambda: action(self.app, id, data))
        self.app.ahead.look()

    def _download(self, call, kind: str = "application/json") -> None:
        try:
            name, text = call()
        except (ValueError, LookupError) as e:
            return self._json(404, {"error": str(e)})
        self._send(200, text.encode(), f"{kind}; charset=utf-8",
                   Content_Disposition=f"attachment; filename*=UTF-8''{quote(name)}")

    def _picture(self, file: Path | None) -> None:
        if not file:
            return self._json(404, {"error": "No picture."})
        root = paths.READY if file.is_relative_to(paths.READY) else self.app.assets
        self._file(root, file.relative_to(root).as_posix())

    def _file(self, root: Path, name: str) -> None:
        root = root.resolve()
        file = (root / name).resolve()
        if file.is_dir():
            file /= "index.html"
        if not file.is_relative_to(root) or not file.is_file():
            return self._json(404, {"error": "Unknown page."})
        kind = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
        self._send(200, file.read_bytes(), kind + ("; charset=utf-8" if kind.startswith("text/") else ""))


def make_server(app: App, port: int) -> ThreadingHTTPServer:
    handler = type("AppHandler", (Handler,), {"app": app})
    server = ThreadingHTTPServer(("127.0.0.1", port), handler)
    server.daemon_threads = True
    return server
