"""Semantic-timeline animation renderer shared by the POC CLI and production visuals."""
import argparse
from functools import lru_cache
import json
import math
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from slide_utils import load_slide_fonts, safe_slide_text  # noqa: E402

WIDTH, HEIGHT, FPS = 1280, 720, 25
PRESENTER = (965, 435, 1220, 660)
SAFE_RIGHT = 930
MAX_ELEMENTS, MAX_STEPS, MAX_BYTES = 16, 12, 32_000
MAX_TEXT = 120


class SemanticSpecError(ValueError):
    """A generated or supplied animation specification cannot be rendered safely."""

    def __init__(self, message, stage="validation"):
        super().__init__(message)
        self.stage = stage


def _strict_object(properties):
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


def _variant(kind, fields, target=True):
    properties = {"type": {"enum": [kind]}}
    if target:
        properties["target"] = {"type": "string"}
    properties.update(fields)
    return _strict_object(properties)


def _semantic_output_schema():
    text = {"type": "string"}
    nullable_text = {"type": ["string", "null"]}
    color = {"type": "string", "enum": sorted(COLORS)}
    nullable_color = {"anyOf": [color, {"type": "null"}]}
    drawable_fields = {
        "id": text, "label": nullable_text, "sublabel": nullable_text,
        "color": color, "visible": {"type": "boolean"},
        "row": {"type": ["integer", "null"]}, "column": {"type": ["integer", "null"]},
    }
    element_schemas = []
    for kind in ("box", "node", "circle", "badge", "token", "pointer", "text", "collection"):
        element_schemas.append(_strict_object({"kind": {"enum": [kind]}, **drawable_fields}))
    element_schemas.extend([
        _strict_object({"kind": {"enum": ["group"]}, **drawable_fields, "children": {"type": "array", "items": text}}),
        _strict_object({"kind": {"enum": ["table"]}, **drawable_fields, "rows": {"type": "array", "items": {"type": "array", "items": text}}}),
        _strict_object({"kind": {"enum": ["arrow", "edge"]}, "id": text, "src": text, "dst": text, "label": nullable_text, "color": color, "visible": {"type": "boolean"}}),
        _strict_object({"kind": {"enum": ["curve", "path", "axis"]}, "id": text, "points": {"type": "array", "items": {"type": "array", "items": {"type": "number"}}}, "label": nullable_text, "color": color, "visible": {"type": "boolean"}}),
    ])
    action_schemas = [
        _variant(kind, {}) for kind in ("appear", "disappear", "dim")
    ]
    action_schemas.extend([
        _variant("highlight", {"color": color}),
        _variant("change_color", {"color": color}),
        _variant("move", {"to": text}),
        _variant("follow_path", {"path": text}),
        _variant("update_label", {"label": text, "field": {"enum": ["label", "sublabel"]}}),
        _variant("update_curve", {"points": {"type": "array", "items": {"type": "array", "items": {"type": "number"}}}}),
        _variant("update_table", {"rows": {"type": "array", "items": {"type": "array", "items": text}}}),
        _variant("transform", {"scale": {"type": "number"}, "color": nullable_color, "field": {"enum": ["label", "sublabel"]}, "label": nullable_text}),
        _variant("caption", {"text": text}, target=False),
        _variant("pulse_arrow", {"label": nullable_text}),
    ])
    step = _strict_object({
        "t_start": {"type": "number"}, "t_end": {"type": "number"},
        "caption": text, "mode": {"enum": ["simultaneous", "sequential"]},
        "narration_anchor": {"anyOf": [{"type": "string", "pattern": r"^\S+(\s+\S+){0,7}$"}, {"type": "null"}]},
        "actions": {"type": "array", "items": {"anyOf": action_schemas}},
    })
    return {
        "type": "json_schema",
        "json_schema": {
            "name": "semantic_animation_spec", "strict": True,
            "schema": _strict_object({
                "title": text,
                "layout": {"enum": ["horizontal", "vertical", "grid", "graph", "hierarchy", "process", "plot"]},
                "elements": {"type": "array", "items": {"anyOf": element_schemas}},
                "steps": {"type": "array", "items": step},
            }),
        },
    }


def _normalize_semantic_spec(data):
    if not isinstance(data, dict) or not isinstance(data.get("steps"), list):
        return data
    for element in data.get("elements", []):
        if isinstance(element, dict):
            for key in ("label", "sublabel", "x_label", "y_label"):
                if element.get(key) is None:
                    element[key] = ""
            if ("row" in element or "column" in element) and (not isinstance(element.get("row"), int) or not isinstance(element.get("column"), int)):
                element.pop("row", None)
                element.pop("column", None)
    for step in data.get("steps", []):
        for action in step.get("actions", []) if isinstance(step, dict) and isinstance(step.get("actions", []), list) else []:
            if isinstance(action, dict):
                for key in ("label", "text"):
                    if key in action and action[key] is None:
                        action[key] = ""
                if action.get("type") == "transform" and "color" in action and action["color"] is None:
                    action.pop("color")
            if isinstance(action, dict) and isinstance(action.get("target"), list) and len(action["target"]) == 1:
                action["target"] = action["target"][0]
            if isinstance(action, dict) and "targets" in action and "target" not in action and isinstance(action["targets"], list) and len(action["targets"]) == 1:
                action["target"] = action.pop("targets")[0]
    return data

PALETTE = {
    "bg": (15, 23, 42),
    "panel": (22, 33, 56),
    "border": (71, 85, 105),
    "text": (248, 250, 252),
    "muted": (148, 163, 184),
    "dim_fill": (20, 28, 46),
    "dim_text": (100, 116, 139),
    "slate": (51, 65, 85),
    "blue": (37, 99, 235),
    "green": (22, 163, 74),
    "amber": (217, 119, 6),
    "red": (220, 38, 38),
    "purple": (124, 58, 237),
    "cyan": (8, 145, 178),
}
ACCENT_RGB = {
    "slate": (148, 163, 184),
    "blue": (96, 165, 250),
    "green": (74, 222, 128),
    "amber": (251, 191, 36),
    "red": (248, 113, 113),
    "purple": (192, 132, 252),
    "cyan": (34, 211, 238),
}
COLORS = set(PALETTE) - {"bg", "panel", "border", "text", "muted", "dim_fill", "dim_text"}
@lru_cache(maxsize=1)
def _background_base(title, font):
    image = Image.new("RGB", (WIDTH, HEIGHT), PALETTE["bg"])
    draw = ImageDraw.Draw(image)
    draw.rectangle([0, 0, WIDTH, 82], fill=PALETTE["panel"])
    draw.line([(0, 82), (WIDTH, 82)], fill=PALETTE["border"], width=2)
    draw.text((48, 24), _clean_text(title, font)[:64], fill=PALETTE["text"], font=font)
    draw.rounded_rectangle(list(PRESENTER), radius=8, fill=(11, 18, 34), outline=(30, 41, 59), width=1)
    return image


def _background(title, font):
    return _background_base(title, font).copy()


def _make_node_layer(kind, w, h, radius, border_width, fill, outline, text_rgb, label, sublabel, label_font, sub_font, sub_rgb):
    layer = Image.new("RGBA", (max(1, w), max(1, h)), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    if kind == "circle":
        draw.ellipse([0, 0, w - 1, h - 1], fill=fill, outline=outline, width=border_width)
    else:
        draw.rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=fill, outline=outline, width=border_width)
    if sublabel:
        label_font = _fit_text_font(label, w - 16, h // 2, label_font)
        sub_font = _fit_text_font(sublabel, w - 10, max(12, h // 3), sub_font)
        _wrap_center(draw, w // 2, h // 2 - 10, str(label), w - 16, label_font, text_rgb)
        _wrap_center(draw, w // 2, h * 3 // 4 if kind == "circle" else h // 2 + 18, str(sublabel), w - 10, sub_font, sub_rgb)
    else:
        label_font = _fit_text_font(label, w - 14, h - 8, label_font)
        _wrap_center(draw, w // 2, h // 2, str(label), w - 14, label_font, text_rgb)
    return layer


@lru_cache(maxsize=48)
def _cached_node_layer(kind, w, h, radius, border_width, fill, outline, text_rgb, label, sublabel, label_font, sub_font, sub_rgb):
    return _make_node_layer(kind, w, h, radius, border_width, fill, outline, text_rgb, label, sublabel, label_font, sub_font, sub_rgb)


@lru_cache(maxsize=48)
def _font_size(font, size):
    return font if size == font.size else font.font_variant(size=size)


@lru_cache(maxsize=256)
def _fit_text_font(text, max_w, max_h, font):
    variant = getattr(font, "font_variant", None)
    if not variant: return font
    size = getattr(font, "size", 14)
    while size > 8:
        candidate = _font_size(font, size)
        lines = _wrap_lines(_clean_text(text, candidate), max_w, candidate)
        if len(lines) * (_measure_text("Ag", candidate)[1] + 4) <= max_h: return candidate
        size -= 1
    return _font_size(font, max(8, size))


@lru_cache(maxsize=8)
def _cached_table_layer(w, h, rows, font):
    layer = Image.new("RGBA", (w, h), PALETTE["panel"] + (255,))
    draw = ImageDraw.Draw(layer)
    cols = len(rows[0])
    col_w = w // cols
    row_h = h // len(rows)
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            x0, y0, x1, y1 = c * col_w, r * row_h, (c + 1) * col_w, (r + 1) * row_h
            fill = PALETTE["blue"] if r == 0 else PALETTE["panel"]
            draw.rectangle([x0, y0, x1, y1], fill=fill, outline=PALETTE["border"], width=1)
            _wrap_center(draw, (x0 + x1) // 2, (y0 + y1) // 2, str(value), col_w - 8, font, PALETTE["text"])
    return layer


SUBSCRIPT_MAP = str.maketrans("₀₁₂₃₄₅₆₇₈₉⁰¹²³⁴⁵⁶⁷⁸⁹", "01234567890123456789")


def _clean_text(value: Any, font=None) -> str:
    return safe_slide_text(str(value or "").translate(SUBSCRIPT_MAP), font)


@lru_cache(maxsize=1)
def _load_fonts() -> Dict[str, ImageFont.ImageFont]:
    title, body, category, _ = load_slide_fonts()
    return {"title": title, "label": body, "sub": category, "caption": body, "small": category}


def _validate_semantic_spec(data: Any, duration: float) -> Dict[str, Any]:
    if not math.isfinite(duration) or not 1 <= duration <= 90:
        raise ValueError("Duration must be between 1 and 90 seconds")
    if not isinstance(data, dict):
        raise ValueError("Animation spec must be a JSON object")
    if len(json.dumps(data, ensure_ascii=False)) > MAX_BYTES:
        raise ValueError("Animation JSON exceeds size limit")
    title = str(data.get("title", "")).strip()
    if not title or len(title) > MAX_TEXT:
        raise ValueError("Animation spec requires a non-empty title")
    layouts = {"horizontal", "vertical", "grid", "graph", "process", "hierarchy", "plot"}
    if not isinstance(data.get("layout", "graph"), str) or data.get("layout", "graph") not in layouts:
        raise ValueError("Unsupported semantic layout")
    elements = data.get("elements")
    steps = data.get("steps")
    if not isinstance(elements, list) or not 1 <= len(elements) <= MAX_ELEMENTS:
        raise ValueError(f"Expected 1-{MAX_ELEMENTS} elements")
    if not isinstance(steps, list) or not 1 <= len(steps) <= MAX_STEPS:
        raise ValueError(f"Expected 1-{MAX_STEPS} timeline steps")
    steps.sort(key=lambda step: float(step.get("t_start", -1)) if isinstance(step, dict) else -1)

    ids = set()
    by_id = {}
    for elem in elements:
        if not isinstance(elem, dict):
            raise ValueError("Each element must be an object")
        eid = str(elem.get("id", "")).strip()
        kind = str(elem.get("kind", "")).strip().lower()
        if not eid or eid in ids:
            raise ValueError(f"Duplicate or missing element id: {eid!r}")
        if kind not in {"box", "circle", "arrow", "edge", "curve", "path", "axis", "badge", "node", "token", "pointer", "text", "group", "collection", "table"}:
            raise ValueError(f"Unsupported element kind: {kind!r}")
        for key in ("label", "sublabel", "x_label", "y_label"):
            if len(str(elem.get(key, ""))) > MAX_TEXT:
                raise ValueError(f"Element {eid!r} {key} exceeds {MAX_TEXT} characters")
        color = elem.get("color", "slate")
        if not isinstance(color, str) or color not in COLORS:
            raise ValueError(f"Unsupported element color: {color!r}")
        if not isinstance(elem.get("visible", True), bool):
            raise ValueError("Element visibility must be boolean")
        elem["id"], elem["kind"] = eid, kind
        if kind == "table":
            rows = elem.get("rows")
            if not isinstance(rows, list) or not 2 <= len(rows) <= 6 or not all(isinstance(row, list) and row for row in rows) or len({len(row) for row in rows}) != 1 or not 2 <= len(rows[0]) <= 4 or any(len(str(cell)) > MAX_TEXT for row in rows for cell in row):
                raise ValueError("Tables require 2-6 rectangular rows and 2-4 readable columns")
        if kind == "group" and (not isinstance(elem.get("children", []), list) or any(not isinstance(child, str) for child in elem.get("children", []))):
            raise ValueError("Group children must be element IDs")
        ids.add(eid)
        by_id[eid] = elem

    for elem in elements:
        kind = elem["kind"].lower()
        if kind in {"arrow", "edge"}:
            if not all(isinstance(elem.get(k), str) and elem[k] in by_id and by_id[elem[k]]["kind"] not in {"arrow", "edge", "curve", "path", "axis"} for k in ("src", "dst")):
                raise ValueError(f"Arrow {elem['id']!r} references missing src/dst")
        elif kind in {"curve", "path", "axis"}:
            pts = elem.get("points")
            if not isinstance(pts, list) or not 2 <= len(pts) <= 128:
                raise ValueError(f"Curve {elem['id']!r} needs at least 2 [x, y] points")
            for pt in pts:
                if not isinstance(pt, (list, tuple)) or len(pt) != 2:
                    raise ValueError(f"Invalid curve point in {elem['id']!r}")
                x, y = float(pt[0]), float(pt[1])
                if not math.isfinite(x) or not math.isfinite(y) or not 0 <= x <= 100 or not 0 <= y <= 100:
                    raise ValueError(f"Curve point out of range in {elem['id']!r}")

    for elem in elements:
        if elem["kind"] == "group" and any(child not in ids or child == elem["id"] for child in elem.get("children", [])):
            raise ValueError(f"Group {elem['id']!r} references an invalid child")
    group_children = {e["id"]: e.get("children", []) for e in elements if e["kind"] == "group"}
    def visit_group(gid, seen):
        if gid in seen: raise ValueError("Groups cannot contain cycles")
        for child in group_children.get(gid, []):
            if child in group_children: visit_group(child, seen | {gid})
    for gid in group_children: visit_group(gid, set())
    # A synchronized animation may hold its initial state until its first spoken event.
    timeline_end = 0.0

    for idx, step in enumerate(steps):
        if not isinstance(step, dict):
            raise ValueError(f"Step {idx} must be an object")
        anchor = step.get("narration_anchor")
        if anchor is not None and (not isinstance(anchor, str) or len(anchor) > MAX_TEXT or len(anchor.split()) > 8):
            raise ValueError("Narration anchors must be null or short text")
        ts = float(step.get("t_start", -1))
        te = float(step.get("t_end", -1))
        if not math.isfinite(ts) or not math.isfinite(te) or ts < timeline_end or te <= ts or te > duration:
            raise ValueError(f"Invalid step timing [{ts}, {te}] for duration {duration}")
        timeline_end = te
        actions = step.get("actions", [])
        if not isinstance(actions, list) or len(actions) > 24:
            raise ValueError("Each step may contain at most 24 actions")
        mode = step.get("mode", "simultaneous")
        if not isinstance(mode, str) or mode not in {"simultaneous", "sequential"}:
            raise ValueError("Step mode must be simultaneous or sequential")
        # Normalize compact semantic actions into renderer states; no topic-specific behavior.
        for action in actions:
            if not isinstance(action, dict):
                raise ValueError("Each action must be an object")
            op, target = action.get("type"), action.get("target")
            targets = action.get("targets", [target] if target else [])
            if not isinstance(op, str) or op not in {"appear", "disappear", "highlight", "dim", "move", "follow_path", "update_label", "update_curve", "update_table", "change_color", "transform", "caption", "pulse_arrow"}:
                raise ValueError(f"Unsupported action: {op!r}")
            try:
                start, end = float(action.get("start", 0)), float(action.get("end", 1))
            except (TypeError, ValueError):
                raise ValueError("Action start/end must be numeric") from None
            if not math.isfinite(start) or not math.isfinite(end) or not 0 <= start < end <= 1:
                raise ValueError("Action start/end must be normalized to 0..1 with end > start")
            if op != "caption" and (not isinstance(targets, list) or not targets or any(not isinstance(t, str) or t not in ids for t in targets)):
                raise ValueError(f"Action {op!r} references a missing element")
            if op == "pulse_arrow":
                arrow_id = targets[0]
                if len(targets) != 1 or by_id[arrow_id]["kind"] not in {"arrow", "edge"}:
                    raise ValueError("pulse_arrow target must be one edge or arrow")
                step["pulse_arrow"] = {"arrow_id": arrow_id, "label": action.get("label", "")}
                continue
            if op == "move" and (not isinstance(action.get("to"), str) or action["to"] not in by_id or by_id[action["to"]]["kind"] in {"arrow", "edge", "curve", "path", "axis"}):
                raise ValueError("move requires a valid 'to' element")
            path_id = action.get("path")
            if op == "follow_path" and (not isinstance(path_id, str) or path_id not in by_id or by_id[path_id]["kind"] not in {"curve", "path", "axis"}):
                raise ValueError("follow_path requires a curve, path or axis element")
            if op in {"move", "follow_path"} and any(by_id[t]["kind"] in {"arrow", "edge", "curve", "path", "axis"} for t in targets):
                raise ValueError(f"{op} targets must be drawable objects")
            if op == "change_color" and (not isinstance(action.get("color"), str) or action["color"] not in COLORS):
                raise ValueError("change_color requires a supported color")
            if op == "update_curve":
                curve_id = action.get("curve_id", target)
                points = action.get("points")
                if not isinstance(curve_id, str) or curve_id not in by_id or by_id[curve_id]["kind"] not in {"curve", "path", "axis"} or not isinstance(points, list) or len(points) != len(by_id[curve_id].get("points", [])):
                    raise ValueError("update_curve needs a curve ID and matching point count")
                for point in points:
                    try:
                        valid_point = isinstance(point, (list, tuple)) and len(point) == 2 and all(math.isfinite(float(v)) and 0 <= float(v) <= 100 for v in point)
                    except (TypeError, ValueError):
                        valid_point = False
                    if not valid_point:
                        raise ValueError("Curve points must be finite normalized [x, y] pairs")
            if op == "transform" and (not isinstance(action.get("scale", 1), (int, float)) or not 0.25 <= float(action.get("scale", 1)) <= 3):
                raise ValueError("transform scale must be between 0.25 and 3")
            color = action.get("color", "blue" if op == "highlight" else "purple")
            if op in {"highlight", "transform"} and (not isinstance(color, str) or color not in COLORS):
                raise ValueError(f"{op} requires a supported color")
            if op == "update_label" and len(str(action.get("label", ""))) > MAX_TEXT:
                raise ValueError("Updated label is too long")
            if op == "update_label" and action.get("field", "label") not in {"label", "sublabel"}:
                raise ValueError("update_label field must be label or sublabel")
            if op == "transform" and action.get("field", "label") not in {"label", "sublabel"}:
                raise ValueError("transform field must be label or sublabel")
            if op == "update_table":
                table_id = action.get("target")
                rows = action.get("rows")
                old_rows = by_id.get(table_id, {}).get("rows", [])
                if not isinstance(table_id, str) or by_id.get(table_id, {}).get("kind") != "table" or not isinstance(rows, list) or len(rows) != len(old_rows) or any(not isinstance(row, list) or len(row) != len(old_rows[0]) for row in rows) or any(len(str(cell)) > MAX_TEXT for row in rows for cell in row):
                    raise ValueError("update_table requires a table and matching rectangular dimensions")
            if op == "transform" and "label" in action and len(str(action["label"])) > MAX_TEXT:
                raise ValueError("Transformed label is too long")
            if op == "caption" and len(str(action.get("text", ""))) > MAX_TEXT:
                raise ValueError("Caption is too long")
        step["actions"] = [action for action in actions if action.get("type") != "pulse_arrow"]
        ptr = step.get("pointer")
        if isinstance(ptr, dict):
            if "target" in ptr and (not isinstance(ptr["target"], str) or ptr["target"] not in ids):
                raise ValueError(f"Pointer target {ptr['target']!r} not found")
            if "curve_id" in ptr and (not isinstance(ptr["curve_id"], str) or ptr["curve_id"] not in ids or by_id[ptr["curve_id"]]["kind"] not in {"curve", "path", "axis"}):
                raise ValueError(f"Pointer curve_id {ptr['curve_id']!r} not found")
        pulse = step.get("pulse_arrow")
        if isinstance(pulse, dict) and (not isinstance(pulse.get("arrow_id"), str) or pulse["arrow_id"] not in ids or by_id[pulse["arrow_id"]]["kind"] not in {"arrow", "edge"}):
            raise ValueError(f"pulse_arrow {pulse.get('arrow_id')!r} not found")
    return data


def validate_semantic_spec(data: Any, duration: float) -> Dict[str, Any]:
    try:
        _normalize_semantic_spec(data)
        return _validate_semantic_spec(data, duration)
    except SemanticSpecError:
        raise
    except (ValueError, TypeError, KeyError, OverflowError) as exc:
        raise SemanticSpecError(str(exc), "validation") from exc


def generate_semantic_spec(topic: str, narration: str, duration: float, max_tokens: int = 4000, reasoning_effort: str = "low") -> Dict[str, Any]:
    if max_tokens < 4000 or reasoning_effort not in {"low", "medium", "high"}:
        raise ValueError("Animation generation requires at least 4000 tokens and a supported reasoning effort")
    from langchain_core.messages import HumanMessage, SystemMessage
    from functions.script.cerebras_client import strip_markdown_code_fences
    from functions.script.llm_providers import invoke_with_fallback

    prompt = f"""Create a dynamic educational animation timeline JSON for this topic.
Topic: {topic}
Narration: {narration[:2400]}
Duration: {duration:.1f} seconds.

Return only the schema-defined JSON. Use 3-8 elements and 3-5 chronological, non-overlapping steps within {duration:g} seconds. Use unique IDs. Every referenced ID MUST appear in elements. Edge src/dst, action targets and movement destinations must exactly match declared IDs. Declare later-arriving elements initially with visible=false. Edge src/dst must reference drawable IDs, never a curve, path or axis. Use narration_anchor only for an exact short phrase from this narration, otherwise null. Use scalar action targets only. Examples: {{"id":"ab","kind":"edge","src":"a","dst":"b","label":"flow"}}; {{"type":"highlight","target":"a","color":"blue"}}; {{"type":"move","target":"token","to":"node"}}; {{"type":"pulse_arrow","target":"ab","label":"packet"}}.
Use only declared kinds and actions. Tables require 2-6 rectangular rows with 2-4 cells in every row. Curves, paths and axes require 2-128 grounded numeric [x,y] points in 0..100. Never use `point`. Put connected objects in distinct explicit row/column cells or omit both for automatic layout. Keep labels short and put node values in sublabels. Every action target and move/path/curve/table reference must exist. A pulse_arrow target must be exactly one declared edge or arrow. For multi-object movement, prefer grid or process layout and move only elements whose positions change; avoid moving multiple objects into occupied slots. Use sequential mode only when actions occur in order, otherwise simultaneous. Animate changes described by the narration and leave unsupported details out. Never invent IDs, relationships or numerical data."""

    try:
        provider_started = time.perf_counter()
        raw = invoke_with_fallback(
            [
                SystemMessage(content="Return compact valid JSON matching the requested schema. No markdown."),
                HumanMessage(content=prompt),
            ],
            temperature=0.2,
            max_tokens=max_tokens,
            response_format=_semantic_output_schema(),
            reasoning_effort=reasoning_effort,
        )
        provider_seconds = time.perf_counter() - provider_started
    except Exception as exc:
        raise SemanticSpecError(f"Semantic specification provider failed: {type(exc).__name__}: {exc}", "provider") from exc
    cleaned = strip_markdown_code_fences(raw or "")
    try:
        validation_started = time.perf_counter()
        spec = validate_semantic_spec(json.loads(cleaned), duration)
        print(f"[Animation generation] provider_seconds={provider_seconds:.3f} validation_seconds={time.perf_counter() - validation_started:.3f}", file=sys.stderr)
        return spec
    except (json.JSONDecodeError, ValueError, TypeError) as exc:
        stage = getattr(exc, "stage", "validation")
        raise SemanticSpecError(f"Generated animation specification is invalid: {exc}", stage) from exc


def _compute_layout(data: Dict[str, Any]) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, List[Tuple[int, int]]]]:
    elements = data["elements"]
    nodes = [e for e in elements if e["kind"].lower() not in {"arrow", "edge", "curve", "path", "axis"}]
    curves = [e for e in elements if e["kind"].lower() in {"curve", "path", "axis"}]
    positions: Dict[str, Dict[str, Any]] = {}
    curve_screen_pts: Dict[str, List[Tuple[int, int]]] = {}

    left_x, right_x = 48, SAFE_RIGHT
    top_y = 104
    bottom_y = 540 if not curves else 500

    # Reserve left region for curve if both curve and nodes exist
    node_x0 = left_x
    if curves:
        c_box = (left_x, top_y, 520 if nodes else 860, bottom_y)
        all_points = [(float(x), float(y)) for c in curves for x, y in c["points"]]
        all_points.extend((float(x), float(y)) for s in data["steps"] for a in s.get("actions", []) if a.get("type") == "update_curve" for x, y in a.get("points", []))
        xs, ys = [p[0] for p in all_points], [p[1] for p in all_points]
        bounds = (min(xs), max(xs), min(ys), max(ys))
        if bounds[0] == bounds[1]: bounds = (bounds[0] - 1, bounds[1] + 1, bounds[2], bounds[3])
        if bounds[2] == bounds[3]: bounds = (bounds[0], bounds[1], bounds[2] - 1, bounds[3] + 1)
        px0, py0, px1, py1 = c_box[0] + 55, c_box[1] + 24, c_box[2] - 24, c_box[3] - 42
        plot_box = (px0, py0, px1, py1)
        for c in curves:
            pts = [(float(p[0]), float(p[1])) for p in c["points"]]
            curve_screen_pts[c["id"]] = _project_curve(pts, plot_box, bounds)
            positions[c["id"]] = {"cx": (px0 + px1) // 2, "cy": (py0 + py1) // 2, "box": plot_box, "bounds": bounds}
        node_x0 = 550

    if nodes:
        layout = data.get("layout", "graph")
        avail_w = right_x - node_x0
        compact = layout == "horizontal" and all(n["kind"] in {"circle", "token", "pointer"} for n in nodes)
        min_cell = 88 if compact else min(205, max(145, avail_w // 2))
        capacity = max(1, avail_w // min_cell)
        if layout == "grid":
            capacity = min(capacity, math.ceil(math.sqrt(len(nodes))))
        if layout == "vertical":
            capacity = 1
        explicit = any("column" in n for n in nodes)
        cells = {}
        # Assign fully specified cells first, then displace duplicates to the next free cell.
        for n in sorted(nodes, key=lambda n: -int("row" in n and "column" in n)):
            row, col = n.get("row", 0), n.get("column", 0)
            if not all(isinstance(i, int) and 0 <= i < MAX_ELEMENTS for i in (row, col)):
                raise SemanticSpecError("Invalid grid coordinates", "layout")
            row, col = row + col // capacity, col % capacity
            while (row, col) in cells:
                col += 1
                if col == capacity:
                    row, col = row + 1, 0
            cells[row, col] = n
        row_ids = sorted({r for r, c in cells})
        row_step = (bottom_y - top_y) // len(row_ids)
        for index, row in enumerate(row_ids):
            cy = top_y + row_step * index + row_step // 2
            cols = 1 + max(c for r, c in cells if explicit or r == row)
            col_w = avail_w // cols
            for (r, col), n in cells.items():
                if r != row:
                    continue
                cx = node_x0 + col_w * col + col_w // 2
                kind = n["kind"].lower()
                if kind in {"circle", "token", "pointer"}:
                    rad = min(42, (col_w - 18) // 2, (row_step - 14) // 2)
                    positions[n["id"]] = {"cx": cx, "cy": cy, "w": rad * 2, "h": rad * 2, "circle_radius": rad}
                elif kind in {"badge", "text"}:
                    w = min(170, max(86, col_w - 22))
                    h = 60 if n.get("sublabel") else 46
                    positions[n["id"]] = {"cx": cx, "cy": cy, "w": w, "h": h, "corner_radius": 23}
                elif kind == "table":
                    w, h = min(420, max(100, col_w - 64)), min(240, len(n["rows"]) * 34 + 8)
                    positions[n["id"]] = {"cx": cx, "cy": cy, "w": w, "h": h, "corner_radius": 8}
                else:
                    w = min(185, max(82, col_w - 22))
                    h = min(92, max(58, row_step - 38))
                    positions[n["id"]] = {"cx": cx, "cy": cy, "w": w, "h": h, "corner_radius": 12}
    return positions, curve_screen_pts


def _ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def _project_curve(points, box, bounds):
    x0, y0, x1, y1 = box
    xmin, xmax, ymin, ymax = bounds
    return [(max(x0, min(x1, int(x0 + (x - xmin) / max(1e-6, xmax - xmin) * (x1 - x0)))),
             max(y0, min(y1, int(y1 - (y - ymin) / max(1e-6, ymax - ymin) * (y1 - y0))))) for x, y in points]


def _blend(start, end, amount):
    amount = max(0.0, min(1.0, amount))
    return tuple(round(a + (b - a) * amount) for a, b in zip(start, end))


def _action_window(step, index):
    action = step["actions"][index]
    if "start" in action or "end" in action:
        return float(action.get("start", 0)), float(action.get("end", 1))
    if step.get("mode") == "sequential":
        count = len(step["actions"])
        return index / count, (index + 1) / count
    return 0.0, 1.0


def _movement(eid, dest, positions, state):
    start, target = state["positions"][eid], state["positions"][dest]
    obstacles = tuple((x, y, positions[k]["w"], positions[k]["h"])
                      for k, (x, y) in state["positions"].items()
                      if k != eid and "w" in positions[k] and (k == dest or state["visible"].get(k, True)))
    source, goal = positions[eid], positions[dest]
    return _choose_move(start, target, source["w"], source["h"], goal["w"], goal["h"], obstacles)


@lru_cache(maxsize=128)
def _choose_move(start, target, w, h, tw, th, obstacles):
    sides = [(0, -(th+h)/2-12), (0, (th+h)/2+12), (-(tw+w)/2-12, 0), ((tw+w)/2+12, 0)]
    sides.sort(key=lambda d: math.dist(start, (target[0]+d[0], target[1]+d[1])))
    nearest = None
    for factor in (1, 1.5, 2):
        for ox, oy in sides:
            x, y = round(target[0]+factor*ox), round(target[1]+factor*oy)
            if not (48+w/2 <= x <= SAFE_RIGHT-w/2 and 100+h/2 <= y <= 550-h/2):
                continue
            if any(abs(x-a) < (w+c)/2+8 and abs(y-b) < (h+d)/2+8 for a,b,c,d in obstacles):
                continue
            nearest = nearest or (x,y)
            path = _route_move(start, (x,y), w, h, obstacles)
            if path:
                return (x,y), path
    if nearest:
        return nearest, ()  # Discrete transfer when the endpoints fit but the travel corridor does not.
    raise SemanticSpecError("No safe destination slot for move", "layout")


@lru_cache(maxsize=512)
def _route_move(start, end, w, h, obstacles):
    def clear(path):
        for a, b in zip(path, path[1:]):
            steps = max(1, int(math.dist(a, b) / 8))
            for i in range(steps + 1):
                x, y = a[0] + (b[0] - a[0]) * i / steps, a[1] + (b[1] - a[1]) * i / steps
                if x - w / 2 < 48 or x + w / 2 > SAFE_RIGHT or y - h / 2 < 100 or y + h / 2 > 550:
                    return False
                if any(abs(x - ox) < (w + ow) / 2 + 8 and abs(y - oy) < (h + oh) / 2 + 8 for ox, oy, ow, oh in obstacles):
                    return False
        return True
    direct = [start, end]
    if clear(direct): return tuple(direct)
    routes = []
    for ox, oy, ow, oh in obstacles:
        for y in (oy - oh / 2 - h / 2 - 12, oy + oh / 2 + h / 2 + 12):
            route = [start, (start[0], round(y)), (end[0], round(y)), end]
            if clear(route): routes.append(route)
        for x in (ox - ow / 2 - w / 2 - 12, ox + ow / 2 + w / 2 + 12):
            route = [start, (round(x), start[1]), (round(x), end[1]), end]
            if clear(route): routes.append(route)
    if not routes: return ()
    return tuple(min(routes, key=lambda route: sum(math.dist(a, b) for a, b in zip(route, route[1:]))))


def _point_on_path(path, progress):
    lengths = [math.dist(a, b) for a, b in zip(path, path[1:])]
    total = sum(lengths) or 1
    remaining = total * max(0, min(1, progress))
    for (x0, y0), (x1, y1), length in zip(path, path[1:], lengths):
        if remaining <= length:
            t = remaining / (length or 1)
            return round(x0 + (x1 - x0) * t), round(y0 + (y1 - y0) * t)
        remaining -= length
    return path[-1]


def _snapshot_state(state):
    return {k: set(v) if isinstance(v, set) else dict(v) if isinstance(v, dict) else v for k, v in state.items()}


def _state_signature(value):
    if isinstance(value, dict): return tuple((k, _state_signature(v)) for k, v in sorted(value.items()))
    if isinstance(value, (list, tuple)): return tuple(_state_signature(v) for v in value)
    if isinstance(value, set): return tuple(sorted(value))
    return value


def _expand_group_targets(targets, by_id):
    expanded = []
    def add(eid):
        if eid not in expanded:
            expanded.append(eid)
            for child in by_id[eid].get("children", []) if by_id[eid].get("kind") == "group" else []: add(child)
    for target in targets: add(target)
    return expanded


def _set_label(labels, eid, field, value):
    current = labels.get(eid, {})
    current = dict(current) if isinstance(current, dict) else {"label": current}
    current[field] = value
    labels[eid] = current


def _initial_state(data, steps, positions, curve_pts):
    state = {"visible": {}, "colors": {}, "labels": {}, "positions": {}, "scales": {},
             "opacity": {}, "curve_data": {}, "highlights": {}, "dim": set(), "table_data": {}}
    for elem in data["elements"]:
        eid = elem["id"]
        first_appear = next((a["type"] for st in steps for a in st.get("actions", []) if a["type"] in {"appear", "disappear"} and eid in a.get("targets", [a.get("target")])), None) == "appear"
        state["visible"][eid] = elem.get("visible", True) and not first_appear
        state["colors"][eid] = elem.get("color", "slate")
        state["opacity"][eid] = 1.0 if state["visible"][eid] else 0.0
        state["scales"][eid] = 1.0
        if eid in positions and "cx" in positions[eid]:
            state["positions"][eid] = (positions[eid]["cx"], positions[eid]["cy"])
        if elem["kind"] in {"curve", "path", "axis"}:
            state["curve_data"][eid] = [tuple(p) for p in elem["points"]]
        if elem["kind"] == "table": state["table_data"][eid] = elem["rows"]
    state["dim"] = set()
    return state


def _finish_step_state(state, step, data, positions):
    state["labels"].update(step.get("update_labels", {}))
    state["visible"].update(step.get("visible", {}))
    state["colors"].update(step.get("colors", {}))
    for eid, visible in step.get("visible", {}).items():
        state["opacity"][eid] = 1.0 if visible else 0.0
    by_id = {e["id"]: e for e in data["elements"]}
    for action in step.get("actions", []):
        targets = action.get("targets", [action["target"]] if action.get("target") else [])
        op = action["type"]
        if op == "transform": targets = _expand_group_targets(targets, by_id)
        if op in {"appear", "disappear"}:
            visible = op == "appear"
            for eid in targets:
                state["visible"][eid] = visible
                state["opacity"][eid] = float(visible)
        elif op in {"highlight", "change_color"}:
            color = action.get("color", "blue")
            for eid in targets:
                state["colors"][eid] = color
                state["dim"].discard(eid)
        elif op == "dim":
            state["dim"].update(targets)
        elif op == "update_label":
            eid = targets[0]
            field = action.get("field", "sublabel" if by_id[eid].get("sublabel") else "label")
            _set_label(state["labels"], eid, field, action.get("label", ""))
        elif op == "update_table":
            state["table_data"][targets[0]] = action["rows"]
        elif op == "move":
            dest = action["to"]
            for eid in targets:
                if eid in positions and dest in positions:
                    state["positions"][eid], _ = _movement(eid, dest, positions, state)
        elif op == "follow_path":
            cid = action["path"]
            path = _project_curve(state["curve_data"][cid], positions[cid]["box"], positions[cid]["bounds"])
            for eid in targets:
                state["positions"][eid] = path[-1]
        elif op == "update_curve":
            curve_id = action.get("curve_id", action.get("target"))
            state["curve_data"][curve_id] = [tuple(p) for p in action["points"]]
        elif op == "transform":
            for eid in targets:
                state["scales"][eid] = float(action.get("scale", state["scales"].get(eid, 1.0)))
                if "color" in action:
                    state["colors"][eid] = action["color"]
                if "label" in action:
                    field = action.get("field", "sublabel" if by_id[eid].get("sublabel") else "label")
                    _set_label(state["labels"], eid, field, action["label"])


def _frame_state(step, before, data, positions, frac):
    state = _snapshot_state(before)
    labels = dict(state["labels"])
    labels.update(step.get("update_labels", {}))
    state["labels"] = labels
    state["visible"].update(step.get("visible", {}))
    state["colors"].update(step.get("colors", {}))
    for eid, visible in step.get("visible", {}).items():
        state["opacity"][eid] = float(visible)
    state["highlights"] = {}
    state["dim"] = set(before.get("dim", set())) | set(step.get("dim", []))
    state["rgb"] = {}
    state["caption"] = step.get("caption", "")
    by_id = {e["id"]: e for e in data["elements"]}
    for i, action in enumerate(step.get("actions", [])):
        start, end = _action_window(step, i)
        p = _ease((frac - start) / max(1e-6, end - start))
        op = action["type"]
        targets = action.get("targets", [action["target"]] if action.get("target") else [])
        if action["type"] == "transform": targets = _expand_group_targets(targets, by_id)
        if op in {"appear", "disappear"}:
            for eid in targets:
                start_opacity = before["opacity"].get(eid, 1.0)
                opacity = _blend((round(start_opacity * 255),) * 3, (255 if op == "appear" else 0,) * 3, p)[0] / 255
                state["opacity"][eid] = opacity
                state["visible"][eid] = opacity > 0.01
        elif op in {"highlight", "change_color", "dim"}:
            color = action.get("color", "blue")
            if op == "dim":
                if p >= 1: state["dim"].update(targets)
                else: state["dim"].difference_update(targets)
            else:
                state["dim"].difference_update(targets)
            for eid in targets:
                old = PALETTE.get(before["colors"].get(eid, by_id[eid].get("color", "slate")), PALETTE["slate"])
                state["rgb"][eid] = _blend(old, PALETTE["dim_fill"] if op == "dim" else PALETTE[color], p)
                if op == "highlight":
                    state["highlights"][eid] = color
        elif op == "update_label":
            eid = targets[0]
            field = action.get("field", "sublabel" if by_id[eid].get("sublabel") else "label")
            previous = before["labels"].get(eid, {})
            if not isinstance(previous, dict): previous = {field: previous}
            old = str(previous.get(field, by_id[eid].get(field, "")))
            new = str(action.get("label", ""))
            try:
                value = float(old) + (float(new) - float(old)) * p
                value = str(int(value)) if value.is_integer() else f"{value:.2f}".rstrip("0").rstrip(".")
            except (ValueError, TypeError, OverflowError):
                value = old if p < 0.5 else new
            _set_label(state["labels"], eid, field, value)
        elif op == "update_table":
            table_id = targets[0]
            state["table_data"][table_id] = before["table_data"][table_id] if p < 0.5 else action["rows"]
        elif op == "move":
            for eid in targets:
                if p <= 0:
                    continue
                dest, path = _movement(eid, action["to"], positions, state)
                if path:
                    state["positions"][eid] = _point_on_path(path, p)
                else:
                    if p >= 0.5:
                        state["positions"][eid] = dest
                    state["opacity"][eid] *= abs(2*p-1)
        elif op == "follow_path":
            curve_id = action["path"]
            path = _project_curve(state["curve_data"][curve_id], positions[curve_id]["box"], positions[curve_id]["bounds"])
            path_pos = p * (len(path) - 1)
            segment = min(len(path) - 2, int(path_pos))
            local = path_pos - segment
            point = (round(path[segment][0] + (path[segment + 1][0] - path[segment][0]) * local), round(path[segment][1] + (path[segment + 1][1] - path[segment][1]) * local))
            for eid in targets:
                state["positions"][eid] = point
        elif op == "update_curve":
            cid = action.get("curve_id", action.get("target"))
            initial = before["curve_data"][cid]
            points = [tuple(a + (float(b) - a) * p for a, b in zip(old, new)) for old, new in zip(initial, action["points"])]
            state["curve_data"][cid] = points
        elif op == "transform":
            scale_to = float(action.get("scale", 1.0))
            for eid in targets:
                initial_scale = before["scales"].get(eid, 1.0)
                state["scales"][eid] = initial_scale + (scale_to - initial_scale) * p
                if "color" in action:
                    old = PALETTE[before["colors"].get(eid, by_id[eid].get("color", "slate"))]
                    state["rgb"][eid] = _blend(old, PALETTE[action["color"]], p)
                    state["highlights"][eid] = action["color"]
                if "label" in action:
                    field = action.get("field", "sublabel" if by_id[eid].get("sublabel") else "label")
                    old = str(before["labels"].get(eid, {}).get(field, by_id[eid].get(field, "")))
                    new = str(action["label"])
                    try:
                        number = float(old) + (float(new) - float(old)) * p
                        value = str(int(number)) if number.is_integer() else f"{number:.2f}".rstrip("0").rstrip(".")
                    except (ValueError, TypeError, OverflowError):
                        value = old if p < 0.5 else new
                    _set_label(state["labels"], eid, field, value)
        elif op == "caption":
            state["caption"] = action.get("text", state["caption"]) if p >= 0.5 else step.get("caption", "")
    state["curve_pts"] = {cid: _project_curve(points, positions[cid]["box"], positions[cid]["bounds"]) for cid, points in state["curve_data"].items()}
    return state


def _scaled_positions(positions, state):
    result = {}
    for eid, original in positions.items():
        pos = dict(original)
        if "cx" in pos:
            pos["cx"], pos["cy"] = state["positions"].get(eid, (pos["cx"], pos["cy"]))
            scale = state["scales"].get(eid, 1.0)
            if "w" in pos:
                pos["w"] = min(round(pos["w"] * scale), max(1, 2 * min(pos["cx"] - 48, SAFE_RIGHT - pos["cx"])))
                pos["h"] = min(round(pos["h"] * scale), max(1, 2 * min(pos["cy"] - 100, 550 - pos["cy"])))
                if "circle_radius" in pos:
                    pos["circle_radius"] = min(pos["w"], pos["h"]) // 2
                else:
                    pos["corner_radius"] = min(pos.get("corner_radius", 12) * scale, pos["w"] // 2, pos["h"] // 2)
        result[eid] = pos
    for eid, pos in result.items():
        if "w" not in pos or state["scales"].get(eid, 1.0) <= 1: continue
        original = positions[eid]
        for other_id, other in result.items():
            if other_id == eid or "w" not in other: continue
            if abs(pos["cx"] - other["cx"]) * 2 < pos["w"] + other["w"] and abs(pos["cy"] - other["cy"]) * 2 < pos["h"] + other["h"]:
                pos["w"], pos["h"] = original["w"], original["h"]
                pos["corner_radius"] = original.get("corner_radius", 12)
                if "circle_radius" in pos: pos["circle_radius"] = original["circle_radius"]
                break
    return result


def _draw_arrow(draw: ImageDraw.ImageDraw, p0: Tuple[int, int], p1: Tuple[int, int], color: Tuple[int, int, int], width: int, curve_offset: int = 0, label: str = "", font=None, source=None, target=None, obstacles=()) -> Tuple[Tuple[int, int], Optional[Tuple[int, int]], Tuple[int, int]]:
    geometry = _connector_geometry(p0, p1, _shape_key(source), _shape_key(target), curve_offset, tuple(sorted(_obstacle_key(p) for p in obstacles if "w" in p)))
    if geometry is None:
        return p0, None, p1
    path, start, center, end, head = geometry
    draw.line(path, fill=color, width=width)
    draw.polygon([end, head[0], head[1]], fill=color)
    if label and font:
        clean = _clean_text(label, font)[:24]
        tw, th = _measure_text(clean, font)
        pad = 6
        draw.rounded_rectangle([center[0] - tw // 2 - pad, center[1] - th // 2 - 4, center[0] + tw // 2 + pad, center[1] + th // 2 + 4], radius=6, fill=PALETTE["bg"], outline=color, width=1)
        draw.text((center[0] - tw // 2, center[1] - th // 2 - 1), clean, fill=PALETTE["text"], font=font)
    return start, center, end


def _shape_key(pos):
    return () if not pos else (pos.get("cx", 0), pos.get("cy", 0), pos.get("w", 0), pos.get("h", 0), pos.get("circle_radius", 0))


def _obstacle_key(pos):
    return (pos["cx"], pos["cy"], pos["w"], pos["h"])


@lru_cache(maxsize=2048)
def _connector_geometry(p0, p1, source, target, curve_offset, obstacles):
    x0, y0 = p0
    x1, y1 = p1
    dx, dy = x1 - x0, y1 - y0
    dist = math.hypot(dx, dy) or 1.0
    ux, uy = dx / dist, dy / dist
    nx, ny = -uy, ux
    def boundary(pos):
        if not pos:
            return 36
        if pos[4]:
            return pos[4]
        return min(pos[2] / (2 * abs(ux)) if ux else 10**6, pos[3] / (2 * abs(uy)) if uy else 10**6)
    start = (int(x0 + ux * (boundary(source) + 4) + nx * curve_offset), int(y0 + uy * (boundary(source) + 4) + ny * curve_offset))
    end = (int(x1 - ux * (boundary(target) + 8) + nx * curve_offset), int(y1 - uy * (boundary(target) + 8) + ny * curve_offset))
    path = [start, end]
    boxes = [(cx - w // 2 - 8, cy - h // 2 - 8, cx + w // 2 + 8, cy + h // 2 + 8) for cx, cy, w, h in obstacles]

    def clear(route):
        for a, b in zip(route, route[1:]):
            count = max(1, int(math.dist(a, b) / 8))
            for i in range(1, count):
                x, y = a[0] + (b[0] - a[0]) * i / count, a[1] + (b[1] - a[1]) * i / count
                if any(l < x < r and t < y < bot for l, t, r, bot in boxes):
                    return False
        return True

    if boxes and not clear(path):
        # shortcut: axis-aligned channels only; use a graph router if dense scenes still block links.
        routes = []
        for l, t, r, bot in boxes:
            for y in (t - 10, bot + 10):
                route = [start, (start[0], y), (end[0], y), end]
                if 100 <= y <= 550 and clear(route):
                    routes.append(route)
            for x in (l - 10, r + 10):
                route = [start, (x, start[1]), (x, end[1]), end]
                if 48 <= x <= SAFE_RIGHT and clear(route):
                    routes.append(route)
        if routes:
            path = min(routes, key=lambda route: sum(math.dist(a, b) for a, b in zip(route, route[1:])))
        else:
            return None
    # Arrowhead
    sx, sy = path[-2]
    ex, ey = path[-1]
    dx, dy = ex - sx, ey - sy
    dist = math.hypot(dx, dy) or 1.0
    ux, uy = dx / dist, dy / dist
    nx, ny = -uy, ux
    ah = 11
    ax1 = int(ex - ux * ah + nx * (ah * 0.55))
    ay1 = int(ey - uy * ah + ny * (ah * 0.55))
    ax2 = int(ex - ux * ah - nx * (ah * 0.55))
    ay2 = int(ey - uy * ah - ny * (ah * 0.55))
    head = ((ax1, ay1), (ax2, ay2))
    label_segment = max(zip(path, path[1:]), key=lambda pair: math.dist(*pair))
    (lx, ly), (rx, ry) = label_segment
    mx, my = (lx + rx) // 2, (ly + ry) // 2
    return path, (sx, sy), (mx, my), (ex, ey), head


@lru_cache(maxsize=4096)
def _measure_text(text, font):
    bbox = font.getbbox(text)
    return bbox[2] - bbox[0], bbox[3] - bbox[1]


def _wrap_center(draw: ImageDraw.ImageDraw, cx: int, cy: int, text: str, max_w: int, font, fill) -> None:
    clean = _clean_text(text, font)
    if not clean:
        return
    lines = _wrap_lines(clean, max_w, font)
    line_h = _measure_text("Ag", font)[1] + 4
    y = cy - (len(lines) * line_h) // 2
    for line in lines:
        bw, _ = _measure_text(line, font)
        draw.text((cx - bw // 2, y), line, fill=fill, font=font)
        y += line_h


@lru_cache(maxsize=4096)
def _wrap_lines(clean, max_w, font):
    words = clean.split()
    lines, cur = [], []
    for w in words:
        if _measure_text(w, font)[0] > max_w:
            if cur:
                lines.append(" ".join(cur)); cur = []
            chunk = ""
            for char in w:
                if chunk and _measure_text(chunk + char, font)[0] > max_w:
                    lines.append(chunk); chunk = char
                else:
                    chunk += char
            if chunk:
                cur = [chunk]
            continue
        cand = " ".join([*cur, w])
        bw = _measure_text(cand, font)[0]
        if bw <= max_w or not cur:
            cur.append(w)
        else:
            lines.append(" ".join(cur))
            cur = [w]
    if cur:
        lines.append(" ".join(cur))
    return tuple(lines[:3])


def _pointer_xy(ptr_spec: Optional[Dict[str, Any]], positions: Dict[str, Dict[str, Any]], curve_pts: Dict[str, List[Tuple[int, int]]]) -> Optional[Tuple[int, int, str]]:
    if not isinstance(ptr_spec, dict):
        return None
    label = str(ptr_spec.get("label", "") or "")
    if "target" in ptr_spec and ptr_spec["target"] in positions:
        pos = positions[ptr_spec["target"]]
        return (pos["cx"], pos["cy"] - pos.get("h", 60) // 2 - 20, label)
    if "curve_id" in ptr_spec and ptr_spec["curve_id"] in curve_pts:
        pts = curve_pts[ptr_spec["curve_id"]]
        idx = max(0, min(len(pts) - 1, int(ptr_spec.get("point_index", 0) or 0)))
        return (pts[idx][0], pts[idx][1], label)
    return None


def _render_step_base(
    data: Dict[str, Any],
    step: Dict[str, Any],
    label_overrides: Dict[str, Any],
    positions: Dict[str, Dict[str, Any]],
    curve_pts: Dict[str, List[Tuple[int, int]]],
    fonts: Dict[str, ImageFont.ImageFont],
    visual_state: Optional[Dict[str, Any]] = None,
) -> Tuple[Image.Image, Dict[str, Tuple[Tuple[int, int], Tuple[int, int]]]]:
    visual_state = visual_state or {}
    curve_pts = visual_state.get("curve_pts", curve_pts)
    visible = visual_state.get("visible", step.get("visible", {}))
    colors = visual_state.get("colors", step.get("colors", {}))
    opacities = visual_state.get("opacity", {})
    rgb_overrides = visual_state.get("rgb", {})
    img = _background(data["title"], fonts["title"])
    draw = ImageDraw.Draw(img)

    highlights = dict(visual_state.get("highlights", {}))
    for h in step.get("highlight") or []:
        if isinstance(h, dict) and "id" in h:
            highlights[h["id"]] = h.get("color", "blue")
        elif isinstance(h, str):
            highlights[h] = "blue"
    dimmed = set(step.get("dim") or []) | set(visual_state.get("dim", set()))
    pulse = step.get("pulse_arrow") or {}
    active_arrow_id = pulse.get("arrow_id") if isinstance(pulse, dict) else None

    # 1. Curves share one chart region and axis set.
    visible_curves = [e for e in data["elements"] if e["kind"].lower() in {"curve", "path", "axis"} and visible.get(e["id"], True)]
    if visible_curves:
        px0, py0, px1, py1 = positions[visible_curves[0]["id"]]["box"]
        draw.rounded_rectangle([px0 - 44, py0 - 16, px1 + 16, py1 + 36], radius=12, fill=PALETTE["panel"], outline=PALETTE["border"], width=1)
        draw.line([(px0, py0), (px0, py1), (px1, py1)], fill=PALETTE["muted"], width=2)
        xl = _clean_text(visible_curves[0].get("x_label", "X"), fonts["small"])[:20]
        yl = _clean_text(visible_curves[0].get("y_label", "Y"), fonts["small"])[:16]
        draw.text(((px0 + px1) // 2 - 20, py1 + 10), xl, fill=PALETTE["muted"], font=fonts["small"])
        draw.text((px0 - 40, py0 - 10), yl, fill=PALETTE["muted"], font=fonts["small"])
    for elem in data["elements"]:
        if elem["kind"].lower() not in {"curve", "path", "axis"} or not visible.get(elem["id"], True):
            continue
        cid = elem["id"]
        opacity = opacities.get(cid, 1.0)
        px0, py0, px1, py1 = positions[cid]["box"]
        pts = curve_pts[cid]
        curve_color = _blend(PALETTE["bg"], rgb_overrides.get(cid, ACCENT_RGB.get(highlights.get(cid, colors.get(cid, elem.get("color", "cyan"))), ACCENT_RGB["cyan"])), opacity)
        draw.line(pts, fill=curve_color, width=4)
        for px, py in pts:
            draw.ellipse([px - 4, py - 4, px + 4, py + 4], fill=ACCENT_RGB["blue"])

    # 2. Arrows (space parallel or bidirectional edges cleanly along normal)
    arrows = [e for e in data["elements"] if e["kind"].lower() in {"arrow", "edge"} and visible.get(e["id"], True) and visible.get(e["src"], True) and visible.get(e["dst"], True)]
    pair_totals: Dict[Tuple[str, str], int] = {}
    for arr in arrows:
        key = tuple(sorted((arr["src"], arr["dst"])))
        pair_totals[key] = pair_totals.get(key, 0) + 1
    pair_seen: Dict[Tuple[str, str], int] = {}
    arrow_endpoints: Dict[str, Tuple[Tuple[int, int], Tuple[int, int]]] = {}
    for arr in arrows:
        s, d = arr["src"], arr["dst"]
        key = tuple(sorted((s, d)))
        seen = pair_seen.get(key, 0)
        pair_seen[key] = seen + 1
        total_pair = pair_totals[key]
        # Positive normal flips when direction reverses so label/offset stay separated
        sign = 1 if s <= d else -1
        offset = 0 if total_pair == 1 else int((seen - (total_pair - 1) / 2.0) * 44) * sign
        p0 = (positions[s]["cx"], positions[s]["cy"])
        p1 = (positions[d]["cx"], positions[d]["cy"])
        hl_col = highlights.get(arr["id"])
        is_active = arr["id"] == active_arrow_id or hl_col is not None
        col = ACCENT_RGB.get(hl_col or "amber", ACCENT_RGB["amber"]) if is_active else (PALETTE["dim_text"] if arr["id"] in dimmed else PALETTE["muted"])
        opacity = min(opacities.get(arr["id"], 1.0), opacities.get(s, 1.0), opacities.get(d, 1.0))
        col = _blend(PALETTE["bg"], rgb_overrides.get(arr["id"], col), opacity)
        lbl = label_overrides.get(arr["id"], arr.get("label", ""))
        if isinstance(lbl, dict):
            lbl = lbl.get("label", "")
        obstacles = [pos for eid, pos in positions.items() if eid not in {s, d}]
        s_pt, label_pt, e_pt = _draw_arrow(draw, p0, p1, col, width=4 if is_active else 2, curve_offset=offset, label=str(lbl or ""), font=fonts["small"], source=positions[s], target=positions[d], obstacles=obstacles)
        if label_pt is None:
            continue
        arrow_endpoints[arr["id"]] = (s_pt, e_pt)

    # 3. Nodes (box / circle / badge)
    for elem in data["elements"]:
        kind = elem["kind"].lower()
        if kind in {"token", "pointer"}:
            kind = "circle"
        if kind not in {"box", "circle", "badge", "node", "text", "group", "collection", "table"} or not visible.get(elem["id"], True):
            continue
        eid = elem["id"]
        pos = positions[eid]
        opacity = opacities.get(eid, 1.0)
        cx, cy, w, h = pos["cx"], pos["cy"], pos["w"], pos["h"]
        if kind == "table":
            rows = tuple(tuple(str(v) for v in row) for row in visual_state.get("table_data", {}).get(eid, elem["rows"]))
            layer = _cached_table_layer(w, h, rows, fonts["small"])
            if eid in highlights or eid in colors and colors[eid] != "slate":
                layer = layer.copy()
                color = highlights.get(eid, colors.get(eid))
                ImageDraw.Draw(layer).rectangle((0, 0, w-1, h-1), outline=ACCENT_RGB[color], width=4)
            if opacity < 1:
                layer = layer.copy()
                layer.putalpha(layer.getchannel("A").point(lambda alpha: round(alpha * opacity)))
            img.paste(layer, (cx - w // 2, cy - h // 2), layer)
            continue
        r = pos.get("circle_radius", pos.get("corner_radius", 12))
        hl = highlights.get(eid)
        base_col = colors.get(eid, elem.get("color", "slate"))
        if eid in dimmed:
            fill_rgb = PALETTE["dim_fill"]
            outline_rgb = PALETTE["dim_text"]
            text_rgb = PALETTE["dim_text"]
            bw = 1
        elif hl:
            fill_rgb = rgb_overrides.get(eid, PALETTE.get(hl, PALETTE["blue"]))
            outline_rgb = ACCENT_RGB.get(hl, ACCENT_RGB["blue"])
            text_rgb = PALETTE["text"]
            bw = 3
        else:
            fill_rgb = PALETTE.get(base_col, PALETTE["slate"])
            outline_rgb = ACCENT_RGB.get(base_col, PALETTE["border"])
            text_rgb = PALETTE["text"]
            bw = 2
        if eid in dimmed: fill_rgb = rgb_overrides.get(eid, fill_rgb)
        fill_rgb = _blend(PALETTE["bg"], fill_rgb, opacity)
        outline_rgb = _blend(PALETTE["bg"], outline_rgb, opacity)
        text_rgb = _blend(PALETTE["bg"], text_rgb, opacity)

        override = visual_state.get("labels", label_overrides).get(eid)
        label_txt = elem.get("label", "")
        sub_txt = elem.get("sublabel", "")
        if isinstance(override, dict):
            label_txt = override.get("label", label_txt)
            sub_txt = override.get("sublabel", sub_txt)
        elif override is not None:
            if sub_txt:
                sub_txt = str(override)
            else:
                label_txt = str(override)

        layer_args = (kind, w, h, r, bw, fill_rgb, outline_rgb, text_rgb, str(label_txt), str(sub_txt), fonts["label"], fonts["sub"], PALETTE["muted"] if eid not in dimmed else PALETTE["dim_text"])
        changing = eid in rgb_overrides or opacity < 0.999 or eid in visual_state.get("labels", {}) or visual_state.get("scales", {}).get(eid, 1.0) != 1.0
        layer = _make_node_layer(*layer_args) if changing else _cached_node_layer(*layer_args)
        img.paste(layer, (cx - w // 2, cy - h // 2), layer)

    # 4. Caption card (bottom-left safe region)
    cap = _clean_text(visual_state.get("caption", step.get("caption", "")), fonts["caption"])
    draw.rounded_rectangle([48, 566, SAFE_RIGHT, 686], radius=12, fill=PALETTE["panel"], outline=PALETTE["border"], width=1)
    _wrap_center(draw, (48 + SAFE_RIGHT) // 2, 622, cap, SAFE_RIGHT - 88, fonts["caption"], PALETTE["text"])
    return img, arrow_endpoints


def render_semantic_animation(data: Dict[str, Any], output_path: str, duration: float) -> float:
    start = time.perf_counter()
    validate_semantic_spec(data, duration)
    fonts = _load_fonts()
    positions, curve_pts = _compute_layout(data)
    steps = sorted(data["steps"], key=lambda s: float(s["t_start"]))
    total_frames = max(1, math.ceil(duration * FPS - 1e-9))

    output = Path(output_path).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    command = [
        "ffmpeg", "-y", "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size",
        f"{WIDTH}x{HEIGHT}", "-framerate", str(FPS), "-i", "-", "-an", "-c:v", "libx264",
        "-pix_fmt", "yuv420p", "-t", f"{total_frames / FPS:.3f}", "-loglevel", "error", str(output),
    ]


    # Keep compact timeline snapshots; only the active frame state is rendered.
    step_states = []
    timeline_state = _initial_state(data, steps, positions, curve_pts)
    prev_ptr = None
    for s in steps:
        before = _snapshot_state(timeline_state)
        cur_ptr = _pointer_xy(s.get("pointer"), positions, curve_pts)
        pointer_from = (s.get("pointer") or {}).get("from")
        frame_start = _pointer_xy({"target": pointer_from}, positions, curve_pts) if pointer_from else prev_ptr
        step_states.append((s, before, frame_start, cur_ptr))
        _finish_step_state(timeline_state, s, data, positions)
        if cur_ptr is not None:
            prev_ptr = cur_ptr

    render_deadline = time.monotonic() + min(120, max(45, duration + 15))
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        last_signature, last_frame_bytes = None, None
        for frame_idx in range(total_frames):
            if time.monotonic() > render_deadline:
                raise TimeoutError("Animation rendering exceeded its bounded deadline")
            t_sec = frame_idx / FPS
            chosen = step_states[0]
            chosen_index = 0
            for i, st in enumerate(step_states):
                if t_sec >= float(st[0]["t_start"]):
                    chosen = st
                    chosen_index = i
            s, before, p_prev, p_cur = chosen
            span = max(1e-6, float(s["t_end"]) - float(s["t_start"]))
            frac = _ease((t_sec - float(s["t_start"])) / span)
            before_first_event = t_sec < float(step_states[0][0]["t_start"])

            visual_state = _frame_state(s, before, data, positions, frac)
            if before_first_event:
                visual_state["caption"] = ""
                p_cur = None
            frame_positions = _scaled_positions(positions, visual_state)
            pointer_spec = s.get("pointer") or {}
            pointer_path = visual_state["curve_pts"].get(pointer_spec.get("curve_id"))
            pointer_pos = frac if s.get("pointer") and not before_first_event else None
            pulse_pos = frac if s.get("pulse_arrow") and not before_first_event else None
            signature = (_state_signature(visual_state), tuple((k, v.get("cx"), v.get("cy"), v.get("w"), v.get("h")) for k, v in sorted(frame_positions.items())), chosen_index, pointer_pos, pulse_pos)
            if signature == last_signature:
                process.stdin.write(last_frame_bytes)
                continue
            frame, arrow_eps = _render_step_base(data, s, visual_state["labels"], frame_positions, visual_state["curve_pts"], fonts, visual_state)
            draw = ImageDraw.Draw(frame)

            # Animated pointer tween
            if p_cur is not None:
                px = p_cur[0] if p_prev is None else int(p_prev[0] + (p_cur[0] - p_prev[0]) * frac)
                py = p_cur[1] if p_prev is None else int(p_prev[1] + (p_cur[1] - p_prev[1]) * frac)
                path = pointer_path
                if path and len(path) > 1:
                    path_pos = frac * (len(path) - 1)
                    segment = min(len(path) - 2, int(path_pos))
                    local = path_pos - segment
                    px = int(path[segment][0] + (path[segment + 1][0] - path[segment][0]) * local)
                    py = int(path[segment][1] + (path[segment + 1][1] - path[segment][1]) * local)
                draw.ellipse([px - 10, py - 10, px + 10, py + 10], fill=ACCENT_RGB["amber"], outline=PALETTE["text"], width=2)
                if p_cur[2]:
                    lbl = _clean_text(p_cur[2], fonts["small"])[:16]
                    bw = draw.textbbox((0, 0), lbl, font=fonts["small"])[2]
                    draw.rounded_rectangle([px - bw // 2 - 6, py - 34, px + bw // 2 + 6, py - 14], radius=5, fill=PALETTE["amber"])
                    draw.text((px - bw // 2, py - 32), lbl, fill=PALETTE["text"], font=fonts["small"])

            # Animated packet/token moving along pulse_arrow
            pulse = s.get("pulse_arrow")
            if isinstance(pulse, dict) and pulse.get("arrow_id") in arrow_eps:
                sp, ep = arrow_eps[pulse["arrow_id"]]
                tx = int(sp[0] + (ep[0] - sp[0]) * frac)
                ty = int(sp[1] + (ep[1] - sp[1]) * frac)
                tx, ty = tx, ty - 22
                draw.ellipse([tx - 11, ty - 11, tx + 11, ty + 11], fill=ACCENT_RGB["green"], outline=PALETTE["text"], width=2)
                if pulse.get("label"):
                    plbl = _clean_text(pulse["label"], fonts["small"])[:18]
                    bw = draw.textbbox((0, 0), plbl, font=fonts["small"])[2]
                    draw.rounded_rectangle([tx - bw // 2 - 6, ty - 34, tx + bw // 2 + 6, ty - 14], radius=5, fill=PALETTE["green"])
                    draw.text((tx - bw // 2, ty - 32), plbl, fill=PALETTE["text"], font=fonts["small"])

            # Global progress bar inside caption bar
            prog_w = int((SAFE_RIGHT - 64) * ((chosen_index + 1) / len(step_states)))
            draw.rectangle([56, 676, 56 + max(4, prog_w), 681], fill=ACCENT_RGB["blue"])

            last_frame_bytes = frame.tobytes("raw", "RGB")
            last_signature = signature
            process.stdin.write(last_frame_bytes)

        process.stdin.close()
        if process.wait(timeout=max(0.1, render_deadline - time.monotonic())) != 0:
            raise RuntimeError("FFmpeg encode failed")
    except Exception:
        try:
            if process.poll() is None:
                process.kill()
            process.wait()
        except (OSError, subprocess.SubprocessError):
            pass
        try:
            output.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    return round(time.perf_counter() - start, 3)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--topic", required=True)
    parser.add_argument("--narration", required=True)
    parser.add_argument("--duration", required=True, type=float)
    parser.add_argument("--output", required=True)
    parser.add_argument("--spec", help="Render supplied semantic JSON instead of calling LLM")
    parser.add_argument("--max-tokens", type=int, default=4000, help="LLM completion budget (minimum 4000)")
    parser.add_argument("--reasoning-effort", choices=("low", "medium", "high"), default="low")
    args = parser.parse_args()
    if not 1 <= args.duration <= 90:
        parser.error("duration must be between 1 and 90 seconds")
    if not args.spec and args.max_tokens < 4000:
        parser.error("--max-tokens must be at least 4000")
    t0 = time.perf_counter()
    try:
        data = json.loads(Path(args.spec).read_text(encoding="utf-8")) if args.spec else generate_semantic_spec(args.topic, args.narration, args.duration, args.max_tokens, args.reasoning_effort)
        llm_s = 0.0 if args.spec else round(time.perf_counter() - t0, 3)
        render_s = render_semantic_animation(data, args.output, args.duration)
        print(json.dumps({"output": str(Path(args.output).resolve()), "llm_seconds": llm_s, "render_encode_seconds": render_s}))
    except SemanticSpecError as exc:
        print(f"Animation POC failed [{exc.stage}]: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
    except (ValueError, RuntimeError, OSError, json.JSONDecodeError, subprocess.SubprocessError) as exc:
        print(f"Animation POC failed [render]: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc


if __name__ == "__main__":
    main()
