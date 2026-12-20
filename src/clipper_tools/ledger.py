from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS campaigns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    platform TEXT NOT NULL,
    rate_per_1k REAL NOT NULL,
    budget_remaining REAL,
    min_payout REAL,
    max_per_clip REAL,
    paid_countries TEXT,
    deadline TEXT,
    brief_url TEXT,
    status TEXT NOT NULL DEFAULT 'watching',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS clips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER REFERENCES campaigns(id),
    title TEXT NOT NULL,
    source TEXT,
    permission_basis TEXT,
    platform TEXT NOT NULL,
    post_url TEXT,
    posted_at TEXT,
    views INTEGER NOT NULL DEFAULT 0,
    verified_views INTEGER NOT NULL DEFAULT 0,
    rate_per_1k REAL,
    status TEXT NOT NULL DEFAULT 'draft',
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS warmup (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account TEXT NOT NULL,
    platform TEXT NOT NULL,
    session_date TEXT NOT NULL,
    minutes INTEGER NOT NULL DEFAULT 0,
    feed_in_niche INTEGER,
    feed_total INTEGER,
    actions TEXT,
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


def connect(path: str | Path = "clipper.db") -> sqlite3.Connection:
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.executescript(SCHEMA)
    return connection


def _insert(connection: sqlite3.Connection, table: str, values: dict[str, Any]) -> int:
    columns = ", ".join(values)
    placeholders = ", ".join("?" for _ in values)
    cursor = connection.execute(
        f"INSERT INTO {table} ({columns}) VALUES ({placeholders})",
        list(values.values()),
    )
    connection.commit()
    return int(cursor.lastrowid)


def add_campaign(connection: sqlite3.Connection, **values: Any) -> int:
    return _insert(connection, "campaigns", values)


def add_clip(connection: sqlite3.Connection, **values: Any) -> int:
    return _insert(connection, "clips", values)


def log_warmup(connection: sqlite3.Connection, **values: Any) -> int:
    return _insert(connection, "warmup", values)


def estimated_earnings(verified_views: int, rate_per_1k: float, max_per_clip: float | None = None) -> float:
    amount = verified_views / 1000 * rate_per_1k
    if max_per_clip is not None:
        amount = min(amount, max_per_clip)
    return round(amount, 2)


def report(connection: sqlite3.Connection) -> dict[str, Any]:
    clips = [dict(row) for row in connection.execute("SELECT * FROM clips ORDER BY id DESC")]
    for clip in clips:
        rate = clip.get("rate_per_1k") or 0
        clip["estimated_earnings"] = estimated_earnings(clip["verified_views"], rate)
    warmup = [
        dict(row)
        for row in connection.execute(
            "SELECT account, platform, COUNT(*) AS sessions, SUM(minutes) AS minutes, "
            "MAX(feed_in_niche) AS best_feed_in_niche, MAX(feed_total) AS feed_total "
            "FROM warmup GROUP BY account, platform"
        )
    ]
    return {
        "clips": clips,
        "total_estimated_earnings": round(sum(c["estimated_earnings"] for c in clips), 2),
        "warmup": warmup,
    }
