"""Regression coverage for the existing retrieval adapters and slide fallback."""

import io
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, replace
from threading import Event
from unittest.mock import Mock

import pytest
from PIL import Image

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from functions.image import image_providers as providers
from functions.image.get_image_function import get_image
from functions.visual.visual_routing import route_scene


@pytest.fixture(autouse=True)
def quota_state(monkeypatch):
    monkeypatch.setattr(providers, "_RATE_LIMIT_STATE", {})


def test_independent_buckets_while_one_request_is_blocked():
    blocking = Mock(headers={})
    ready, release = Event(), Event()

    def get(*args, **kwargs):
        ready.set()
        assert release.wait(3)
        return Mock(status_code=200)

    blocking.get.side_effect = get
    first = providers.PixabayProvider({}, session=blocking)
    second = providers.WikimediaCommonsProvider({}, session=Mock(headers={}))
    second.session.get.return_value.status_code = 200

    with ThreadPoolExecutor(max_workers=2) as pool:
        pending = pool.submit(first.get, first.endpoint)
        try:
            assert ready.wait(2)
            assert pool.submit(second.get, second.endpoint).result(timeout=2).status_code == 200
        finally:
            release.set()
        assert pending.result().status_code == 200


def test_shared_bucket_spacing_and_cooldown():
    starts = []
    session = Mock(headers={})
    response = Mock(status_code=200)

    def get(*args, **kwargs):
        starts.append(time.monotonic())
        return response

    session.get.side_effect = get
    adapters = [providers.PixabayProvider({"min_request_interval_seconds": 0.05}, session=session)
                for _ in range(3)]
    with ThreadPoolExecutor(max_workers=3) as pool:
        assert all(item.status_code == 200 for item in pool.map(lambda p: p.get(p.endpoint), adapters))
    assert all(b - a >= 0.049 for a, b in zip(starts, starts[1:]))

    response.status_code = 429
    response.headers = {"Retry-After": "2"}
    with pytest.raises(providers.RetryableProviderError):
        adapters[0].get(adapters[0].endpoint)
    response.close.assert_called_once()
    with pytest.raises(providers.RetryableProviderError):
        adapters[1].get(adapters[1].endpoint)
    assert len(starts) == 4


def candidate(index, provider="pixabay"):
    host = "pixabay.com" if provider == "pixabay" else "commons.wikimedia.org"
    asset_host = "cdn.pixabay.com" if provider == "pixabay" else "upload.wikimedia.org"
    license_id = "Pixabay License" if provider == "pixabay" else "CC BY 4.0"
    license_url = "https://pixabay.com/service/license-summary/" if provider == "pixabay" else "https://creativecommons.org/licenses/by/4.0/"
    return providers.Candidate(provider, f"https://{asset_host}/{index}.jpg",
                               f"https://{host}/{index}", "Equipment photo", "Creator",
                               license_id, license_url, "Credit", 640, 360)


@pytest.fixture
def jpeg():
    image = Image.linear_gradient("L").resize((640, 360))
    out = io.BytesIO()
    image.save(out, format="JPEG")
    return out.getvalue()


@pytest.mark.parametrize("mode", ["mime", "length", "body_limit", "exception", "success", "redirect"])
def test_download_closes_every_response(tmp_path, jpeg, mode):
    service = providers.ImageSearchService(providers.ImageProviderConfig(cache_dir=str(tmp_path), max_download_bytes=len(jpeg)))
    response = Mock(is_redirect=False, headers={"Content-Type": "image/jpeg"})
    response.iter_content.return_value = iter([jpeg])
    provider = Mock(name="provider")
    provider.name = "pixabay"
    provider.get.return_value = response
    redirect = Mock(is_redirect=True, headers={"Location": "https://cdn.pixabay.com/new.jpg"})
    if mode == "mime":
        response.headers["Content-Type"] = "text/plain"
    elif mode == "length":
        response.headers["Content-Length"] = str(len(jpeg) + 1)
    elif mode == "body_limit":
        response.iter_content.return_value = iter([jpeg, b"x"])
    elif mode == "exception":
        response.iter_content.side_effect = OSError("body broken")
    elif mode == "redirect":
        provider.get.side_effect = [redirect, response]
    if mode == "exception":
        with pytest.raises(OSError):
            service._download(provider, candidate(0), "scope")
    else:
        assert bool(service._download(provider, candidate(0), "scope")) == (mode in {"success", "redirect"})
    response.close.assert_called_once()
    if mode == "redirect":
        redirect.close.assert_called_once()


@pytest.mark.parametrize(("goal", "topic", "expected"), [
    ("data center server rack", "Cloud Computing Architecture", "data center server rack"),
    ("chloroplast structure labeled diagram", "Photosynthesis fundamentals", "chloroplast structure labeled diagram"),
    ("four-stroke engine cutaway cross-section", "Thermodynamics", "four-stroke engine cutaway cross-section"),
    ("pipeline", "Water purification", "pipeline Water purification"),
])
def test_query_focus(goal, topic, expected):
    build = providers.ImageSearchService.build_query
    assert build("", goal, topic) == expected
    refined = providers.ImageSearchService.refine_query("", goal, ["cutaway schematic"], topic)
    assert len(refined.split()) <= 5
    assert refined.casefold().startswith(expected.split()[0].casefold())


@pytest.mark.parametrize("winning_index", [0, 7, None])
def test_batch_expansion_dedup_and_fallback_use_existing_cache(tmp_path, monkeypatch, jpeg, winning_index):
    rows = [candidate(i) for i in range(9)]
    rows.insert(1, rows[0])
    rows.insert(2, replace(candidate(88), width=40))
    first = Mock()
    first.search.return_value = rows
    fallback = Mock()
    fallback.search.return_value = [candidate(10, "wikimedia_commons")]
    config = providers.ImageProviderConfig(providers=("pixabay", "wikimedia_commons"), cache_dir=str(tmp_path))
    ranks = []
    downloads = []

    def rank(query, paths):
        ranks.append((query, paths[:]))
        intended = 10 if winning_index is None else winning_index
        return [(path, 0.4 if int(os.path.basename(path).split(".")[0]) == intended else 0.1) for path in paths]

    service = providers.ImageSearchService(config, {"pixabay": first, "wikimedia_commons": fallback}, ranker=rank,
                                           feature_evaluator=lambda paths, features: {p: {f: 0.7 for f in features} for p in paths})

    def download(provider, asset, query):
        downloads.append(asset.image_url)
        path = tmp_path / asset.image_url.rsplit("/", 1)[1]
        path.write_bytes(jpeg)
        return path, {**asdict(asset), "quality_score": 0.3, "query": query}

    monkeypatch.setattr(service, "_download", download)
    start_args = ("A microscope is focused", "microscope optics image", ["objective lens"], [], "Microscopy")
    path, record, _, attempts, _ = service.find(*start_args)
    assert path is not None
    assert len(downloads) == len(set(downloads))
    assert len(downloads) == (6 if winning_index == 0 else 9 if winning_index == 7 else 10)
    assert (fallback.search.call_count, attempts) == ((1, 3) if winning_index is None else (0, 1))
    assert len(ranks[0][1]) == 6
    assert not any(url.endswith("/88.jpg") for url in downloads)
    assert record["visual_constraints"]["must_show"] == ["objective lens"]
    warm = providers.ImageSearchService(config, {"pixabay": first, "wikimedia_commons": fallback})
    assert warm.find(*start_args)[:4] == (path, record, service.build_query(*start_args[:2], "Microscopy"), 0)


def test_commons_diagram_query_uses_raster_thumbnail():
    session = Mock(headers={})
    session.get.return_value.status_code = 200
    session.get.return_value.json.return_value = {"query": {"pages": {"1": {
        "title": "File:Diagram.svg",
        "imageinfo": [{"thumburl": "https://upload.wikimedia.org/diagram.svg.png",
                       "descriptionurl": "https://commons.wikimedia.org/wiki/File:Diagram.svg",
                       "width": 1024, "height": 768, "extmetadata": {
                           "Artist": {"value": "Illustrator"},
                           "LicenseShortName": {"value": "CC BY 4.0"},
                           "LicenseUrl": {"value": "https://creativecommons.org/licenses/by/4.0/"},
                       }}],
    }}}}
    client = providers.WikimediaCommonsProvider({}, session=session)
    items = client.search("engine cylinder cutaway diagram", 12)
    assert items[0].image_url.endswith(".png")
    assert session.get.call_args.kwargs["params"]["gsrsearch"] == "filetype:bitmap|drawing engine cylinder cutaway diagram"


@pytest.mark.parametrize(("query", "requested", "strategy"), [
    ("loss function graph", "hybrid_image", "pillow"),
    ("quadratic function plot", "slide", "pillow"),
    ("published quadratic curve reference", "hybrid_image", "hybrid_image"),
    ("network architecture graph", "slide", "hybrid_image"),
])
def test_abstract_plot_routing_and_reference_images(monkeypatch, query, requested, strategy):
    monkeypatch.setenv("IMAGE_SEARCH_ENABLED", "true")
    monkeypatch.setenv("SEMANTIC_ANIMATION_ENABLED", "false")
    assert route_scene({"visual_query": query, "visual_type": requested}).strategy == strategy


def test_no_image_still_renders_deterministic_pillow_slide(tmp_path):
    service = Mock()
    service.find.return_value = None, None, "failed lookup", 2, ["provider timeout"]
    entry = {"chunk_id": "seg_0", "title": "Light and Energy", "bullets": ["The diagram was unavailable."],
             "visual_type": "web_image", "visual_query": "light rays"}
    first, second = [get_image([entry], str(tmp_path / directory), search_service=service)[0]
                     for directory in ("first", "second")]
    with open(first, "rb") as stream:
        rendered = stream.read()
    with open(second, "rb") as stream:
        assert stream.read() == rendered
    with Image.open(first) as image:
        assert image.size == (1280, 720)
