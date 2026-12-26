"""Regression coverage for compact semantic output at the batched planner boundary."""
import json
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from functions.image import generate_queries_function as planner
from functions.visual.visual_artifacts import visual_cache_key


def plan(monkeypatch, rows, *, enabled=True, category=None):
    monkeypatch.setenv("SEMANTIC_SLIDES_ENABLED", str(enabled).lower())
    monkeypatch.setattr(planner, "CEREBRAS_DEFAULT_MODEL", "gpt-oss-120b")
    monkeypatch.setattr(planner, "resolve_cerebras_api_key", lambda: "offline")
    monkeypatch.setattr(planner, "resolve_gemini_api_key", lambda: None)
    scenes = [SimpleNamespace(scene_id=row["scene_id"], key_concept="Example", visual_query="Example",
                              narration="This is a controlled slide planner example.") for row in rows]
    with patch.object(planner, "generate_cerebras_completion", return_value=json.dumps({"slides": rows})) as llm:
        categories = [category] * len(rows) if category else None
        result = planner.generate_storyboard_slide_specs("Example", scenes, categories)
        assert llm.call_count == 1
        assert llm.call_args.kwargs["max_tokens"] == (3000 if enabled else 2400)
        assert llm.call_args.kwargs.get("reasoning_effort") == ("low" if enabled else None)
        if not enabled:
            assert "icon_roles" not in llm.call_args.kwargs["prompt"]
    return result


def make_row(**extra):
    return {"scene_id": 0, "title": "Request sequence",
            "bullets": ["Client starts", "Network transfers", "Worker responds"],
            "layout_type": "flowchart", "diagram_nodes": ["Client", "Network", "Worker"], **extra}


ROLES = ["client", "network", "compute"]
LEGACY = {"version": 3, "kind": "process", "roles": ROLES}


@pytest.mark.parametrize("field", [dict(icon_roles=ROLES), dict(semantic_visual=LEGACY),
                                  dict(semantic_visual=dict(LEGACY, roles=[
                                      {"role": "client", "label": "Client"},
                                      {"role": "network", "label": "Network"},
                                      {"role": "compute", "label": "Worker"}]))])
def test_icon_forms_keep_identical_artifact_keys(monkeypatch, tmp_path, field):
    actual = plan(monkeypatch, [make_row(**field)])[0]
    assert actual["semantic_visual"] == LEGACY
    audio = tmp_path / "clip.wav"
    audio.write_bytes(b"synthetic")
    assert visual_cache_key(scene={}, audio_path=audio, semantic_visual=actual["semantic_visual"]) == (
        visual_cache_key(scene={}, audio_path=audio, semantic_visual=LEGACY))


@pytest.mark.parametrize("field", [
    dict(icon_roles=["compute", "network", {"role": "client", "label": "Client"}]),
    dict(icon_roles=["client", "network", "mouse"]),
    dict(icon_roles=["client", "network", "compute"], layout_type="process_steps"),
    dict(icon_roles=ROLES, semantic_visual=LEGACY),
    dict(icon_roles=ROLES, diagram_nodes=["Client", False, "Network", "Worker"]),
    dict(semantic_visual=dict(LEGACY, roles=[{"id": "client", "label": "Client", "extra": 1}, "network", "compute"])),
    dict(semantic_visual={"version": 1, "kind": "matrix", "items": [["1", "2"]]}),
])
def test_reject_optional_errors_and_keep_required_content(monkeypatch, field):
    row = make_row(**field)
    actual = plan(monkeypatch, [row])[0]
    assert actual["bullets"] == row["bullets"]
    assert actual["title"] == row["title"]
    assert actual["layout_type"] == row["layout_type"]
    assert "semantic_visual" not in actual
    assert actual["content_source"] == "llm_slide_planner"


@pytest.mark.parametrize("spec", [
    {"version": 1, "kind": "array", "items": ["-12", "0", "2.4"], "focus": [1]},
    {"version": 1, "kind": "matrix", "rows": [["1", "0"], ["2", "-0.5"]],
     "row_labels": ["First", "Second"], "column_labels": ["X", "Y"], "focus": [[1, 1]]},
])
def test_grid_values_and_disabled_compatibility(monkeypatch, spec):
    row = make_row(layout_type="concept_cards", diagram_nodes=[], semantic_visual=spec)
    on = plan(monkeypatch, [row])[0]
    assert on["semantic_visual"] == spec and on["diagram_nodes"]
    off = plan(monkeypatch, [row], enabled=False)[0]
    assert "semantic_visual" not in off and not off["diagram_nodes"]
    assert off["title"] == on["title"] and off["bullets"] == on["bullets"]


def test_required_content_fallback_and_concept_roles(monkeypatch):
    row = make_row(layout_type="concept_map", icon_roles=ROLES)
    assert plan(monkeypatch, [row])[0]["semantic_visual"]["kind"] == "concept"
    row["bullets"] = ["Too few", "Still too few"]
    result = plan(monkeypatch, [row])[0]
    assert result["content_source"] == "deterministic_fallback"
    assert "semantic_visual" not in result
