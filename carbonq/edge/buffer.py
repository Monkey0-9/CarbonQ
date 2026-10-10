"""Offline SQLite buffer: zero-loss store-and-forward for trip vectors."""

from __future__ import annotations

import json
import sqlite3
import time
from typing import Any, Callable, Dict, List


class OfflineBuffer:
    """Durable FIFO queue. flush() replays in insertion order via sender."""

    def __init__(self, db_path: str = ":memory:") -> None:
        self.db_path = db_path
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS outbox ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "created_at REAL NOT NULL, "
            "payload TEXT NOT NULL)"
        )
        self._conn.commit()

    def enqueue(self, payload: Dict[str, Any]) -> int:
        cur = self._conn.execute(
            "INSERT INTO outbox (created_at, payload) VALUES (?, ?)",
            (time.time(), json.dumps(payload, sort_keys=True)),
        )
        self._conn.commit()
        assert cur.lastrowid is not None
        return int(cur.lastrowid)

    def pending(self) -> List[Dict[str, Any]]:
        rows = self._conn.execute("SELECT id, payload FROM outbox ORDER BY id").fetchall()
        return [{"id": r[0], **json.loads(r[1])} for r in rows]

    def pending_count(self) -> int:
        return int(self._conn.execute("SELECT COUNT(*) FROM outbox").fetchone()[0])

    def flush(self, sender: Callable[[Dict[str, Any]], None]) -> int:
        """Send each pending payload in order; only acknowledged rows are deleted."""
        sent = 0
        for row in self.pending():
            row_id = row.pop("id")
            sender(row)
            self._conn.execute("DELETE FROM outbox WHERE id = ?", (row_id,))
            sent += 1
        self._conn.commit()
        return sent

    def close(self) -> None:
        self._conn.close()
