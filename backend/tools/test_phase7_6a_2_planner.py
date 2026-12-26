"""Verify explicit semantic choices at the existing slide-planner boundary."""
from unittest.mock import patch

import pytest

from test_phase7_6a_1_planner import LEGACY, ROLES, make_row, plan
from functions.image import generate_queries_function as planner
from types import SimpleNamespace


@pytest.mark.parametrize("enabled,budget", [(True, 3000), (False, 2400)])
def test_gemini_fallback_budget(monkeypatch, enabled, budget):
    import json
    from google import genai
    monkeypatch.setenv("SEMANTIC_SLIDES_ENABLED", str(enabled).lower())
    monkeypatch.setattr(planner, "resolve_cerebras_api_key", lambda: "offline")
    monkeypatch.setattr(planner, "resolve_gemini_api_key", lambda: "offline")
    scene = SimpleNamespace(scene_id=0, key_concept="Example", visual_query="Example",
                            narration="Example", must_show=[], on_screen_text="")
    with patch.object(planner, "generate_cerebras_completion", return_value=None) as primary, patch.object(genai, "Client") as client:
        fallback = client.return_value.models.generate_content
        fallback.return_value.text = json.dumps({"slides": [make_row()]})
        result = planner.generate_storyboard_slide_specs("Example", [scene])
    assert result[0]["content_source"] == "llm_slide_planner"
    assert primary.call_count == 1 and primary.call_args.kwargs["max_tokens"] == budget
    assert fallback.call_count == 1 and fallback.call_args.kwargs["config"].max_output_tokens == budget
    if not enabled:
        assert "response_format" not in primary.call_args.kwargs
        assert "reasoning_effort" not in primary.call_args.kwargs


def test_schema_uses_strict_supported_subset():
    schema = planner._semantic_response_format(ROLES)["json_schema"]
    assert schema["strict"] is True
    root = schema["schema"]
    slide = root["properties"]["slides"]["items"]
    assert "visual" in slide["required"]
    choices = slide["properties"]["visual"]["anyOf"]
    assert [c["properties"]["kind"]["enum"][0] for c in choices] == ["none", "array", "matrix", "process", "concept"]
    assert choices[0]["required"] == ["kind"]
    assert all(not c["additionalProperties"] for c in [root, slide, *choices])
    assert "rows" in choices[2]["required"]
    assert "icon_roles" in choices[3]["required"]
    assert "layout_type" not in slide["properties"]
    assert choices[0]["properties"]["layout_type"]["enum"]


def test_explicit_process_steps_requires_valid_ordered_roles(monkeypatch):
    row = make_row(layout_type="process_steps", visual={"kind": "process", "icon_roles": ROLES})
    spec = plan(monkeypatch, [row])[0]
    assert spec["layout_type"] == "flowchart"
    assert spec["semantic_visual"] == LEGACY
    assert spec["bullets"] == row["bullets"] and spec["diagram_nodes"] == row["diagram_nodes"]
    for updates in [{"visual": {"kind": "process", "icon_roles": ROLES[:2]}},
                    {"visual": {"kind": "process", "icon_roles": ["bad"]*3}},
                    {"equation": "x = 1"}, {"table_rows": [["A", "B"], ["0", "1"]]}]:
        output = plan(monkeypatch, [dict(row, **updates)])[0]
        assert output["layout_type"] == "process_steps" and "semantic_visual" not in output
        assert output["bullets"] == row["bullets"] and output["diagram_nodes"] == row["diagram_nodes"]


@pytest.mark.parametrize("visual", [
    {"kind": "none"}, None, {"kind": "concept", "icon_roles": ROLES},
    {"kind": "process", "icon_roles": ROLES, "extra": 1},
])
def test_visual_mismatch_or_none_keeps_stable_fields(monkeypatch, visual):
    row = make_row(visual=visual)
    output = plan(monkeypatch, [row])[0]
    assert output["layout_type"] == row["layout_type"] and "semantic_visual" not in output
    assert output["diagram_nodes"] == row["diagram_nodes"]


def test_explicit_grid_is_authoritative_with_stable_labels(monkeypatch):
    visual = {"kind": "matrix", "rows": [["0", "-2"], ["3.4", "5"]],
              "row_labels": ["A", "B"], "column_labels": ["X", "Y"], "focus": [[0, 1]]}
    row = make_row(visual=visual, layout_type="concept_cards", diagram_nodes=[])
    output = plan(monkeypatch, [row])[0]
    assert output["semantic_visual"] == dict(visual, version=1)
    assert output["diagram_nodes"] == ["Columns: X | Y", "A: 0 | -2", "B: 3.4 | 5"]
    off = plan(monkeypatch, [row], enabled=False)[0]
    assert "semantic_visual" not in off and not off["diagram_nodes"]


@pytest.mark.parametrize("kind,layout,payload", [
    ("array", "concept_cards", {"items": ["-1", "0", "2.5"], "focus": [1]}),
    ("matrix", "concept_cards", {"rows": [["0", "-2"], ["3.4", "5"]],
                                  "row_labels": ["A", "B"], "column_labels": ["X", "Y"], "focus": [[1, 1]]}),
    ("process", "flowchart", {"icon_roles": ROLES}),
    ("concept", "concept_map", {"icon_roles": ROLES}),
])
def test_new_wire_layouts_and_renderer_panel(monkeypatch, tmp_path, kind, layout, payload):
    from PIL import Image, ImageChops
    from functions.image import advanced_semantic_visual, semantic_visual
    from functions.image.get_image_function import SlideCanvasRenderer

    row = make_row(visual={"kind": kind, **payload})
    row.pop("layout_type")
    grid = kind in ("array", "matrix")
    if grid:
        # Unrelated process labels must prevent a grid from replacing them.
        conflict = plan(monkeypatch, [row])[0]
        assert "semantic_visual" not in conflict and conflict["diagram_nodes"] == row["diagram_nodes"]
        row.pop("diagram_nodes")
    result = plan(monkeypatch, [row])[0]
    assert result["layout_type"] == layout
    assert result["semantic_visual"]["kind"] == kind
    spec = result["semantic_visual"]
    if grid:
        assert spec == dict(payload, version=1, kind=kind)
        assert result["diagram_nodes"] == semantic_visual.baseline_labels(spec)
    else:
        assert spec["roles"] == payload["icon_roles"]
        assert result["diagram_nodes"] == row["diagram_nodes"]
    assert result["bullets"] == row["bullets"]
    renderer = SlideCanvasRenderer()
    opts = {k: v for k, v in result.items() if k not in ("semantic_visual", "content_source")}
    module, name = (semantic_visual, "draw_structure") if grid else (advanced_semantic_visual, "compose_panel")
    with patch.object(module, name, wraps=getattr(module, name)) as panel:
        path = renderer.render_slide(**opts, semantic_visual=spec, save_path=str(tmp_path / f"{kind}.jpg"))
        panel.assert_called_once()
        assert panel.call_args.args[1] == spec
    stable = renderer.render_slide(**opts, save_path=str(tmp_path / "stable.jpg"))
    with Image.open(path) as rendered, Image.open(stable) as baseline:
        assert rendered.size == (1280, 720)
        delta = ImageChops.difference(rendered, baseline)
        assert delta.getbbox() and not delta.crop((960, 430, 1225, 665)).getbbox()


def test_new_wire_none_hints_exclusions_and_bad_roles_keep_content(monkeypatch):
    row = make_row(visual={"kind": "none", "layout_type": "cycle"},
                   diagram_nodes=["A", "B", "C"])
    row.pop("layout_type")
    assert plan(monkeypatch, [row])[0]["layout_type"] == "cycle"
    for category in ("INTRO_OVERVIEW", "SUMMARY_CONCLUSION", "BENEFITS_COMPARISON"):
        process = dict(row, visual={"kind": "process", "icon_roles": ROLES})
        excluded = plan(monkeypatch, [process], category=category)[0]
        assert excluded["category"] == category and "semantic_visual" not in excluded
        assert excluded["diagram_nodes"] == process["diagram_nodes"]
    bad = make_row(visual={"kind": "process", "icon_roles": ["bad"] * 3})
    bad.pop("layout_type")
    result = plan(monkeypatch, [bad])[0]
    assert "semantic_visual" not in result and result["bullets"] == bad["bullets"]


@pytest.mark.parametrize("enabled,model", [(True,"gpt-oss-120b"), (False,"gpt-oss-120b"), (True,"other-model")])
def test_schema_rejection_does_not_retry_primary(monkeypatch, enabled, model):
    monkeypatch.setenv("SEMANTIC_SLIDES_ENABLED", str(enabled).lower())
    monkeypatch.setattr(planner, "CEREBRAS_DEFAULT_MODEL", model)
    monkeypatch.setattr(planner, "resolve_cerebras_api_key", lambda: "offline")
    monkeypatch.setattr(planner, "resolve_gemini_api_key", lambda: None)
    scene = SimpleNamespace(scene_id=0, key_concept="Example", visual_query="Example",
                            narration="This is an example from a controlled storyboard.")
    with patch.object(planner, "generate_cerebras_completion", side_effect=ValueError("Unsupported schema")) as provider:
        result = planner.generate_storyboard_slide_specs("Example", [scene])
    provider.assert_called_once()
    kwargs = provider.call_args.kwargs
    assert kwargs["max_tokens"] == (3000 if enabled else 2400)
    if enabled and model == "gpt-oss-120b":
        assert kwargs["response_format"]["json_schema"]["strict"] is True
        assert kwargs["reasoning_effort"] == "low"
    else:
        assert "response_format" not in kwargs and "reasoning_effort" not in kwargs
    assert result[0]["content_source"] == "deterministic_fallback"
