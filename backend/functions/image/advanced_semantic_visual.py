"""Icon compositions using the stable slide palette and connectors."""

from time import perf_counter_ns

from PIL import Image, ImageDraw

from functions.image.get_image_function import CATEGORY_THEMES, TOP_HERO, _connector, _grid
from functions.image.semantic_visual import icon_mask, icon_registry
from slide_utils import fit_label, load_slide_fonts, safe_slide_text


NATIVE_LAYOUTS = {"flowchart": "process", "architecture_diagram": "relationship",
                  "cause_effect": "relationship", "concept_map": "concept"}
HEADINGS = {"process": "PROCESS FLOW", "relationship": "ENTITY RELATIONSHIPS",
            "concept": "CONCEPT MAP", "comparison": "VISUAL COMPARISON"}


def _valid_labels(labels, limit):
    return all(isinstance(label, str) and 0 < len(label) <= limit
               and safe_slide_text(label) == label for label in labels)


def _content(slide, spec):
    """Use existing labels and edges. Roles do not supply instructional facts."""
    if (not isinstance(spec, dict) or set(spec) != {"kind", "roles", "version"}
            or type(spec["version"]) is not int or spec["version"] != 3):
        return None
    kind, roles = spec["kind"], spec["roles"]
    if (not isinstance(kind, str) or kind not in HEADINGS or not isinstance(roles, list)
            or len(roles) > 5 or any(role is not None and
                                    (not isinstance(role, str) or not (role in icon_registry(96) or role == "box"))
                                    for role in roles)):
        return None

    layout = slide.get("layout_type")
    rows = slide.get("table_rows") or []
    if kind == "relationship":
        if (NATIVE_LAYOUTS.get(layout) != kind or not isinstance(rows, list) or not 2 <= len(rows) <= 3
                or not all(isinstance(row, list) and len(row) == 3 and _valid_labels(row, 55) for row in rows)
                or [s.lower() for s in rows[0]] != ["source", "relation", "target"]):
            return None
        labels = [s for source, _, target in rows[1:] for s in (source, target)]
        notes = [row[1] for row in rows[1:]]
    elif kind == "comparison":
        if (layout not in ("comparison_cards", "comparison_table") or slide.get("diagram_nodes")
                or any(slide.get(field) for field in ("reference_image", "code_snippet", "equation"))
                or not isinstance(rows, list) or not 2 <= len(rows) <= 4
                or not all(isinstance(row, list) and len(row) == 2 and _valid_labels(row, 90) for row in rows)):
            return None
        labels = rows[0]
        notes = list(zip(*rows[1:]))
    else:
        labels = slide.get("diagram_nodes")
        if (NATIVE_LAYOUTS.get(layout) != kind or not isinstance(labels, list)
                or not 2 <= len(labels) <= 5 or not _valid_labels(labels, 55)):
            return None
        notes = []
    return (kind, labels, roles, notes) if len(labels) == len(roles) else None


def _text(draw, box, label, font, colour, align="center"):
    left, top, right, bottom = box
    face, lines, step = fit_label(label, font, right - left, bottom - top, warn=False)
    if face.size < min(15, font.size) or " ".join(lines) != label:
        return False
    centered = align == "center"
    for i, line in enumerate(lines):
        draw.text(((left + right) / 2 if centered else left, (top + bottom - len(lines) * step) / 2 + i * step),
                  line, font=face, fill=colour, anchor="mt" if centered else "lt")
    return True


def _object(panel, box, label, role, size, theme, font, info, *, beside=False):
    left, top, right, bottom = box
    ix = left + 8 if beside else round((left + right - size) / 2)
    iy = round((top + bottom - size) / 2) if beside else top + 3
    icon = (ix, iy, ix + size, iy + size)
    label_box = (ix + size + 14, top + 2, right - 8, bottom - 2) if beside else (
        left + 4, iy + size + 4, right - 4, bottom - 2)
    if icon[2] > right or icon[3] > bottom or label_box[2] <= label_box[0] or label_box[3] <= label_box[1]:
        return None
    draw = ImageDraw.Draw(panel)
    if not _text(draw, label_box, label, font, theme["text_white"], "left" if beside else "center"):
        return None
    accent = theme["accent"]
    if role == "decision":
        mid = size // 2
        pad = 8
        draw.polygon([(ix + mid, iy + pad), (ix + size - pad, iy + mid),
                      (ix + mid, iy + size - pad), (ix + pad, iy + mid)],
                     fill=theme["badge_bg"], outline=accent, width=3)
    elif role in (None, "box"):
        mark = (ix + 12, iy + 12, ix + size - 12, iy + size - 12)
        if role == "box":
            draw.rounded_rectangle(mark, radius=8, fill=theme["badge_bg"], outline=accent, width=3)
        else:
            draw.ellipse(mark, fill=theme["badge_bg"], outline=accent, width=3)
    else:
        start = perf_counter_ns()
        mask = icon_mask(role, size)
        info["icon_load_ns"] += perf_counter_ns() - start
        if mask is None:
            return None
        start = perf_counter_ns()
        panel.paste(accent, icon, mask)
        info["icon_paste_ns"] += perf_counter_ns() - start
    info["objects"].append({"label": label, "role": role, "size": size, "icon": icon, "label_box": label_box})
    return icon


def compose_panel(slide, spec, region):
    """Prepare one replacement panel. A failed preflight leaves layout to the baseline."""
    content = _content(slide, spec)
    if content is None:
        return None
    left, top, right, bottom = region
    width, height = right - left + 1, bottom - top + 1
    if left < 0 or right >= 1280 or top < 0 or bottom >= 435 or width < 490 or height < 290:
        return None
    kind, labels, roles, notes = content
    narrow = width < 700
    if (kind == "process" and narrow and len(labels) > 3) or (kind == "concept" and narrow):
        return None
    theme = CATEGORY_THEMES.get(slide.get("category"), CATEGORY_THEMES["INTRO_OVERVIEW"])
    start = perf_counter_ns()
    _, body, small, _ = load_slide_fonts()
    accent = theme["accent"]
    panel = Image.new("RGBA", (width, height), (*theme["bg"], 0))
    draw = ImageDraw.Draw(panel)
    draw.rounded_rectangle((0, 0, width-1, height-1), radius=14, fill=theme["card_bg"], outline=(51, 65, 85))
    draw.text((16, 10), HEADINGS[kind], font=small, fill=accent)
    info = {"objects": [], "edges": [], "icon_load_ns": 0, "icon_paste_ns": 0}
    segments = []

    def objects(boxes, size, *, beside=False):
        result = [_object(panel, box, label, role, size, theme, body, info, beside=beside)
                  for box, label, role in zip(boxes, labels, roles)]
        return result if all(result) else None

    if kind == "process":
        count = len(labels)
        if narrow:
            boxes = list(_grid((42, 37, width - 22, height - 12), count, 1))
            size = 64
        else:
            pitch = (width - 64) // count
            boxes = [(32 + pitch * i + 14, 85, 32 + pitch * (i + 1) - 14, height - 47) for i in range(count)]
            size = 96 if count <= 3 else 80
        anchors = objects(boxes, size, beside=narrow)
        if anchors is None:
            return None
        segments = [(i, i + 1, True, "") for i in range(count - 1)]
    elif kind == "relationship":
        anchors = []
        count = len(notes)
        pitch = (height - 47) // count
        end_width = 145 if narrow else 245
        size = 96 if count == 1 else 64
        for i, note in enumerate(notes):
            y = 40 + i * pitch + (30 if count == 1 else 0)
            boxes = [(42, y, end_width + 42, y + pitch - (36 if count == 1 else 8)),
                     (width - end_width - 42, y, width - 42, y + pitch - (36 if count == 1 else 8))]
            for j, box in enumerate(boxes, 2 * i):
                anchor = _object(panel, box, labels[j], roles[j], size, theme, body, info)
                if anchor is None:
                    return None
                anchors.append(anchor)
            if not _text(draw, (end_width + 48, y - 1, width - end_width - 48, y + size // 2),
                         note, body, theme["text_white"]):
                return None
            segments.append((2 * i, 2 * i + 1, True, note))
    elif kind == "concept":
        boxes = [(width // 2 - 180, 32, width // 2 + 180, 136)]
        boxes += list(_grid((35, 187, width - 35, height - 10), len(labels) - 1, len(labels) - 1))
        if objects(boxes, 64) is None:
            return None
        anchors = boxes
        segments = [(0, i, False, "") for i in range(1, len(labels))]
    else:
        boxes = list(_grid((40, 42, width - 40, 184), 2, 2))
        if objects(boxes, 96) is None:
            return None
        for (l, _, r, _), facts in zip(boxes, notes):
            top = 184
            pitch = (height - top - 10) // len(facts)
            for i, fact in enumerate(facts):
                if not _text(draw, (l + 8, top + i * pitch, r - 8, top + (i + 1) * pitch),
                             fact, body, theme["text_white"]):
                    return None

    for source, target, directed, note in segments:
        _connector(draw, anchors[source], anchors[target], accent, directed)
        info["edges"].append({"source": labels[source], "target": labels[target], "directed": directed,
                              "label": note, "anchors": [anchors[source], anchors[target]]})
    info.update(boxes=[region], panel_ns=perf_counter_ns() - start, kind=kind)
    return panel, info
