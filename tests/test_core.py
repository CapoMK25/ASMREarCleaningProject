import json
from pathlib import Path

from asmrlib.config import load_config
from asmrlib.index import rebuild, search
from asmrlib.library import MAX_TITLE, sanitize


def write_fixture_sidecar(library_dir: Path, name: str, metadata: dict) -> None:
    path = library_dir / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(metadata), encoding="utf-8")


def test_sanitize_removes_unsafe_characters_and_truncates() -> None:
    assert sanitize('  Soft <spoken>   "ear" cleaning / 2014: part?*1  ') == (
        "Soft spoken ear cleaning 2014 part1"
    )
    assert len(sanitize("a" * (MAX_TITLE + 20))) == MAX_TITLE


def test_load_config_reads_project_toml() -> None:
    config = load_config()

    assert config["library"]["audio_format"] in {"opus", "m4a", "mp3"}
    assert isinstance(config["library"]["max_duration"], int)
    assert len(config["keywords"]) > 0
    assert 2012 in config["eras"]["classics"]["years"]


def test_rebuild_and_search_sidecars(tmp_path: Path) -> None:
    write_fixture_sidecar(tmp_path, "2013/channel/a.json", {
        "id": "video1",
        "title": "Gentle Ear Cleaning",
        "channel": "Example Channel",
        "upload_date": "20130405",
        "duration": 1200,
    })
    write_fixture_sidecar(tmp_path, "2018/other/b.json", {
        "id": "video2",
        "title": "Hair Brushing",
        "channel": "Another Creator",
        "upload_date": "20180910",
        "duration": 900,
    })
    write_fixture_sidecar(tmp_path, "broken.json", {"title": "Missing id"})
    (tmp_path / "invalid.json").write_text("{not json", encoding="utf-8")

    assert rebuild(tmp_path) == 2
    results = search(tmp_path, "GENTLE example")
    assert [item["id"] for item in results] == ["video1"]
    assert results[0]["year"] == "2013"
    assert search(tmp_path, "missing words") == []
    assert search(tmp_path, "   ") == []
