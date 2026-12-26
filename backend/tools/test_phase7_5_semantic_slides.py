"""Offline Phase 7.5 production-path checks. PHASE75_SAMPLES optionally saves evidence."""
import io
import json
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from PIL import Image, ImageChops

import phase7_3_advanced_visual_prototype as prototype
from functions.image import generate_queries_function as planner
from functions.image.get_image_function import SlideCanvasRenderer, TOP_HERO
from functions.image.semantic_visual import baseline_labels, validated_visual
from functions.pipeline import cache_utils
from functions.pipeline.create_audio_image_function import create_audio_image
from functions.visual.visual_artifacts import visual_cache_key, visual_scene_fingerprint
from functions.visual.visual_renderer import _slide_render_data, _render_scene_concept_slide


def render(opts, spec=None):
    sink = io.BytesIO()
    SlideCanvasRenderer().render_slide(**opts, semantic_visual=spec, save_path=sink)
    return sink.getvalue()


def cases():
    fixtures = prototype.fixtures()
    if not any(name == "13_reference_photo" for name, *_ in fixtures):
        # Keep reference-image coverage on clones without the optional benchmark photo.
        fixtures.append(("13_reference_photo", dict(
            title="Data center signal path", category="KEY_CONCEPTS",
            bullets=["Trace the path from client to switch to server."],
            layout_type="flowchart", diagram_nodes=["Client device", "Network switch", "Rack server"],
            reference_image=prototype.ROOT / "backend/characters/Benjamin.png"),
            None, prototype.advanced("process", ["client", "network", "compute"])))
    for name, options, old, new in fixtures:
        yield name, options, new or old
    grid = dict(version=1, kind="matrix", rows=[["-0.05", "0", "1", "2"], ["3", "4", "5", "6"],
                                               ["7", "8", "9", "10"], ["11", "12", "13", "14"]],
                row_labels=list("ABCD"), column_labels=list("WXYZ"), focus=[[0, 0], [0, 1]])
    yield "u5_matrix", dict(category="IMPLEMENTATION_STEPS", title="Signed measurements",
                            bullets=["Compare the first two observations."], layout_type="concept_cards",
                            diagram_nodes=baseline_labels(grid)), grid
    yield "hub", dict(category="ARCHITECTURE_STRUCTURE", title="Monitoring system",
                      bullets=["Sensors report readings to a controller."], layout_type="concept_map",
                      diagram_nodes=["Controller", "Sensors", "Network", "Log"]), prototype.advanced(
                          "concept", ["compute", "measure", "network", "document"])


@pytest.mark.parametrize("name,opts,spec", list(cases()))
def test_production_render(monkeypatch, name, opts, spec):
    monkeypatch.delenv("SEMANTIC_SLIDES_ENABLED", raising=False)
    original = render(opts)
    with patch("functions.image.semantic_visual.icon_mask", side_effect=AssertionError):
        assert render(opts, spec) == original
    previous = Path("temp/phase7_3") / (name + "_baseline.jpg")
    if previous.exists():
        assert previous.read_bytes() == original
    monkeypatch.setenv("SEMANTIC_SLIDES_ENABLED", "true")
    actual = render(opts, spec)
    if name[:2] in ("01", "03", "04", "12", "15", "16"):
        assert actual == original  # excluded, absent, incomplete roles or box
        if name != "04_power_query":
            return
        spec = prototype.advanced("process", ["document", "process", "process", "table"])
        actual = render(opts, spec)
    assert actual != original
    with Image.open(io.BytesIO(original)) as base, Image.open(io.BytesIO(actual)) as result:
        assert result.size == (1280, 720)
        diff = ImageChops.difference(base, result)
        assert not diff.crop((960, 430, 1226, 666)).getbbox()
        assert not diff.crop((0, 432, 1280, 720)).getbbox()
        if opts.get("reference_image") or opts.get("code_snippet"):
            assert not diff.crop((720, 0, 1280, 720)).getbbox()
        x, y = TOP_HERO[:2]
        assert max(abs(a-b) for a,b in zip(result.getpixel((x,y)), base.getpixel((x,y)))) < 15
    if os.getenv("PHASE75_SAMPLES"):
        dest = Path(os.environ["PHASE75_SAMPLES"])
        dest.mkdir(exist_ok=True, parents=True)
        (dest / (name + ".jpg")).write_bytes(actual)


def test_rejects_and_falls_back(monkeypatch):
    monkeypatch.setenv("SEMANTIC_SLIDES_ENABLED", "true")
    _, opts, array = list(cases())[4]
    for category in ("KEY_CONCEPTS", "IMPLEMENTATION_STEPS", "ARCHITECTURE_STRUCTURE", "WORKFLOW_PROCESS"):
        options = dict(opts, category=category)
        assert render(options, array) != render(options)
    for category in ("INTRO_OVERVIEW", "SUMMARY_CONCLUSION", "BENEFITS_COMPARISON"):
        options = dict(opts, category=category)
        assert render(options, array) == render(options)
    huge = dict(version=1, kind="matrix", rows=[["水"*30]*4]*4)
    for bad in [huge, dict(array, items=["a"]*9), dict(array, focus=[True]), dict(array, version=True),
                dict(array, kind="graph"), dict(array, extra=1), dict(array, items=[0, 1]),
                dict(version=1, kind="matrix", rows=[["1","2"],["3","4","5"]]),
                dict(version=1, kind="matrix", rows=[["1","2"]]*2, row_labels=["x"])]:
        assert validated_visual(bad, "concept_cards", [], "KEY_CONCEPTS") is None
    _, flow, roles = list(cases())[1]
    for extra in (dict(equation="x = 2"), dict(code_snippet="x = 0"), dict(table_rows=[["A","B"],["1","2"]])):
        mixed = dict(opts, **extra)
        assert render(mixed, array) == render(mixed)
    long_flow = dict(flow, diagram_nodes=["Verify the source before processing",
                                        "Inspect each value in the input file",
                                        "Save the output in the selected folder"])
    assert render(long_flow, roles) != render(long_flow)
    assert render(dict(opts, diagram_nodes=["Other"]), array) == render(dict(opts, diagram_nodes=["Other"]))
    for invalid in [["compute"], ["time", None, "client"], ["box"]*3, ["unknown"]*3]:
        assert render(flow, dict(roles, roles=invalid)) == render(flow)
    with patch("functions.image.advanced_semantic_visual.icon_mask", return_value=None):
        assert render(flow, roles) == render(flow)
    examples = {name: (opts, spec) for name, opts, spec in cases()}
    for opts, spec in (examples["16_concept"], examples["hub"]):
        narrow = dict(opts, code_snippet="x = 0")
        assert render(narrow, spec) == render(narrow)
    with patch("functions.image.get_image_function._diagram_geometry", side_effect=AssertionError):
        render(flow, roles)


def test_batch_manifest_and_fallback(monkeypatch, tmp_path):
    _, opts, spec = list(cases())[4]
    scenes = [SimpleNamespace(scene_id=i, key_concept="Search", visual_query="values", narration="Use index 2.",
                              visual_type="pillow", must_show=[], must_not_show=[]) for i in range(3)]
    rows = [dict(scene_id=i, title="Search", bullets=["Target zero", "Check midpoint", "Return position"],
                 layout_type="concept_cards", diagram_nodes=[], semantic_visual=spec if i == 1 else {"bad": 1})
            for i in range(3)]
    with patch.object(planner, "resolve_cerebras_api_key", return_value="offline"), patch.object(
            planner, "generate_cerebras_completion", return_value=json.dumps({"slides": rows})) as llm:
        monkeypatch.setenv("SEMANTIC_SLIDES_ENABLED", "false")
        assert "semantic_visual" not in planner.generate_storyboard_slide_specs("Search", scenes)[1]
        assert "semantic_visual" not in llm.call_args.kwargs["prompt"]
        monkeypatch.setenv("SEMANTIC_SLIDES_ENABLED", "true")
        with patch("functions.pipeline.create_audio_image_function.create_speech") as speech:
            create_audio_image("Search", SimpleNamespace(scenes=scenes), "Sophia", str(tmp_path))
        assert speech.call_count == 3 and llm.call_count == 2
        assert '"visual" object' in llm.call_args.kwargs["prompt"]
        assert llm.call_args.kwargs["max_tokens"] == 3000
    records = json.loads((tmp_path / "visual_manifest.json").read_text())
    assert "semantic_visual" not in records[0] and records[0]["title"] == "Search"
    record = records[1]
    assert record["semantic_visual"] == spec and record["diagram_nodes"] == baseline_labels(spec)
    merged = _slide_render_data(SimpleNamespace(input_data={"query":"values"}), record, scenes[1])
    assert merged["semantic_visual"] == spec
    fallback = tmp_path / "fallback.jpg"
    _render_scene_concept_slide(scenes[1], str(fallback), spec=merged)
    with Image.open(fallback) as result, Image.open(tmp_path / "images/seg_1.jpg") as main:
        assert result.crop(TOP_HERO).tobytes() == main.crop(TOP_HERO).tobytes()
    monkeypatch.setenv("SEMANTIC_SLIDES_ENABLED", "false")
    assert "semantic_visual" not in _slide_render_data(None, record, scenes[1])


def test_mode_cache_isolation(monkeypatch, tmp_path):
    monkeypatch.setattr(cache_utils, "get_cache_dirs", lambda: [str(tmp_path)])
    source = tmp_path / "source.bin"
    keys = set()
    for enabled in ("false", "true"):
        monkeypatch.setenv("SEMANTIC_SLIDES_ENABLED", enabled)
        assert not cache_utils.find_cached_video("Search")["exists"]
        source.write_bytes(b"same audio")
        keys.add((visual_scene_fingerprint({}), visual_cache_key(scene={}, audio_path=source)))
        source.write_bytes(enabled.encode())
        cache_utils.publish_cached_video(source, "Search", str(tmp_path))
    assert len({k[0] for k in keys}) == 1  # Same storyboard can supply stable slide copy.
    assert len({k[1] for k in keys}) == 2  # Encoded artifacts still separate the modes.
    for enabled in ("false", "true"):
        monkeypatch.setenv("SEMANTIC_SLIDES_ENABLED", enabled)
        assert Path(cache_utils.find_cached_video("Search")["path"]).read_bytes() == enabled.encode()


def test_scene_artifact_cache_and_highlight_change(monkeypatch, tmp_path):
    from functions.image.get_image_function import get_image
    from functions.script.storyboard_schema import Scene, Storyboard
    from functions.script.langgraph_pipeline import _validated_visual_specs
    from functions.visual.visual_artifacts import MediaInfo, load_visual_manifest
    from functions.visual.visual_renderer import render_all_visual_scenes

    monkeypatch.setenv("SEMANTIC_SLIDES_ENABLED", "true")
    scene = Scene(scene_id=0, key_concept="Index values", narration="Locate the midpoint of the sorted values.",
                  visual_query="Index values", on_screen_text="Index values", estimated_seconds=5,
                  visual_type="pillow")
    storyboard = Storyboard(title="Search", scenes=[scene])
    specs = _validated_visual_specs(storyboard)
    _, opts, visual = list(cases())[4]
    (tmp_path / "audio").mkdir()
    (tmp_path / "audio/seg_0.wav").write_bytes(b"offline")
    get_image([dict(opts, chunk_id="seg_0", scene_id=0, image_search_enabled=False, semantic_visual=visual,
                    scene_fingerprint=visual_scene_fingerprint(scene))], str(tmp_path))
    media = MediaInfo(duration_seconds=5, width=1280, height=720, fps=25, codec="h264", pixel_format="yuv420p")

    def encode(path, chunk_ids):
        target = Path(path, "image_videos/seg_0.mp4")
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(b"offline")

    def run():
        render_all_visual_scenes(str(tmp_path), storyboard, specs)
        return load_visual_manifest(tmp_path).scenes[0]

    with (patch("functions.video.create_image_videos_function.create_image_videos", side_effect=encode) as video,
          patch("functions.visual.visual_renderer.probe_visual_video", return_value=media)):
        initial = run()
        assert initial.spec.input_data["semantic_visual"] == visual
        assert run().cache_status == "hit" and video.call_count == 1
        specs[0]["input_data"]["semantic_visual"] = dict(visual, focus=[0])
        changed = run()
        assert changed.cache_key != initial.cache_key and video.call_count == 2
        assert changed.spec.input_data["semantic_visual"]["focus"] == [0]
        original_record = json.loads((tmp_path / "visual_manifest.json").read_text())[0]
        prepared = tmp_path / "images/seg_0.jpg"
        monkeypatch.setenv("SEMANTIC_SLIDES_ENABLED", "false")
        assert _slide_render_data(None, original_record, scene)["title"] == opts["title"]
        off = run()
        assert off.cache_key != changed.cache_key
        assert "semantic_visual" not in off.spec.input_data
        with Image.open(prepared) as slide, Image.open(io.BytesIO(render(opts))) as stable:
            assert slide.crop(TOP_HERO).tobytes() == stable.crop(TOP_HERO).tobytes()
        monkeypatch.setenv("SEMANTIC_SLIDES_ENABLED", "true")
        on = run()
        assert on.cache_key != off.cache_key
        assert prepared.read_bytes() != render(opts)
