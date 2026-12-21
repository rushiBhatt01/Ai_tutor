import json
import sys
from pathlib import Path
from unittest.mock import patch
from PIL import Image, ImageDraw
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from functions.image.get_image_function import RIGHT_TOP, SlideCanvasRenderer
from slide_utils import fit_label, load_slide_fonts


def test_multiline_code_survives_manifest_fallback_and_reports_overflow(tmp_path, caplog):
    from functions.image.get_image_function import get_image
    from functions.visual.visual_renderer import _render_scene_concept_slide
    code = "if count:\n    return count + 1\n\n" + "\n".join(["x" * 80] * 6)
    drawn = ImageDraw.ImageDraw.text
    calls = []

    def record(self, xy, text, *args, **kwargs):
        calls.append((xy, text))
        return drawn(self, xy, text, *args, **kwargs)

    with patch.object(ImageDraw.ImageDraw, "text", record):
        get_image([{"chunk_id": "seg_0", "code_snippet": code, "image_search_enabled": False}], str(tmp_path))
        manifest = json.loads((tmp_path / "visual_manifest.json").read_text(encoding="utf-8"))
        primary_code = [(xy, text) for xy, text in calls if xy[0] == 790]
        calls.clear()
        _render_scene_concept_slide(None, str(tmp_path / "fallback.jpg"), spec=manifest[0])
    assert [(xy, text) for xy, text in calls if xy[0] == 790] == primary_code
    assert ((790, 168), "if count:") in calls
    assert ((790, 198), "    return count + 1") in calls
    assert ((790, 228), "") in calls
    assert any(text.startswith("xxxx") and text.endswith("...") for _, text in calls)
    assert ((790, 378), "...") in calls
    assert "Code snippet exceeds available slide space" in caplog.text


def test_timeline_badges_clear_axis_and_markers(tmp_path):
    renderer = SlideCanvasRenderer()
    milestones = ["Collect", "Review", "Publish"]
    with patch.object(ImageDraw.ImageDraw, "text", autospec=True) as text, \
            patch.object(ImageDraw.ImageDraw, "ellipse", autospec=True) as ellipse:
        renderer.render_slide("Schedule", "KEY_CONCEPTS", [], layout_type="timeline",
                              diagram_nodes=milestones, save_path=tmp_path / "timeline.jpg")
    badges = [(xy, value) for _, xy, value in (call.args for call in text.call_args_list)
              if value in ("01", "02", "03")]
    assert [value for _, value in badges] == ["01", "02", "03"]
    assert [call.args[2] for call in text.call_args_list if call.args[2] in milestones] == milestones
    for ((x, y), label), marker in zip(badges, ellipse.call_args_list[-3:], strict=True):
        left, top, right, bottom = marker.args[1]
        assert x == left and y + renderer.cat_font.getbbox(label, anchor="lt")[3] < top
        assert right < 1220 and bottom < 435


@pytest.mark.parametrize("layout,count", [("flowchart", 8), ("cycle", 5), ("concept_map", 8),
                                            ("semantic_triple", 8), ("comparison_table", 6)])
def test_all_labels_drawn(tmp_path, layout, count):
    labels = ["Stage " + str(i) for i in range(count)]
    bullets = ["Bullet " + str(i) for i in range(6)]
    with patch.object(ImageDraw.ImageDraw, "text", autospec=True) as draw:
        SlideCanvasRenderer().render_slide("Title", "KEY_CONCEPTS", bullets, layout_type=layout,
            save_path=tmp_path / "slide.jpg", diagram_nodes=labels, table_rows=[[x, "Value"] for x in labels])
    drawn = [call.args[2] for call in draw.call_args_list]
    assert set(labels + bullets) <= set(drawn)
    with Image.open(tmp_path / "slide.jpg") as im:
        assert im.size == (1280, 720)


def test_word_boundaries_and_visible_overflow():
    font = load_slide_fonts()[2]
    text = "Anaphase Separate Chromatids"
    face, lines, step = fit_label(text, font, 92, 65)
    assert " ".join(lines) == text
    assert max(map(face.getlength, lines)) <= 92 and len(lines)*step <= 65
    assert fit_label("x"*200, font, 90, 30)[1][-1].endswith("...")

def test_reference_corners_survive_and_presenter_area_stays_clear(tmp_path):
    source = Image.new("RGB", (700, 120), "white")
    pen = ImageDraw.Draw(source)
    for x in (0, 680):
        for y in (0, 100):
            pen.rectangle((x,y,x+19,y+19), fill="red")
    source.save(tmp_path/"reference.png")
    renderer = SlideCanvasRenderer()
    for name, ref in (("plain", None), ("ref", str(tmp_path/"reference.png"))):
        renderer.render_slide("Test", "KEY_CONCEPTS", ["Example"], reference_image=ref,
                              save_path=tmp_path/f"{name}.jpg")
    with Image.open(tmp_path/"ref.jpg") as im, Image.open(tmp_path/"plain.jpg") as plain:
        left, top, right, bottom = RIGHT_TOP
        scale = min(1, (right-left-12)/source.width, (bottom-top-12)/source.height)
        width, height = round(source.width*scale), round(source.height*scale)
        x0, y0 = (left+right-width)//2, (top+bottom-height)//2
        # Red markers survive at the four original source corners.
        for x in (10, 690):
            for y in (10, 110):
                r,g,b = im.getpixel((x0+round(x*scale), y0+round(y*scale)))
                assert r > 180 and g < 80 and b < 80

        # The white field and red markers together span the contained bounds.
        mask = im.crop(RIGHT_TOP).getchannel("R").point(lambda value: 255 if value > 180 else 0)
        bounds = mask.getbbox()
        expected = (x0-left, y0-top, x0+width-left, y0+height-top)
        assert bounds is not None
        assert all(abs(actual-target) <= 1 for actual,target in zip(bounds, expected))

        zone = (960,430,1226,666)
        assert im.crop(zone).tobytes() == plain.crop(zone).tobytes()

def test_validated_spec_data_reaches_slide_renderer_and_renders(tmp_path, monkeypatch):
    from functions.visual.visual_renderer import _render_scene_concept_slide, _slide_render_data, visual_scene_fingerprint
    from functions.script.langgraph_pipeline import Scene
    from functions.visual.visual_artifacts import VisualSpecSummary
    from unittest.mock import wraps
    import functions.image.get_image_function as image_mod

    nodes = [f"Stage {i}" for i in range(6)]
    rows = [["Property", "TCP"], *[[f"Row {i}", f"Value {i}"] for i in range(1, 6)]]
    spec = VisualSpecSummary(scene_id=0, topic="Mitosis", visual_goal="Stages", visual_type="pillow",
        duration_seconds=5, width=1280, height=720, fps=25,
        input_data={"title": "Six-stage process", "bullets": [f"Bullet {i}" for i in range(6)],
                    "layout_type": "flowchart", "diagram_nodes": nodes, "table_rows": rows,
                    "equation": "a + b = c", "category": "KEY_CONCEPTS"})
    captured = {}
    original = image_mod.SlideCanvasRenderer.render_slide
    def record(self, **kwargs):
        captured.update(kwargs)
        return original(self, **kwargs)
    monkeypatch.setattr(image_mod.SlideCanvasRenderer, "render_slide", record)
    scene = Scene(scene_id=0, key_concept="Fallback", narration="A factual description.",
                  on_screen_text="Fallback slide", visual_query="Diagram fallback", estimated_seconds=5, visual_type="pillow")
    legacy = {"scene_fingerprint": visual_scene_fingerprint(scene), "title": "Stale", "layout_type": "equation",
              "diagram_nodes": ["old 1", "old 2", "old 3", "old 4"], "bullets": ["old bullet"]}
    render_data = _slide_render_data(spec, legacy, scene)
    assert render_data["title"] == "Six-stage process" and render_data["layout_type"] == "flowchart"
    assert render_data["diagram_nodes"] == nodes and render_data["bullets"] == spec.input_data["bullets"]
    output = tmp_path / "fallback.jpg"
    _render_scene_concept_slide(scene, str(output), spec=render_data)
    assert captured["layout_type"] == "flowchart"
    assert captured["diagram_nodes"] == nodes and captured["table_rows"] == rows
    assert captured["bullets"] == spec.input_data["bullets"] and captured["equation"] == spec.input_data["equation"]
    with Image.open(output) as slide:
        assert slide.size == (1280, 720)
        assert slide.getbbox() == (0, 0, 1280, 720)


def test_legacy_only_slide_data_still_fills_fallback(tmp_path):
    from functions.visual.visual_renderer import _render_scene_concept_slide, _slide_render_data, visual_scene_fingerprint
    from functions.script.langgraph_pipeline import Scene

    scene = Scene(scene_id=0, key_concept="Fallback", narration="A sufficiently long fallback description.",
                  on_screen_text="Fallback", visual_query="Fallback visual", estimated_seconds=5, visual_type="pillow")
    legacy = {"scene_fingerprint": visual_scene_fingerprint(scene), "layout_type": "cycle", "diagram_nodes": ["A", "B", "C"]}
    data = _slide_render_data(None, legacy, scene)
    assert data == legacy
    output = tmp_path / "legacy.jpg"
    _render_scene_concept_slide(scene, str(output), spec=data)
    with Image.open(output) as slide:
        assert slide.size == (1280, 720)


def test_raw_slide_spec_normalizes_and_renders_supported_content(tmp_path, monkeypatch):
    import json
    from types import SimpleNamespace
    from functions.image import generate_queries_function as planner
    from functions.visual.visual_renderer import _render_scene_concept_slide
    from functions.visual.visual_artifacts import VisualSpecSummary

    nodes = [f"Mitosis stage {i}" for i in range(1, 9)]
    rows = [["Property", "TCP", "UDP"], *[[f"Row {i}", "Longer reliable value", "Short value"] for i in range(1, 6)]]
    bullets = [f"Instruction number {i}" for i in range(6)]
    raw = {"slides": [{"scene_id": 0, "title": "Mitosis and comparison", "bullets": bullets,
        "layout_type": "flowchart", "diagram_nodes": nodes, "table_rows": rows, "equation": "a + b = c"}]}
    monkeypatch.setattr(planner, "resolve_cerebras_api_key", lambda: "test")
    monkeypatch.setattr(planner, "generate_cerebras_completion", lambda **kwargs: json.dumps(raw))
    scene = SimpleNamespace(scene_id=0, category="KEY_CONCEPTS", key_concept="Mitosis",
        learning_objective="Explain the process", narration="This narration explains each stage.",
        visual_query="Mitosis stages", on_screen_text="Mitosis", must_show=[])
    normalized = planner.generate_storyboard_slide_specs("Biology", [scene], ["KEY_CONCEPTS"])[0]
    assert normalized["diagram_nodes"] == nodes
    assert normalized["table_rows"] == rows and normalized["bullets"] == bullets
    validated = VisualSpecSummary(scene_id=0, topic="Mitosis", visual_goal="Stages", visual_type="pillow",
        duration_seconds=5, width=1280, height=720, fps=25, input_data=normalized)
    output = tmp_path / "roundtrip.jpg"
    _render_scene_concept_slide(scene, str(output), spec=validated.input_data)
    with Image.open(output) as slide:
        assert slide.size == (1280, 720)


@pytest.mark.parametrize("spec", [{}, {"layout_type": None, "diagram_nodes": "bad", "table_rows": {},
                                    "equation": [], "bullets": None}])
def test_sparse_or_malformed_fallback_spec_renders(tmp_path, spec):
    from functions.visual.visual_renderer import _render_scene_concept_slide
    from functions.script.langgraph_pipeline import Scene

    scene = Scene(scene_id=0, key_concept="Fallback", narration="The concept is described here.",
                  on_screen_text="Fallback slide", visual_query="Neutral visual", estimated_seconds=5, visual_type="pillow")
    output = tmp_path / "sparse.jpg"
    _render_scene_concept_slide(scene, str(output), spec=spec)
    with Image.open(output) as slide:
        assert slide.size == (1280, 720)
