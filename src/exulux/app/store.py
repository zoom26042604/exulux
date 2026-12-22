"""Characters, history and settings, in exulux.db (SQLite)."""
from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

from ..paths import DATA

VERSION = 1  # format of the file, kept in its user_version. Files up to Exulux 1.7.1 say 0, and are the same as 1
_SCHEMA = """
CREATE TABLE IF NOT EXISTS character (
  id INTEGER PRIMARY KEY, league TEXT NOT NULL, name TEXT NOT NULL, state TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS history (
  id INTEGER PRIMARY KEY, character INTEGER NOT NULL REFERENCES character(id) ON DELETE CASCADE,
  at TEXT NOT NULL, what TEXT NOT NULL, state TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS setting (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


class Store:
    def __init__(self, file: Path = DATA / "exulux.db"):
        file = file.resolve()  # PoB changes the current folder while it calculates
        file.parent.mkdir(parents=True, exist_ok=True)
        self.file = file
        with closing(self._open()) as db, db:
            saved = db.execute("PRAGMA user_version").fetchone()[0]
            if saved > VERSION:
                raise RuntimeError("Your characters were saved by a newer version of Exulux. Install the latest version to open them. Nothing was changed.")
            db.executescript(_SCHEMA)
            if saved < VERSION:
                db.execute(f"PRAGMA user_version = {VERSION}")

    def _open(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.file)
        db.execute("PRAGMA foreign_keys = ON")
        return db

    def _all(self, sql: str, *args) -> list[tuple]:
        with closing(self._open()) as db, db:
            return db.execute(sql, args).fetchall()

    # --- characters -------------------------------------------------------
    def characters(self, league: str) -> list[dict]:
        return [{"id": i, "name": n} for i, n in self._all("SELECT id, name FROM character WHERE league = ? ORDER BY id", league)]

    def state(self, character: int) -> dict:
        rows = self._all("SELECT state FROM character WHERE id = ?", character)
        if not rows:
            raise LookupError("This character does not exist.")
        return json.loads(rows[0][0])

    def create(self, league: str, state: dict, what: str) -> int:
        with closing(self._open()) as db, db:
            # A number is never used twice: a deleted build may still be the target of another one
            last = db.execute("SELECT max(coalesce((SELECT max(id) FROM character), 0), "
                              "coalesce((SELECT CAST(value AS INTEGER) FROM setting WHERE key = 'last-id'), 0))").fetchone()[0]
            id = last + 1
            db.execute("INSERT OR REPLACE INTO setting VALUES ('last-id', ?)", (str(id),))
            db.execute("INSERT INTO character (id, league, name, state) VALUES (?, ?, ?, ?)",
                       (id, league, state["name"], json.dumps(state, ensure_ascii=False)))
            self._note(db, id, what, state)
        return id

    def save(self, character: int, state: dict, what: str) -> None:
        with closing(self._open()) as db, db:
            db.execute("UPDATE character SET name = ?, state = ? WHERE id = ?",
                       (state["name"], json.dumps(state, ensure_ascii=False), character))
            self._note(db, character, what, state)

    def delete(self, character: int) -> None:
        self._all("DELETE FROM character WHERE id = ?", character)

    @staticmethod
    def _note(db: sqlite3.Connection, character: int, what: str, state: dict) -> None:
        db.execute("INSERT INTO history (character, at, what, state) VALUES (?, ?, ?, ?)",
                   (character, datetime.now().isoformat(" ", "minutes"), what, json.dumps(state, ensure_ascii=False)))

    def history(self, character: int, limit: int = 60) -> list[dict]:
        rows = self._all("SELECT id, at, what, json_extract(state, '$.level') FROM history WHERE character = ? "
                         "ORDER BY id DESC LIMIT ?", character, limit)
        return [dict(zip(("id", "at", "what", "level"), r)) for r in rows]

    def past_state(self, character: int, entry: int) -> tuple[dict, str]:
        rows = self._all("SELECT state, at FROM history WHERE id = ? AND character = ?", entry, character)
        if not rows:
            raise LookupError("This point in the history does not exist.")
        return json.loads(rows[0][0]), rows[0][1]

    # --- settings ---------------------------------------------------------
    def get(self, key: str, default=None):
        rows = self._all("SELECT value FROM setting WHERE key = ?", key)
        return json.loads(rows[0][0]) if rows else default

    def set(self, key: str, value) -> None:
        self._all("INSERT INTO setting VALUES (?, ?) ON CONFLICT (key) DO UPDATE SET value = excluded.value", key, json.dumps(value))
