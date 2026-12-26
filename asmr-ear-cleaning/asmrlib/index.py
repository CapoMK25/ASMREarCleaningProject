"""SQLite metadata index + fuzzy search over sidecars.

The sidecar JSON files are the source of truth; this table is a disposable
cache. Rebuilding it is always safe: `asmr index` is idempotent.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from .library import iter_sidecars

SCHEMA = """
CREATE TABLE IF NOT EXISTS videos (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    channel TEXT NOT NULL,
    upload_date TEXT,
    year TEXT,
    duration INTEGER,
    source_url TEXT,
    media_path TEXT,
    ext TEXT,
    fetched_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_videos_year ON videos(year);
CREATE INDEX IF NOT EXISTS idx_videos_channel ON videos(channel);
"""


def db_path(library_dir: Path) -> Path:
    return library_dir / ".index.db"


def connect(library_dir: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path(library_dir))
    conn.executescript(SCHEMA)
    return conn


def rebuild(library_dir: Path) -> int:
    conn = connect(library_dir)
    n = 0
    for sc in iter_sidecars(library_dir):
        try:
            meta = json.loads(sc.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            continue
        if "id" not in meta:
            continue
        conn.execute(
            """INSERT OR REPLACE INTO videos
               (id, title, channel, upload_date, year, duration,
                source_url, media_path, ext, fetched_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                meta["id"], meta.get("title", ""), meta.get("channel", ""),
                meta.get("upload_date", ""), meta.get("upload_date", "")[:4],
                meta.get("duration"), meta.get("source_url", ""),
                meta.get("media_path", ""), meta.get("ext", ""),
                meta.get("fetched_at", ""),
            ),
        )
        n += 1
    conn.commit()
    return n


def search(library_dir: Path, query: str, limit: int = 25) -> list[dict]:
    """Simple token AND search. Fuzzy enough for titles + channels."""
    conn = connect(library_dir)
    tokens = [t for t in query.lower().split() if t]
    if not tokens:
        return []
    where = " AND ".join("(lower(title) LIKE ? OR lower(channel) LIKE ?)" for _ in tokens)
    params = []
    for t in tokens:
        params.extend([f"%{t}%", f"%{t}%"])
    rows = conn.execute(
        f"SELECT * FROM videos WHERE {where} ORDER BY year, title LIMIT ?",
        params + [limit],
    ).fetchall()
    cols = [c[0] for c in conn.execute("SELECT * FROM videos LIMIT 0").description]
    return [dict(zip(cols, row)) for row in rows]


def stats(library_dir: Path) -> dict:
    conn = connect(library_dir)
    total = conn.execute("SELECT COUNT(*) FROM videos").fetchone()[0]
    by_year = dict(conn.execute(
        "SELECT year, COUNT(*) FROM videos GROUP BY year ORDER BY year").fetchall())
    return {"total": total, "by_year": by_year}
