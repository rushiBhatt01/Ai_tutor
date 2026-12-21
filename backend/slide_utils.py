from functools import lru_cache
import logging
import re
import unicodedata

from PIL import ImageFont


CARD_LAYOUTS = {"title_visual", "concept_cards", "comparison_cards", "process_steps", "timeline", "summary_cards"}
DIAGRAM_LAYOUTS = {"flowchart", "cycle", "concept_map", "semantic_triple", "triple"}
RELATION_LAYOUTS = {"cause_effect", "architecture_diagram"}
SLIDE_LAYOUTS = RELATION_LAYOUTS | CARD_LAYOUTS | DIAGRAM_LAYOUTS | {"comparison_table", "equation"}


def slide_layout(value):
    return value if isinstance(value, str) and value in SLIDE_LAYOUTS else "concept_map"


def safe_slide_text(value, font=None):
    text = str(value or "")
    replacements = {"â€™": "'", "â€˜": "'", "â€œ": '"', "â€�": '"', "â€“": "-", "â€”": "-", "â€¦": "..."}
    for broken, replacement in replacements.items():
        text = text.replace(broken, replacement)
    math_names = {"♭": "flat", "♯": "sharp", "♮": "natural", "√": "sqrt", "∑": "sum", "∫": "integral", "∞": "infinity", "π": "pi", "∆": "delta", "≈": "~=", "×": "*", "÷": "/", "−": "-", "≤": "<=", "≥": ">=", "≠": "!=", "±": "+/-", "→": "to"}
    text = unicodedata.normalize("NFC", text).translate(str.maketrans({"—": "-", "–": "-", "’": "'", "‘": "'", "“": '"', "”": '"', "…": "...", "•": "-"}))
    allowed = set(" _.,!?;:'\"()-+/=#%<>[]{}$&@\\|~^*`:")
    cleaned = []
    for char in text:
        category = unicodedata.category(char)
        if not char.isascii() and (category == "Sm" or char in math_names or category == "No"):
            cleaned.append(char if font is None or bytes(font.getmask(char)) != bytes(font.getmask(chr(0xffff))) else " " + math_names.get(char, unicodedata.name(char, char).lower()) + " ")
        elif char.isascii() or category[0] in {"L", "N"} or char in allowed or char.isspace():
            cleaned.append(" " if char.isspace() else char)
        else:
            cleaned.append(" ")
    return re.sub(r"\s+", " ", "".join(cleaned)).strip()


@lru_cache(maxsize=1)
def load_slide_fonts():
    title = body = category = None
    for name in ("arial.ttf", "segoeui.ttf", "dejavusans.ttf"):
        try:
            title, body, category = (ImageFont.truetype(name, size) for size in (34, 21, 15))
            break
        except OSError:
            pass
    title = title or ImageFont.load_default()
    body = body or ImageFont.load_default()
    category = category or ImageFont.load_default()
    code = ImageFont.load_default()
    for name in ("consola.ttf", "cour.ttf", "dejavusansmono.ttf"):
        try:
            code = ImageFont.truetype(name, 19)
            break
        except OSError:
            pass
    return title, body, category, code


def limited(items, maximum, field):
    if len(items) > maximum:
        logging.warning("Slide exceeds %s limit: showing %d of %d", field, maximum, len(items))
    return items[:maximum]


@lru_cache(maxsize=48)
def _smaller(font, size):
    return font.font_variant(size=size)


@lru_cache(maxsize=256)
def _fit_label(text, font, width, height):
    # Measure ink relative to the top-left anchor used by the renderer.
    words = text.split()
    for size in range(font.size, min(12, font.size) - 1, -1):
        face = font if size == font.size else _smaller(font, size)
        lines = []
        line = ""
        for word in words:
            candidate = f"{line} {word}".strip()
            if line and face.getlength(candidate) > width:
                lines.append(line)
                line = word
            else:
                line = candidate
        if line:
            lines.append(line)
        step = max((face.getbbox(x, anchor="lt")[3] for x in lines), default=0) + 3
        if len(lines) * step <= height and all(face.getlength(x) <= width for x in lines):
            return face, lines, step, False
    visible = []
    for line in lines[:max(1, int(height // step))]:
        if face.getlength(line) > width:
            break
        visible.append(line)
    last = visible.pop().split() if visible else []
    while last and face.getlength(" ".join(last) + "...") > width:
        last.pop()
    return face, visible + [" ".join(last) + "..."], step, True


def fit_label(text, font, width, height, *, warn=True):
    face, lines, step, overflow = _fit_label(text, font, width, height)
    if warn and overflow:
        logging.warning("Slide label exceeds available space: %s", text)
    return face, lines, step
