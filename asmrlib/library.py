"""Local library layout + metadata sidecars.

Layout:
    library/<year>/<channel>/<title> [<video_id>].<ext>
    library/<year>/<channel>/<title> [<video_id>].json   (sidecar)

The sidecar is the unit of truth. The SQLite index and the future S3 sync
both read sidecars, never the media files themselves.
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

FILENAME_RE = re.compile(r"[^\w\s\-.\[\]()]")
MAX_TITLE = 120


@dataclass
class VideoMeta:
    id: str
    title: str
    channel: str
    upload_date: str          # YYYYMMDD as given by yt-dlp
    duration: int | None
    source_url: str
    media_path: str           # relative to library dir
    fetched_at: str           # ISO8601
    ext: str

    @property
    def year(self) -> str:
        return self.upload_date[:4] if self.upload_date else "unknown"


def sanitize(text: str) -> str:
    text = FILENAME_RE.sub("", text).strip()
    return re.sub(r"\s+", " ", text)[:MAX_TITLE]


def target_path(library_dir: Path, info: dict, ext: str) -> Path:
    channel = sanitize(info.get("channel") or info.get("uploader") or "unknown")
    year = (info.get("upload_date") or "unknown")[:4]
    title = sanitize(info.get("title", "untitled"))
    vid = info["id"]
    return library_dir / year / channel / f"{title} [{vid}].{ext}"


def sidecar_path(media_path: Path) -> Path:
    return media_path.with_suffix(".json")


def write_sidecar(media_path: Path, info: dict, library_dir: Path) -> Path:
    meta = VideoMeta(
        id=info["id"],
        title=info.get("title", ""),
        channel=info.get("channel") or info.get("uploader") or "",
        upload_date=info.get("upload_date", ""),
        duration=info.get("duration"),
        source_url=info.get("webpage_url", ""),
        media_path=str(media_path.relative_to(library_dir)),
        fetched_at=__import__("datetime").datetime.now().isoformat(timespec="seconds"),
        ext=media_path.suffix.lstrip("."),
    )
    sc = sidecar_path(media_path)
    sc.write_text(json.dumps(asdict(meta), indent=2), encoding="utf-8")
    return sc


def iter_sidecars(library_dir: Path):
    yield from library_dir.rglob("*.json")
