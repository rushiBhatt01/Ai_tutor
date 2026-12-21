import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from functions.pipeline import cache_utils
from functions.pipeline import checkpoint_manager


@pytest.mark.parametrize("topic", [
    "Normal Topic", "Power BI: Data Transformation", "a/b\\c:*?\"<>|",
    "CON", "PRN.txt", "AUX", "NUL", "COM1", "COM¹", "CONIN$", "LPT9",
    "Café — 数据转换", "topic. ", "../traversal",
    "x" * 400,
])
def test_topic_cache_filename_is_safe_and_bounded(topic):
    filename = cache_utils.topic_cache_filename(topic)
    assert "/" not in filename and "\\" not in filename
    assert not any(char in filename for char in '<>:"|?*')
    assert not filename.endswith((" ", "."))
    assert len(filename.encode("utf-16-le")) // 2 <= 105
    assert filename.lower().endswith(".mp4")


def test_distinct_topics_that_sanitize_to_same_slug_do_not_collide():
    left = cache_utils.topic_cache_filename("Power BI: Query")
    right = cache_utils.topic_cache_filename("Power BI? Query")
    assert left != right
    assert left == cache_utils.topic_cache_filename("Power BI: Query")
    assert cache_utils.topic_cache_filename("Normal Topic") == "Normal Topic.mp4"
    assert cache_utils.topic_cache_filename("Normal   Topic") == "Normal Topic.mp4"


def test_publication_lookup_and_legacy_cache_compatibility(tmp_path, monkeypatch):
    source = tmp_path / "complete.mp4"
    source.write_bytes(b"completed video")
    monkeypatch.setattr(cache_utils, "get_cache_dirs", lambda: [str(tmp_path)])

    published = cache_utils.publish_cached_video(str(source), "Power BI: Data Transformation", str(tmp_path))
    cached = cache_utils.find_cached_video("Power BI: Data Transformation")
    assert cached["exists"] and cached["path"] == published
    assert cached["filename"] == cache_utils.topic_cache_filename("Power BI: Data Transformation")
    assert Path(published).read_bytes() == source.read_bytes()
    traversal_result = cache_utils.publish_cached_video(str(source), "../outside", str(tmp_path))
    assert Path(traversal_result).parent == tmp_path.resolve()
    listed = cache_utils.list_all_cached_videos()
    assert any(item["filename"] == cached["filename"] and item["topic"] == "Power BI_ Data Transformation" for item in listed)

    legacy = tmp_path / "Old Valid Topic.mp4"
    legacy.write_bytes(b"legacy")
    assert cache_utils.find_cached_video("Old Valid Topic")["path"] == str(legacy)


def test_failed_atomic_publish_keeps_old_cache_and_cleans_temp(tmp_path, monkeypatch):
    source = tmp_path / "complete.mp4"
    source.write_bytes(b"new")
    final_path = tmp_path / cache_utils.topic_cache_filename("Power BI: Data Transformation")
    final_path.write_bytes(b"old")

    def fail_replace(_src, _dst):
        raise OSError("simulated publication failure")

    monkeypatch.setattr(cache_utils.os, "replace", fail_replace)
    with pytest.raises(OSError, match="simulated publication failure"):
        cache_utils.publish_cached_video(str(source), "Power BI: Data Transformation", str(tmp_path))
    assert final_path.read_bytes() == b"old"
    assert not list(tmp_path.glob(".video-*.tmp"))


def test_completed_validation_stage_marks_run_complete(tmp_path, monkeypatch):
    monkeypatch.setattr(checkpoint_manager, "RUNS_DIR", str(tmp_path))
    run_id = checkpoint_manager.init_run("Cache publication test")
    for stage in checkpoint_manager.PIPELINE_STAGES:
        checkpoint_manager.update_stage_status(run_id, stage, "COMPLETED")
    checkpoint = checkpoint_manager.load_checkpoint(run_id)
    assert checkpoint["overall_status"] == "COMPLETED"
    assert checkpoint["resumability_status"] == "COMPLETED"
    assert checkpoint["execution_lock"] is False


def test_database_cache_write_failures_propagate(monkeypatch):
    import asyncio
    from db import set_cached_video

    class BrokenCache:
        async def update_one(self, *_args, **_kwargs):
            raise OSError("cache index unavailable")

    class FakeDB:
        video_cache = BrokenCache()

    monkeypatch.setattr("db.get_db", lambda: FakeDB())
    with pytest.raises(OSError, match="cache index unavailable"):
        asyncio.run(set_cached_video("topic", "file-id"))


def test_cache_lookup_route_accepts_path_characters(monkeypatch):
    from fastapi.testclient import TestClient
    from main import app
    import main

    monkeypatch.setattr(main, "find_cached_video", lambda topic: {"exists": True, "topic": topic,
                                                                  "filename": cache_utils.topic_cache_filename(topic)})
    response = TestClient(app).get("/checkVideoCache/Power%20BI%3A%20folder%2Fquery")
    assert response.status_code == 200
    assert response.json()["topic"] == "Power BI: folder/query"


@pytest.mark.parametrize("topic", ["BFS", "Power BI: Query", "Café — 数据转换"])
def test_case_sensitive_cache_lookup_and_republication(topic, tmp_path, monkeypatch):
    directory = tmp_path / "cache"
    source = tmp_path / "source.mp4"
    source.write_bytes(b"video")
    monkeypatch.setattr(cache_utils, "get_cache_dirs", lambda: [str(directory)])
    original = Path(cache_utils.publish_cached_video(str(source), topic, str(directory)))
    # Require exact disk spelling even when the test runs on a Windows volume.
    original_isfile = os.path.isfile

    def case_sensitive_isfile(path):
        path = Path(path)
        if path.parent == directory:
            return path.name in os.listdir(directory) and original_isfile(path)
        return original_isfile(path)

    monkeypatch.setattr(cache_utils.os.path, "isfile", case_sensitive_isfile)
    result = cache_utils.find_cached_video(topic.lower())
    assert result["filename"] == original.name
    assert result["url"].endswith("/" + original.name)
    assert Path(result["path"]) == original
    assert cache_utils.publish_cached_video(str(source), topic.lower(), str(directory)) == str(original)
    assert list(directory.iterdir()) == [original]


def test_legacy_fuzzy_lookup_preserves_symbols_and_rejects_ambiguity(tmp_path, monkeypatch):
    monkeypatch.setattr(cache_utils, "get_cache_dirs", lambda: [str(tmp_path)])
    (tmp_path / "C++.mp4").touch()
    assert not cache_utils.find_cached_video("C#")["exists"]
    assert not cache_utils.find_cached_video("C")["exists"]
    for topic in ("C#", "C"):
        (tmp_path / f"{topic}.mp4").touch()
    for topic in ("C++", "C#", "C"):
        assert cache_utils.find_cached_video(f" {topic.lower()}. ")["filename"] == f"{topic}.mp4"

    (tmp_path / "Topic (Basics).mp4").touch()
    assert cache_utils.find_cached_video("Topic Basics")["filename"] == "Topic (Basics).mp4"
    (tmp_path / "Topic, Basics.mp4").touch()
    assert not cache_utils.find_cached_video("Topic Basics")["exists"]
    assert cache_utils.find_cached_video("Topic (Basics)")["filename"] == "Topic (Basics).mp4"


@pytest.mark.parametrize("topic", ["BFS", "Café — 数据转换", 'Title\r\nX-Test: injected/"'])
def test_video_create_streams_with_safe_unicode_filename(topic, tmp_path, monkeypatch):
    from urllib.parse import unquote
    from fastapi.testclient import TestClient
    import main

    source = tmp_path / "video.mp4"
    source.write_bytes(b"completed video")

    async def cached_video(*args, **kwargs):
        return f"local:{source}"

    monkeypatch.setattr(main, "video_main", cached_video)
    response = TestClient(main.app).post(
        "/videoCreate",
        json={"message": topic, "level": "beginner", "age": 18, "creative": 5,
              "humour": 3, "characterName": "Sophia"},
        auth=(main.settings.username, main.settings.password),
    )
    assert response.status_code == 200
    assert response.headers["Content-Type"] == "video/mp4"
    assert response.content == source.read_bytes()
    header = response.headers["Content-Disposition"]
    assert header.startswith('inline; filename="')
    fallback, encoded = header.split("; filename*=UTF-8''")
    assert fallback.endswith('"') and header.isascii()
    assert "\r" not in header and "\n" not in header
    assert unquote(encoded) == cache_utils.topic_cache_filename(topic)
    if topic == "Café — 数据转换":
        assert unquote(encoded) == "Café — 数据转换.mp4"


def test_completed_stage_clears_error_and_keeps_failure_event(tmp_path, monkeypatch):
    monkeypatch.setattr(checkpoint_manager, "RUNS_DIR", str(tmp_path))
    run_id = checkpoint_manager.init_run("Recovery")
    checkpoint_manager.update_stage_status(run_id, "stitching", "FAILED", error="rename failed")
    checkpoint_manager.append_event_log(run_id, "stitching", "ERROR", "rename failed")
    checkpoint_manager.update_stage_status(run_id, "stitching", "COMPLETED")
    current = checkpoint_manager.load_checkpoint(run_id)
    assert "error" not in current["stages"]["stitching"]
    assert current["error_summary"] is None
    log = tmp_path / run_id / "logs" / "events.jsonl"
    assert "rename failed" in log.read_text(encoding="utf-8")
