"""Targeted Phase 4.4 retrieval regressions. No network or model downloads."""
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from functions.image import image_providers as images, semantic_visual_matcher as clip
from functions.visual.visual_routing import route_scene


@pytest.mark.parametrize("subject", [
    "four-stroke engine cutaway", "CPU socket heatsink", "fiber optic connectors",
    "Roman aqueduct", "wind turbine blades", "steam locomotive piston",
    "kiln shelves", "pottery wheel", "reed valve",
])
def test_storyboard_physical_image(subject):
    assert route_scene(dict(visual_type="web_image", visual_query=subject), {"web_image": True}).strategy == "web_image"


@pytest.mark.parametrize("subject", ["loss function graph", "source code snippet", "abstract concept", "SQL syntax"])
def test_static_exclusions(subject):
    assert route_scene(dict(visual_type="web_image", visual_query=subject)).strategy == "pillow"


@pytest.mark.parametrize(("visual_type", "context"), [
    ("web_image", "Photosynthesis releases oxygen from green plants"),
    ("hybrid_image", "Plant cell mitosis chromosomes under a microscope"),
    ("web_image", "Human heart anatomy chambers and blood vessels"),
    ("hybrid_image", "Semiconductor wafer-level photolithography"),
    ("web_image", "Abstract modular data center architecture"),
    ("hybrid_image", "Gradient descent loss function graph"),
    ("web_image", "Python source code and syntax example"),
    ("hybrid_image", "Pressure cooker analogy for electrical flow"),
    ("web_image", "Unseen chemical reaction mechanism"),
    ("hybrid_image", "Unseen cellular microscopy image"),
    ("web_image", "Unseen cloud scalability model"),
])
def test_restricted_visual_classes_override_explicit_image_requests(visual_type, context):
    scene = {"visual_type": visual_type, "topic": context, "narration": context, "visual_query": context}
    assert route_scene(scene, {"web_image": True}).strategy == "pillow"


def test_restricted_routed_scenes_never_call_image_provider(tmp_path, monkeypatch):
    from unittest.mock import patch
    import functions.image.get_image_function as image_render

    monkeypatch.setenv("IMAGE_SEARCH_ENABLED", "true")
    contexts = ["plant cell mitosis chromosomes", "human heart anatomy chambers", "silicon wafer fabrication"]
    entries = []
    for index, context in enumerate(contexts):
        requested = "web_image" if index % 2 == 0 else "hybrid_image"
        route = route_scene({"visual_type": requested, "narration": context, "visual_query": context}, {"web_image": True})
        entries.append({"chunk_id": f"seg_{index}", "title": context, "chunk_text": context,
                       "visual_query": context, "visual_type": route.strategy,
                       "image_search_enabled": route.strategy in {"web_image", "hybrid_image", "hybrid_gif"}})
        assert route.strategy == "pillow"

    search = Mock()
    with patch.object(image_render.SlideCanvasRenderer, "render_slide"), \
         patch.object(image_render, "file_sha256", return_value="slide-hash"):
        image_render.get_image(entries, str(tmp_path), search_service=search)
    search.find.assert_not_called()


@pytest.mark.parametrize(("query", "topic"), [
    ("oxygen production plant", "Photosynthesis"), ("bass bridge construction", "Violinmaking"),
    ("traffic flow model", "Telecommunications"),
])
def test_domain_context(query, topic):
    assert images.ImageSearchService.build_query("", query, topic) == f"{query} {topic}"


@pytest.mark.parametrize("bad", [False, True])
def test_json_closed_even_on_parse_error(bad):
    provider = images.HttpProvider({})
    response = Mock()
    provider.get = Mock(return_value=response)
    if bad:
        response.json.side_effect = ValueError("invalid")
        with pytest.raises(ValueError):
            provider.get_json("test")
    else:
        provider.get_json("test")
    response.close.assert_called_once()


@pytest.mark.parametrize("diagram", [True, False])
def test_provider_order_and_bounded_empty_lookup(tmp_path, diagram):
    calls = []
    def adapter(name):
        p = Mock()
        p.search.side_effect = lambda q, n: calls.append((name, q)) or []
        return p
    names = ("pixabay", "wikimedia_commons")
    service = images.ImageSearchService(images.ImageProviderConfig(providers=names,cache_dir=str(tmp_path)),
                                        {name:adapter(name) for name in names})
    goal = "pendulum schematic" if diagram else "pendulum photograph"
    assert service.find("", goal)[0] is None
    assert [c[0] for c in calls] == (list(reversed(names)) if diagram else list(names))


def test_offline_safety_failure_is_memoized(monkeypatch):
    processor, model = Mock(), Mock(side_effect=ValueError("restricted torch loader"))
    monkeypatch.setattr(clip, "_model", None)
    monkeypatch.setattr(clip, "_offline_error", None)
    monkeypatch.setattr(clip, "is_offline_mode", lambda: True)
    monkeypatch.setattr(clip.CLIPProcessor, "from_pretrained", processor)
    monkeypatch.setattr(clip.CLIPModel, "from_pretrained", model)
    for _ in range(2):
        with pytest.raises(clip.ClipUnavailable, match="trusted local safetensors"):
            clip._load_model()
    model.assert_called_once_with(clip._MODEL_NAME, local_files_only=True, weights_only=True, use_safetensors=None)


def test_accepted_cache_separates_topic_and_policy(tmp_path):
    s = images.ImageSearchService(images.ImageProviderConfig(cache_dir=str(tmp_path)))
    first = s._accepted_paths("bridge", [], [], "Music")
    assert first != s._accepted_paths("bridge", [], [], "Engineering")
    old_constraints = '{"must_not_show":[],"must_show":[]}'
    assert first != s._cache_paths("bridge", "accepted", old_constraints)

@pytest.mark.parametrize("diagram", [False, True])
def test_topic_prompt_and_weak_stock_fallback(tmp_path, monkeypatch, diagram):
    from dataclasses import asdict
    from PIL import Image

    providers = {}
    for name, host in (("pixabay", "pixabay.com"), ("wikimedia_commons", "commons.wikimedia.org")):
        asset = images.Candidate(name, f"https://{host}/asset.jpg", f"https://{host}/page",
            "spring schematic" if diagram else "equipment", "author",
            "Pixabay License" if name == "pixabay" else "CC BY 4.0",
            "https://pixabay.com/" if name == "pixabay" else "https://creativecommons.org/licenses/by/4.0/",
            "credit", 640, 360)
        provider = Mock()
        provider.search.return_value = [asset]
        providers[name] = provider
    s = images.ImageSearchService(images.ImageProviderConfig(providers=tuple(providers), cache_dir=str(tmp_path)), providers)
    def download(provider, asset, q):
        path = tmp_path / (asset.provider + ".jpg")
        Image.new("RGB", (640, 360)).save(path)
        return path, {**asdict(asset), "quality_score": .5, "query": q}
    monkeypatch.setattr(s, "_download", download)
    anchors = []
    def score(paths, q, anchor, features):
        anchors.append(anchor)
        p = paths[0]
        return {p:.28}, {p:.26}, {p:{"coil":.217 if "pixabay" in p else .32}}
    monkeypatch.setattr(s, "_score_candidates", score)
    args = ("", "spring schematic" if diagram else "compression spring", ["coil"], [], "Mechanics")
    path, rec, *_ = s.find(*args)
    assert path and rec["provider"] == "wikimedia_commons"
    assert all(a.endswith("diagram" if diagram else "photograph") for a in anchors)
    assert providers["pixabay"].search.called == (not diagram)
    assert s.find(*args)[3] == 0


def test_paired_analogy_skips_retrieval_but_physical_example_still_routes():
    scene = dict(visual_type="web_image", key_concept="Analogy of water flow",
                 visual_query="water pipe, electric current")
    assert route_scene(scene).strategy == "pillow"
    scene["visual_query"] = "water pipe valve"
    assert route_scene(scene, {"web_image": True}).strategy == "web_image"

@pytest.mark.parametrize("concept", ["Analogy of pressure cooker", "Pressure cooker analogy", "Physical pressure cooker"])
def test_analogy_forms_only_route_paired_metaphor_to_slide(concept):
    scene = dict(visual_type="web_image", key_concept=concept,
                 visual_query="pressure cooker, volcano eruption")
    expected = "pillow" if concept != "Physical pressure cooker" else "web_image"
    assert route_scene(scene, {"web_image": True}).strategy == expected


def test_deadline_bounds_provider_pacing_and_returns_fallback(tmp_path, monkeypatch):
    import time
    monkeypatch.setattr(images, "_RETRIEVAL_BUDGET_SECONDS", 0.03)
    provider = images.HttpProvider({"min_request_interval_seconds": 1}, session=Mock(headers={}))
    images._RATE_LIMIT_STATE.clear()
    images._RATE_LIMIT_STATE[(provider.name, "example.com", "")] = {
        "last_request": time.monotonic(), "cooldown_until": 0, "min_interval": 1,
    }
    deadline = time.monotonic() + .02
    with pytest.raises(images.RetrievalDeadlineExceeded, match="pacing"):
        provider.get("https://example.com/image", deadline=deadline)
    provider.session.get.assert_not_called()


def test_find_stops_when_scene_budget_expires(tmp_path, monkeypatch):
    import time
    monkeypatch.setattr(images, "_RETRIEVAL_BUDGET_SECONDS", .01)
    provider = Mock()
    def slow_search(*args):
        time.sleep(.02)
        return []
    provider.search.side_effect = slow_search
    service = images.ImageSearchService(images.ImageProviderConfig(providers=("pixabay",),
        cache_dir=str(tmp_path)), {"pixabay":provider})
    result = service.find("narration", "hardware", topic_name="Technology")
    assert result[0] is None
    assert "deadline expired" in " ".join(result[-1])
    assert provider.search.call_count <= 1


def test_find_does_not_score_candidates_downloaded_after_deadline(tmp_path, monkeypatch):
    from dataclasses import asdict
    from PIL import Image

    clock = [0.0]
    monkeypatch.setattr(images.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(images, "_RETRIEVAL_BUDGET_SECONDS", .01)
    asset = images.Candidate(
        "pixabay", "https://pixabay.com/asset.jpg", "https://pixabay.com/page",
        "hardware image", "author", "Pixabay License",
        "https://pixabay.com/service/license-summary/", "credit", 640, 360,
    )
    provider = Mock()
    provider.search.return_value = [asset]
    service = images.ImageSearchService(
        images.ImageProviderConfig(providers=("pixabay",), cache_dir=str(tmp_path)),
        {"pixabay": provider},
    )
    path = tmp_path / "candidate.jpg"
    Image.new("RGB", (640, 360)).save(path)

    def late_download(*_args, **_kwargs):
        clock[0] = .02
        return path, {**asdict(asset), "quality_score": .5, "query": "hardware"}

    monkeypatch.setattr(service, "_download", late_download)
    score = Mock(return_value=({}, {}, {}))
    monkeypatch.setattr(service, "_score_candidates", score)
    result = service.find("scene", "hardware", topic_name="Technology")
    assert result[0] is None
    assert "deadline expired during candidate download" in " ".join(result[-1])
    score.assert_not_called()


def test_commons_query_keeps_one_required_subject_and_domain_context(tmp_path):
    calls = []
    pixabay, commons = Mock(), Mock()
    pixabay.search.return_value = []
    commons.search.side_effect = lambda query, limit: calls.append(query) or []
    service = images.ImageSearchService(
        images.ImageProviderConfig(providers=("pixabay", "wikimedia_commons"), cache_dir=str(tmp_path)),
        {"pixabay": pixabay, "wikimedia_commons": commons},
    )
    service.find(
        "A labeled cross-section diagram of the human heart shows four chambers.",
        "human heart anatomy chambers labeled diagram", ["heart", "chambers"], [], "Human Anatomy",
    )
    assert calls[0].casefold() == "heart human anatomy diagram"
    assert len(calls) == len(set(calls))
