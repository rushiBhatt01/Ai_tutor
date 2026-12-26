"""Structural slide panels and shared masks. Small decorations remain fixture-only."""

from functools import lru_cache
import json
from pathlib import Path
from time import perf_counter_ns

from PIL import Image, ImageDraw

from functions.image.get_image_function import CATEGORY_THEMES, RIGHT_TOP, TOP_HERO, _diagram_geometry, _grid
from slide_utils import fit_label, load_slide_fonts, safe_slide_text


ASSETS = Path(__file__).resolve().parents[2] / "assets" / "semantic_icons"
ICON_SIZE = 28
PRESENTER = (965, 435, 1220, 660)


@lru_cache(maxsize=2)
def icon_registry(size=ICON_SIZE):
    try:
        folder = ASSETS if size == ICON_SIZE else ASSETS.with_name("semantic_icons_large")
        icons = json.loads((folder / "sources.json").read_text(encoding="utf-8"))["icons"]
        return icons if isinstance(icons, dict) else {}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


@lru_cache(maxsize=48)
def icon_mask(role, size=ICON_SIZE):
    if role not in icon_registry(ICON_SIZE if size == ICON_SIZE else 96):
        return None
    if size not in (ICON_SIZE, 64, 80, 96):
        return None
    source_size = ICON_SIZE if size == ICON_SIZE else 96
    folder = ASSETS if size == ICON_SIZE else ASSETS.with_name("semantic_icons_large")
    try:
        with Image.open(folder / f"{role}.png") as source:
            if source.mode == "L" and source.size == (source_size, source_size) and source.getbbox():
                return source.copy() if size == source_size else source.resize((size, size), Image.Resampling.LANCZOS)
    except OSError:
        pass
    return None


def _labels(value, minimum, maximum):
    return (isinstance(value, list) and minimum <= len(value) <= maximum
            and all(isinstance(cell, str) and 0 < len(cell) <= 32
                    and safe_slide_text(cell) == cell for cell in value))


def _index(value, bound):
    return type(value) is int and 0 <= value < bound


ROLES = "data_store compute client network document table process time measure experiment energy decision".split()
EXCLUDED = {"INTRO_OVERVIEW", "SUMMARY_CONCLUSION", "BENEFITS_COMPARISON"}


def validated_visual(spec, layout, nodes, category):
    """Accept only production panel kinds with matching factual slide data."""
    if (not isinstance(spec, dict) or not isinstance(nodes, list)
            or not isinstance(category, str) or category in EXCLUDED):
        return None
    kind = spec.get("kind")
    if kind in ("array", "matrix"):
        if layout == "concept_cards" and _valid(spec) and (not nodes or nodes == baseline_labels(spec)):
            return spec
    elif kind in ("process", "concept") and layout == ("flowchart" if kind == "process" else "concept_map"):
        roles = spec.get("roles")
        if (set(spec) == {"kind", "roles", "version"} and type(spec["version"]) is int
                and spec["version"] == 3 and isinstance(roles, list)
                and 2 <= len(roles) <= 5 and len(roles) == len(nodes)
                and all(isinstance(n, str) and n.strip() for n in nodes)
                and all(isinstance(role, str) and role in ROLES for role in roles)):
            return spec  # Five closed role names are always well below 1 KiB.
    return None


def _valid(spec):
    if not isinstance(spec, dict) or type(spec.get("version")) is not int or spec["version"] != 1:
        return False
    try:
        if len(json.dumps(spec, ensure_ascii=False).encode()) > 1024:
            return False
    except (TypeError, ValueError, RecursionError, OverflowError):
        return False

    kind = spec.get("kind")
    keys = {"version", "kind"}
    if kind == "icons":
        attachments = spec.get("attachments")
        if set(spec) != keys | {"attachments"} or not isinstance(attachments, list) or not 1 <= len(attachments) <= 3:
            return False
        seen = set()
        for item in attachments:
            if (not isinstance(item, dict) or set(item) != {"slot", "index", "role"}
                    or item["slot"] != "node" or not _index(item["index"], 15)
                    or not isinstance(item["role"], str) or item["role"] not in icon_registry()
                    or item["index"] in seen):
                return False
            seen.add(item["index"])
        return True

    focus = spec.get("focus", [])
    if not isinstance(focus, list) or len(focus) > 2:
        return False
    if kind == "array":
        cells = spec.get("items")
        return (set(spec) <= keys | {"items", "focus"} and _labels(cells, 2, 8)
                and all(_index(i, len(cells)) for i in focus) and len(focus) == len(set(focus)))
    if kind != "matrix" or set(spec) - (keys | {"rows", "row_labels", "column_labels", "focus"}):
        return False
    rows = spec.get("rows")
    if not isinstance(rows, list) or not 2 <= len(rows) <= 4 or not all(_labels(row, 2, 4) for row in rows):
        return False
    cols = len(rows[0])
    if any(len(row) != cols for row in rows):
        return False
    for field, count in (("row_labels", len(rows)), ("column_labels", cols)):
        if field in spec and not _labels(spec[field], count, count):
            return False
    return (all(isinstance(point, list) and len(point) == 2
                and _index(point[0], len(rows)) and _index(point[1], cols) for point in focus)
            and len(focus) == len({tuple(point) for point in focus}))


def baseline_labels(spec):
    """Lossless card labels if the structural panel cannot fit."""
    if spec["kind"] == "array":
        return [f"{i}: {cell}" for i, cell in enumerate(spec["items"])]
    rows = spec["rows"]
    labels = spec.get("row_labels") or [""] * len(rows)
    result = ["Columns: " + " | ".join(spec["column_labels"])] if "column_labels" in spec else []
    return result + [
        (f"{label}: " if label else "") + " | ".join(row) for label, row in zip(labels, rows)
    ]


def _decorations(canvas, slide, spec, theme):
    layout = slide.get("layout_type")
    nodes = slide.get("diagram_nodes") or []
    if layout == "architecture_diagram" or layout == "cause_effect":
        rows = slide.get("table_rows") or []
        if not rows or [s.lower() for s in rows[0]] != ["source", "relation", "target"]:
            return []
        nodes = [value for row in rows[1:] for value in row]
    elif layout not in ("flowchart", "cycle", "concept_map", "semantic_triple"):
        return []
    if not nodes or any(item["index"] >= len(nodes) for item in spec["attachments"]):
        return []

    panels = ((60, 105, 695, 415),) if slide.get("code_snippet") or slide.get("reference_image") else (TOP_HERO, RIGHT_TOP)
    # Exact flat fill is a preflight against the baseline canvas. It excludes labels,
    # borders, connectors, and a diagram that moved to another panel.
    drawables = []
    for item in spec["attachments"]:
        mask_started = perf_counter_ns()
        mask = icon_mask(item["role"])
        load_ns = perf_counter_ns() - mask_started
        if mask is None:
            continue
        for x, y, right, bottom in panels:
            boxes, _ = _diagram_geometry(layout, len(nodes), (x + 14, y + 40, right - 14, bottom - 12))
            left, top, end, lower = boxes[item["index"]]
            mid_x = round((left + end - ICON_SIZE) / 2)
            mid_y = round((top + lower - ICON_SIZE) / 2)
            candidates = ((round(left) + 8, mid_y), (round(end) - ICON_SIZE - 8, mid_y),
                          (mid_x, round(top) + 5))
            for ix, iy in candidates:
                box = ix, iy, ix + ICON_SIZE, iy + ICON_SIZE
                if (ix >= left + 3 and iy >= top + 3 and box[2] <= end - 3 and box[3] <= lower - 3
                        and canvas.crop(box).getextrema() == tuple((c, c) for c in theme["badge_bg"])):
                    drawables.append((box, mask, item["role"], item["index"], load_ns))
                    break
            else:
                continue
            break
    return drawables


def _structure(canvas, slide, spec, theme):
    if (slide.get("layout_type") != "concept_cards" or slide.get("category") != "KEY_CONCEPTS"
            or any(slide.get(key) for key in ("table_rows", "equation", "code_snippet", "reference_image"))
            or slide.get("diagram_nodes") != baseline_labels(spec)):
        return []
    return draw_structure(canvas, spec, theme)


def draw_structure(canvas, spec, theme):
    """Draw only after every header and value fits the hero slot."""
    is_array = spec["kind"] == "array"
    if is_array:
        rows = [[str(i) for i in range(len(spec["items"]))], spec["items"]]
        headers = lambda r, c: r == 0
        highlighted = {(1, i) for i in spec.get("focus", [])}
    else:
        columns, labels = spec.get("column_labels"), spec.get("row_labels")
        rows = [([labels[i]] if labels else []) + row for i, row in enumerate(spec["rows"])]
        if columns:
            rows.insert(0, ([""] if labels else []) + columns)
        headers = lambda r, c: (columns and r == 0) or (labels and c == 0)
        highlighted = {(r + bool(columns), c + bool(labels)) for r, c in spec.get("focus", [])}

    x, y, right, bottom = TOP_HERO
    _, body, small, _ = load_slide_fonts()
    cols = len(rows[0])
    slot = (x + 28, y + 56, right - 28, bottom - 25)
    if is_array:
        slot = (slot[0], slot[1] + 28, slot[2], slot[3] - 30)
    prepared = []
    for i, (left, top, end, lower) in enumerate(_grid(slot, len(rows) * cols, cols)):
        r, c = divmod(i, cols)
        label = rows[r][c]
        header = headers(r, c)
        face, lines, step = fit_label(label, small if header else body, end - left - 16, lower - top - 12, warn=False)
        if " ".join(lines) != label or (label and face.size < small.size):
            return []
        prepared.append(((left, top, end, lower), face, lines, step, header, (r, c) in highlighted))

    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle(TOP_HERO, radius=14, fill=theme["card_bg"], outline=(51, 65, 85))
    title = "INDEXED ARRAY" if is_array else "MATRIX"
    draw.text((x + 16, y + 12), title, fill=theme["accent"], font=small)
    for box, face, lines, step, header, focus in prepared:
        left, top, end, lower = box
        draw.rounded_rectangle(box, radius=8, fill=theme["badge_bg"] if focus else theme["code_bg"],
                               outline=theme["accent"] if focus else (51, 65, 85), width=3 if focus else 1)
        for li, line in enumerate(lines):
            draw.text(((left + end) / 2, (top + lower - len(lines) * step) / 2 + li * step),
                      line, font=face, anchor="mt", fill=theme["accent"] if header else theme["text_white"])
    return [TOP_HERO]


def compose_visual(canvas, slide, spec):
    """Decorate the fixture canvas in place after baseline layout, before JPEG encode."""
    result = {"boxes": [], "icons": [], "icon_load_ns": 0, "icon_paste_ns": 0}
    if not _valid(spec):
        return result
    theme = CATEGORY_THEMES.get(slide.get("category"), CATEGORY_THEMES["INTRO_OVERVIEW"])
    if spec["kind"] != "icons":
        result["boxes"] = _structure(canvas, slide, spec, theme)
        return result
    for box, mask, role, index, load_ns in _decorations(canvas, slide, spec, theme):
        started = perf_counter_ns()
        canvas.paste(theme["accent"], box, mask)
        result["icon_paste_ns"] += perf_counter_ns() - started
        result["icon_load_ns"] += load_ns
        result["boxes"].append(box)
        result["icons"].append({"role": role, "index": index})
    return result
