"""Results of PoB kept on disk, so that opening Exulux again does not compute them again.

A result only depends on the character's state, its target build, this version of Exulux and of PoB: these make the
key. The file can be deleted at any time; Exulux then computes again."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import time
import zlib
from pathlib import Path
from typing import Any

LIMIT = 400  # results kept; the oldest used go first


class DiskCache:
    def __init__(self, file: Path, salt: str):
        file.parent.mkdir(parents=True, exist_ok=True)
        self.salt, self._lock = salt, threading.Lock()
        self._db = sqlite3.connect(file.resolve(), check_same_thread=False)  # PoB changes the current folder
        self._db.execute("CREATE TABLE IF NOT EXISTS result (key TEXT PRIMARY KEY, value BLOB NOT NULL, used REAL NOT NULL)")
        self._db.commit()

    def _key(self, key) -> str:
        return hashlib.md5(json.dumps([self.salt, *key], sort_keys=True).encode()).hexdigest()

    def get(self, key) -> Any:
        k = self._key(key)
        with self._lock:
            row = self._db.execute("SELECT value FROM result WHERE key = ?", (k,)).fetchone()
            if row is None:
                return None
            self._db.execute("UPDATE result SET used = ? WHERE key = ?", (time.time(), k))
            self._db.commit()
        return json.loads(zlib.decompress(row[0]))

    def put(self, key, value: Any) -> None:
        text = json.dumps(value)
        if json.loads(text) != value:  # tuples, numbers as keys...: kept in memory only
            return
        with self._lock:
            self._db.execute("INSERT OR REPLACE INTO result VALUES (?, ?, ?)", (self._key(key), zlib.compress(text.encode()), time.time()))
            self._db.execute("DELETE FROM result WHERE key NOT IN (SELECT key FROM result ORDER BY used DESC LIMIT ?)", (LIMIT,))
            self._db.commit()

    def close(self) -> None:
        with self._lock:
            self._db.close()
