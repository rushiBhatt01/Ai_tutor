import os
import sys
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from functions.pipeline.cache_utils import find_cached_video, list_all_cached_videos, normalize_topic_name, alphanumeric_key
from fastapi.testclient import TestClient
from main import app

@pytest.fixture(autouse=True)
def local_cache(tmp_path, monkeypatch):
    from functions.pipeline import cache_utils

    for name in ("BFS", "linear regression", "binary search", "Explain OAuth 2.0",
                 "Retrieval Augmented Generation (RAG)"):
        (tmp_path / f"{name}.mp4").write_bytes(b"cache fixture" * 100)
    (tmp_path / ".hidden.tmp.mp4").touch()
    monkeypatch.setattr(cache_utils, "get_cache_dirs", lambda: [str(tmp_path)])


@pytest.fixture
def client():
    return TestClient(app)

def test_normalization():
    assert normalize_topic_name("  Linear Regression  ") == "linear regression"
    assert normalize_topic_name("binary search.mp4") == "binary search"
    assert normalize_topic_name("BFS") == "bfs"
    assert normalize_topic_name("") == ""

def test_alphanumeric_key():
    assert alphanumeric_key("Explain OAuth 2.0.") == "explainoauth20"
    assert alphanumeric_key("Retrieval Augmented Generation (RAG)") == "retrievalaugmentedgenerationrag"
    assert alphanumeric_key("") == ""

def test_find_cached_video_exact_and_case_insensitive():
    # Test BFS (actual filename BFS.mp4)
    res_upper = find_cached_video("BFS")
    assert res_upper["exists"] is True
    assert res_upper["filename"] == "BFS.mp4"
    assert os.path.exists(res_upper["path"])

    res_lower = find_cached_video("bfs")
    assert res_lower["exists"] is True
    assert res_lower["filename"] == "BFS.mp4"

    # Test linear regression (actual filename linear regression.mp4)
    res_lr = find_cached_video("Linear Regression")
    assert res_lr["exists"] is True
    assert res_lr["filename"] == "linear regression.mp4"

    # Test with .mp4 suffix
    res_suffix = find_cached_video("binary search.mp4")
    assert res_suffix["exists"] is True
    assert res_suffix["filename"] == "binary search.mp4"

def test_find_cached_video_fuzzy_punctuation():
    # Test OAuth with trailing punctuation
    res = find_cached_video("explain oauth 2.0.")
    assert res["exists"] is True
    assert res["filename"] == "Explain OAuth 2.0.mp4"

    # Test RAG
    res_rag = find_cached_video("retrieval augmented generation (rag)")
    assert res_rag["exists"] is True
    assert res_rag["filename"] == "Retrieval Augmented Generation (RAG).mp4"

def test_find_cached_video_non_existent():
    res = find_cached_video("Non Existent Topic 99999")
    assert res["exists"] is False
    assert res["filename"] is None
    assert res["path"] is None

    res_empty = find_cached_video("")
    assert res_empty["exists"] is False

def test_list_all_cached_videos():
    videos = list_all_cached_videos()
    assert len(videos) > 0
    # Ensure temporary and hidden files (.monolithic architecture.tmp.mp4) are excluded
    for v in videos:
        assert not v["filename"].startswith(".")
        assert not v["filename"].endswith(".tmp.mp4")
        assert v["filename"].endswith(".mp4")
        assert os.path.exists(v["path"])
        assert v["url"].startswith("/prev_videos/")

def test_api_check_video_cache_endpoint(client):
    # Test existing topic
    resp = client.get("/checkVideoCache/BFS")
    assert resp.status_code == 200
    data = resp.json()
    assert data["exists"] is True
    assert data["filename"] == "BFS.mp4"
    assert data["url"] == "/prev_videos/BFS.mp4"

    # Test case variation
    resp2 = client.get("/checkVideoCache/linear%20regression")
    assert resp2.status_code == 200
    data2 = resp2.json()
    assert data2["exists"] is True
    assert data2["filename"] == "linear regression.mp4"

    # Test non-existing topic
    resp3 = client.get("/checkVideoCache/unknown_topic_xyz")
    assert resp3.status_code == 200
    data3 = resp3.json()
    assert data3["exists"] is False

def test_api_list_prev_videos(client):
    resp = client.get("/prevVideos")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "SUCCESS"
    assert data["count"] > 0
    assert len(data["videos"]) == data["count"]

def test_api_video_create_cached_topic_fast_path(client):
    """Ensure that calling /videoCreate for an existing cached topic returns video stream directly."""
    payload = {
        "message": "BFS",
        "level": "beginner",
        "age": 18,
        "creative": 8,
        "humour": 6,
        "characterName": "Benjamin",
        "pipelineDelayMs": 0  # no artificial delay for unit test
    }
    resp = client.post(
        "/videoCreate",
        json=payload,
        auth=("myusername", "mypassword")
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "video/mp4"
    assert len(resp.content) > 1000  # returns actual video bytes
