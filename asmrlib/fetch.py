"""yt_dlp wrapper: search, era windows, channel and seed ingestion.

Design notes:
- Every entry point funnels into ingest_url(). No other function touches yt-dlp.
- Audio-only by default; ffmpeg must be installed (postprocessor converts to opus).
- Idempotent: if the sidecar exists for a video id, the download is skipped.
"""
from __future__ import annotations

import datetime as _dt
from pathlib import Path

import yt_dlp

from .config import load_config
from .library import write_sidecar

BASE_OPTS = {
    "quiet": True,
    "no_warnings": True,
    "ignoreerrors": True,           # one dead video never kills the batch
    "noplaylist": False,
}


def _ydl_opts(library_dir: Path, ext: str) -> dict:
    return {
        **BASE_OPTS,
        "format": "bestaudio/best",
        "outtmpl": str(library_dir / "%(upload_date>%Y|unknown)s"
                       "/%(channel,uploader|unknown)s"
                       "/%(title).120s [%(id)s].%(ext)s"),
        "postprocessors": [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": ext,
            "preferredquality": load_config()["library"].get("audio_quality", "0"),
        }],
        "writethumbnail": False,
        "writesubtitles": False,
        # yt-dlp's own archive file gives idempotent downloads for free
        "download_archive": str(library_dir / ".archive"),
    }


def ingest_url(url: str, library_dir: Path, date_after: int | None = None,
               date_before: int | None = None, max_duration: int | None = None) -> list[dict]:
    """Download one URL (video, channel, playlist, or ytsearch: expression).
    Returns the list of newly ingested info dicts."""
    cfg = load_config()
    max_duration = max_duration or cfg["library"].get("max_duration", 5400)

    def duration_filter(info, *, incomplete):
        if info.get("duration") and info["duration"] > max_duration:
            return "Skipped: exceeds max_duration"
        return None

    opts = _ydl_opts(library_dir, cfg["library"]["audio_format"])
    if date_after:
        opts["dateafter"] = f"{date_after}0101"
    if date_before:
        opts["datebefore"] = f"{date_before}1231"

    def era_filter(info, *, incomplete):
        ud = info.get("upload_date") or ""
        if len(ud) == 8:
            if date_after and ud < f"{date_after}0101":
                return "skipped: before era"
            if date_before and ud > f"{date_before}1231":
                return "skipped: after era"
        return duration_filter(info, incomplete)

    opts["match_filter"] = era_filter

    new_items = []

    def post_hook(d):
        if d["status"] == "finished":
            info = d.get("info_dict", {})
            fp = info.get("filepath")
            if fp and Path(fp).exists():
                write_sidecar(Path(fp).resolve(), info, library_dir.resolve())
                new_items.append(info)

    opts["postprocessor_hooks"] = [post_hook]
    with yt_dlp.YoutubeDL(opts) as ydl:
        ydl.download([url])
    seen, unique = set(), []
    for it in new_items:
        if it["id"] not in seen:
            seen.add(it["id"])
            unique.append(it)
    return unique


def datetime_from(n: int) -> _dt.datetime:
    s = str(n)
    if len(s) == 4:  # bare year
        s = f"{s}0101"
    return _dt.datetime.strptime(s, "%Y%m%d")


def ingest_era(year: int, keywords: list[str], per_year: int,
               library_dir: Path) -> int:
    """One era ingestion pass: per-keyword, date-windowed searches.
    Date windows kill the recency bias that buries classics in YouTube search."""
    total = 0
    for kw in keywords:
        query = f"ytsearch{per_year}:{kw}"
        print(f"[{year}] searching: {kw}")
        items = ingest_url(query, library_dir,
                           date_after=year, date_before=year)
        total += len(items)
        print(f"[{year}]   -> {len(items)} new")
    return total


def ingest_channels(library_dir: Path, urls: list[str], date_before: int | None = None) -> int:
    total = 0
    for url in urls:
        print(f"channel: {url}")
        items = ingest_url(url, library_dir, date_before=date_before)
        total += len(items)
        print(f"  -> {len(items)} new")
    return total


def ingest_seeds(library_dir: Path, urls: list[str]) -> int:
    """Direct URLs (from Google site:youtube.com searches, Reddit threads).
    Bypasses search entirely — exactly how buried videos are recovered."""
    total = 0
    for url in urls:
        print(f"seed: {url}")
        items = ingest_url(url, library_dir)
        total += len(items)
        print(f"  -> {len(items)} new")
    return total
