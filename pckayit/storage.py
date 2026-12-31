"""SQLite tabanlı yerel olay deposu.

Tüm veriler %LOCALAPPDATA%\\PCAktiviteKaydi\\aktivite.db içinde tutulur.
Hiçbir ağ bağlantısı kurulmaz.
"""

from __future__ import annotations

import sqlite3
import threading
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Iterable

from .paths import db_path

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    ts_epoch REAL NOT NULL,
    category TEXT NOT NULL,
    type TEXT NOT NULL,
    title TEXT NOT NULL,
    detail TEXT,
    app_name TEXT,
    pid INTEGER,
    duration_sec REAL
);
CREATE INDEX IF NOT EXISTS idx_events_epoch ON events(ts_epoch);
CREATE INDEX IF NOT EXISTS idx_events_category ON events(category);
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT
);
"""


def iso(ts: datetime) -> str:
    return ts.strftime("%Y-%m-%dT%H:%M:%S")


class EventStore:
    def __init__(self, path: Path | str | None = None):
        self.path = Path(path) if path else db_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self.path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.execute("PRAGMA synchronous=NORMAL")
            self._conn.executescript(SCHEMA)
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            try:
                self._conn.commit()
                self._conn.close()
            except sqlite3.Error:
                pass

    # ------------------------------------------------------------------ yazma
    def add_event(
        self,
        category: str,
        type_: str,
        title: str,
        detail: str = "",
        app_name: str | None = None,
        pid: int | None = None,
        duration_sec: float | None = None,
        ts: datetime | None = None,
    ) -> dict:
        ts = ts or datetime.now()
        row = {
            "ts": iso(ts),
            "ts_epoch": ts.timestamp(),
            "category": category,
            "type": type_,
            "title": title,
            "detail": detail or "",
            "app_name": app_name,
            "pid": pid,
            "duration_sec": duration_sec,
        }
        with self._lock:
            cur = self._conn.execute(
                """INSERT INTO events (ts, ts_epoch, category, type, title, detail, app_name, pid, duration_sec)
                   VALUES (:ts, :ts_epoch, :category, :type, :title, :detail, :app_name, :pid, :duration_sec)""",
                row,
            )
            self._conn.commit()
            row["id"] = cur.lastrowid
        return row

    # ------------------------------------------------------------------ okuma
    def _where(
        self,
        categories: Iterable[str] | None = None,
        start: date | None = None,
        end: date | None = None,
        hide_apps: Iterable[str] | None = None,
    ) -> tuple[str, list]:
        clauses: list[str] = []
        params: list = []
        if categories:
            cats = list(categories)
            clauses.append("category IN (%s)" % ",".join("?" for _ in cats))
            params.extend(cats)
        if start:
            clauses.append("ts >= ?")
            params.append(f"{start.isoformat()}T00:00:00")
        if end:
            clauses.append("ts <= ?")
            params.append(f"{end.isoformat()}T23:59:59")
        hidden = [a.lower() for a in (hide_apps or []) if a]
        if hidden:
            clauses.append(
                "(app_name IS NULL OR lower(app_name) NOT IN (%s))"
                % ",".join("?" for _ in hidden)
            )
            params.extend(hidden)
        return (" WHERE " + " AND ".join(clauses)) if clauses else "", params

    def query(
        self,
        categories: Iterable[str] | None = None,
        start: date | None = None,
        end: date | None = None,
        hide_apps: Iterable[str] | None = None,
        limit: int = 300,
        offset: int = 0,
        newest_first: bool = True,
    ) -> list[dict]:
        where, params = self._where(categories, start, end, hide_apps)
        order = "DESC" if newest_first else "ASC"
        sql = f"SELECT * FROM events{where} ORDER BY ts_epoch {order}, id {order} LIMIT ? OFFSET ?"
        with self._lock:
            rows = self._conn.execute(sql, [*params, limit, offset]).fetchall()
        return [dict(r) for r in rows]

    def count(
        self,
        categories: Iterable[str] | None = None,
        start: date | None = None,
        end: date | None = None,
        hide_apps: Iterable[str] | None = None,
    ) -> int:
        where, params = self._where(categories, start, end, hide_apps)
        with self._lock:
            row = self._conn.execute(f"SELECT COUNT(*) AS c FROM events{where}", params).fetchone()
        return int(row["c"]) if row else 0

    def count_by_category(
        self,
        start: date | None = None,
        end: date | None = None,
        hide_apps: Iterable[str] | None = None,
    ) -> dict[str, int]:
        where, params = self._where(None, start, end, hide_apps)
        with self._lock:
            rows = self._conn.execute(
                f"SELECT category, COUNT(*) AS c FROM events{where} GROUP BY category", params
            ).fetchall()
        return {r["category"]: int(r["c"]) for r in rows}

    def count_by_type(
        self,
        start: date | None = None,
        end: date | None = None,
        hide_apps: Iterable[str] | None = None,
    ) -> dict[str, int]:
        where, params = self._where(None, start, end, hide_apps)
        with self._lock:
            rows = self._conn.execute(
                f"SELECT type, COUNT(*) AS c FROM events{where} GROUP BY type", params
            ).fetchall()
        return {r["type"]: int(r["c"]) for r in rows}

    def earliest_date(self) -> date | None:
        with self._lock:
            row = self._conn.execute("SELECT MIN(ts) AS m FROM events").fetchone()
        if row and row["m"]:
            try:
                return datetime.strptime(row["m"][:10], "%Y-%m-%d").date()
            except ValueError:
                return None
        return None

    def default_report_range(self) -> tuple[date, date]:
        """Rapor için varsayılan aralık: en eski kayıt (en fazla 30 gün önce) – bugün."""
        today = date.today()
        earliest = self.earliest_date()
        start = max(earliest, today - timedelta(days=30)) if earliest else today
        return start, today

    # ------------------------------------------------------------------ meta
    def get_meta(self, key: str) -> str | None:
        with self._lock:
            row = self._conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else None

    def set_meta(self, key: str, value: str) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO meta(key, value) VALUES(?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, value),
            )
            self._conn.commit()
