"""Serveur web local du compagnon. Il n'écoute que sur cet ordinateur."""
from __future__ import annotations

import json
import mimetypes
import re
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlsplit

from ..paths import SITE
from .service import Companion

WEB = Path(__file__).parent / "web"
SHARED = Path(__file__).parents[1] / "site" / "web" / "scripts"
# Blocs communs avec les pages de guide, puis ceux du compagnon. main.js démarre l'application.
SHARED_SCRIPTS = ["core", "details", "numbers", "equipment", "skills", "tree"]
SCRIPTS = ["api", "now", "character", "item", "campaign", "builds", "settings", "main"]
STYLES = ["app"]
MAX_BODY = 20_000_000
# Ajouté aux pages de guide : retour au compagnon, et liens extérieurs dans le vrai navigateur
GUIDE_EXTRA = b"""<a href="/#builds" style="position:fixed;right:1rem;bottom:1rem;z-index:20;padding:.6rem 1rem;background:var(--gold);color:var(--ground-deep);text-decoration:none">Back to the companion</a>
<script>for (const a of document.querySelectorAll('a[href^="http"]')) { a.target = "_blank"; a.rel = "noopener"; }</script>"""
mimetypes.add_type("image/webp", ".webp")
mimetypes.add_type("font/woff2", ".woff2")
mimetypes.add_type("text/javascript", ".js")  # le registre de Windows peut dire autre chose

GET = {
    "overview": lambda app, id: app.overview(),
    "character": lambda app, id: app.character(id),
    "advice": lambda app, id: app.advice(id),
    "gear": lambda app, id: app.gear(id),
    "live": lambda app, id: app.live(id),
}
POST = {
    "create": lambda app, id, d: {"id": app.create(
        d.get("name"), d.get("class", ""), d.get("guide"), d.get("from"), d.get("stage"), d.get("copy"), bool(d.get("plan")))},
    "select": lambda app, id, d: app.select(id),
    "delete": lambda app, id, d: app.delete(id),
    "update": lambda app, id, d: app.update(id, d),
    "quest": lambda app, id, d: app.quest(id, d["reward"], d["value"]),
    "take": lambda app, id, d: app.take(id, d.get("nodes"), d.get("node")),
    "refund": lambda app, id, d: app.refund(id, d["node"]),
    "attribute": lambda app, id, d: app.attribute(id, d["node"], d["attribute"]),
    "compare": lambda app, id, d: app.compare(id, d["text"]),
    "equip": lambda app, id, d: app.equip(id, d["slot"], d.get("text")),
    "unique": lambda app, id, d: app.unique(d["name"]),
    "reroll": lambda app, id, d: app.reroll(id, d["slot"], d["values"]),
    "skills": lambda app, id, d: app.skills(id, d["skills"]),
    "import": lambda app, id, d: app.import_build(id, d["text"]),
    "restore": lambda app, id, d: app.restore(id, d["entry"]),
    "add-backup": lambda app, id, d: app.add_backup(d["text"]),
    "log": lambda app, id, d: app.set_log(d["on"], d.get("path")),
    "apply-log": lambda app, id, d: app.apply_log(id, d["end"], d["accept"], d.get("attributes", {}), d.get("rewards", [])),
}


def bundle() -> dict[str, str]:
    """Script et style du compagnon, assemblés comme ceux des pages de guide."""
    parts = [SHARED / f"{n}.js" for n in SHARED_SCRIPTS] + [WEB / "scripts" / f"{n}.js" for n in SCRIPTS]
    script = "\n".join(p.read_text(encoding="utf-8") for p in parts)
    return {"app.js": f"(() => {{\n{script}\n}})();\n",
            "app.css": "\n".join((WEB / "styles" / f"{n}.css").read_text(encoding="utf-8") for n in STYLES)}


class Handler(BaseHTTPRequestHandler):
    app: Companion
    guides: Path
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
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, status: int, data) -> None:
        self._send(status, json.dumps(data, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def _local(self) -> bool:
        """Refuse les autres sites ouverts dans le navigateur : nom de domaine détourné ou requête venue d'ailleurs."""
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
        except Exception:  # erreur imprévue de PoB : l'outil continue, le détail est dans le terminal
            traceback.print_exc()
            self._json(500, {"error": "Path of Building could not calculate this. Nothing was changed."})

    def do_GET(self) -> None:
        if not self._local():
            return self._json(403, {"error": "Local use only."})
        url = urlsplit(self.path)
        path, query = unquote(url.path), parse_qs(url.query)
        id = int(query["id"][0]) if re.fullmatch(r"\d+", query.get("id", [""])[0]) else 0
        if path.startswith("/api/"):
            action = GET.get(path[5:])
            return self._api(lambda: action(self.app, id)) if action else self._json(404, {"error": "Unknown request."})
        if path == "/":
            return self._file(WEB, "index.html")
        if path in ("/app.js", "/app.css"):
            return self._send(200, bundle()[path[1:]].encode(), f"{mimetypes.guess_type(path)[0]}; charset=utf-8")
        if path == "/app/files/character.build":
            return self._download(lambda: self.app.export(id))
        if path == "/app/files/builds.json":
            return self._download(lambda: ("poe2-companion-builds.json", self.app.backup()))
        if path == "/app/files/target.build":
            return self._download(lambda: self._target(query))
        for prefix, root in (("/assets/", self.app.assets), ("/guides/", self.guides)):
            if path.startswith(prefix):
                return self._file(root, path[len(prefix):])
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
        self._api(lambda: action(self.app, id, data)) if action else self._json(404, {"error": "Unknown request."})

    def _target(self, query: dict) -> tuple[str, str]:
        guide, stage = query.get("guide", [""])[0], query.get("stage", [""])[0]
        file = self.app.stage_file(guide, stage)
        return f"{guide}-{file.name}", file.read_text(encoding="utf-8")

    def _download(self, call) -> None:
        try:
            name, text = call()
        except (ValueError, LookupError) as e:
            return self._json(404, {"error": str(e)})
        self._send(200, text.encode(), "application/json; charset=utf-8",
                   Content_Disposition=f"attachment; filename*=UTF-8''{quote(name)}")

    def _file(self, root: Path, name: str) -> None:
        root = root.resolve()
        file = (root / name).resolve()
        if file.is_dir():
            file /= "index.html"
        if not file.is_file() and file.parent.name == "fonts":  # police du joueur, absente des guides installés
            root = self.app.assets.resolve()
            file = root / "fonts" / file.name
        if not file.is_relative_to(root) or not file.is_file():
            return self._json(404, {"error": "Unknown page."})
        kind = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
        extra = GUIDE_EXTRA if root == self.guides.resolve() and file.suffix == ".html" else b""
        self._send(200, file.read_bytes() + extra, kind + ("; charset=utf-8" if kind.startswith("text/") else ""))


def make_server(app: Companion, port: int, guides: Path = SITE) -> ThreadingHTTPServer:
    handler = type("CompanionHandler", (Handler,), {"app": app, "guides": guides})
    server = ThreadingHTTPServer(("127.0.0.1", port), handler)
    server.daemon_threads = True
    return server
