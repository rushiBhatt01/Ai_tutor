import io
import json
import logging
import math
import os
import re
import time
from datetime import datetime, timezone
from typing import List, Dict, Any

from PIL import Image, ImageDraw, ImageFont, ImageOps
from functions.visual.visual_artifacts import file_sha256
from functions.visual.visual_routing import semantic_slides_enabled
from slide_utils import RELATION_LAYOUTS, DIAGRAM_LAYOUTS, CARD_LAYOUTS, fit_label, limited, load_slide_fonts, safe_slide_text as _safe_slide_text, slide_layout

# Target HD slide resolution & visual styling constants
SLIDE_WIDTH = 1280
SLIDE_HEIGHT = 720

# Category theme colors for slide canvas rendering
CATEGORY_THEMES = {
    "INTRO_OVERVIEW": {
        "bg": (15, 23, 42),          # Deep slate navy
        "card_bg": (30, 41, 59),     # Dark slate card
        "text_white": (248, 250, 252),
        "text_muted": (148, 163, 184),
        "accent": (56, 189, 248),    # Sky blue accent
        "badge_bg": (30, 58, 138),
        "code_bg": (15, 23, 42),
    },
    "KEY_CONCEPTS": {
        "bg": (15, 23, 42),
        "card_bg": (30, 41, 59),
        "text_white": (248, 250, 252),
        "text_muted": (148, 163, 184),
        "accent": (129, 140, 248),   # Indigo accent
        "badge_bg": (49, 46, 129),
        "code_bg": (15, 23, 42),
    },
    "ARCHITECTURE_STRUCTURE": {
        "bg": (15, 23, 42),
        "card_bg": (30, 41, 59),
        "text_white": (248, 250, 252),
        "text_muted": (148, 163, 184),
        "accent": (45, 212, 191),    # Teal accent
        "badge_bg": (19, 78, 74),
        "code_bg": (15, 23, 42),
    },
    "WORKFLOW_PROCESS": {
        "bg": (15, 23, 42),
        "card_bg": (30, 41, 59),
        "text_white": (248, 250, 252),
        "text_muted": (148, 163, 184),
        "accent": (251, 146, 60),    # Orange accent
        "badge_bg": (124, 45, 18),
        "code_bg": (15, 23, 42),
    },
    "PRACTICAL_EXAMPLE": {
        "bg": (15, 23, 42),
        "card_bg": (30, 41, 59),
        "text_white": (248, 250, 252),
        "text_muted": (148, 163, 184),
        "accent": (74, 222, 128),    # Emerald green accent
        "badge_bg": (20, 83, 45),
        "code_bg": (15, 23, 42),
    },
    "BENEFITS_COMPARISON": {
        "bg": (15, 23, 42),
        "card_bg": (30, 41, 59),
        "text_white": (248, 250, 252),
        "text_muted": (148, 163, 184),
        "accent": (244, 114, 182),   # Pink accent
        "badge_bg": (131, 24, 67),
        "code_bg": (15, 23, 42),
    },
    "SUMMARY_CONCLUSION": {
        "bg": (15, 23, 42),
        "card_bg": (30, 41, 59),
        "text_white": (248, 250, 252),
        "text_muted": (148, 163, 184),
        "accent": (52, 211, 153),    # Mint green accent
        "badge_bg": (6, 78, 59),
        "code_bg": (15, 23, 42),
    }
}


# All content rectangles stop above or to the left of the presenter plus its margin.
TOP_HERO = (60, 105, 1220, 415)
BOTTOM_STRIP = (60, 435, 945, 660)
LEFT_MAIN = (60, 105, 695, 660)
RIGHT_TOP = (720, 105, 1220, 415)
RIGHT_BOT_SAFE = (720, 435, 945, 660)
FULL_SAFE = (60, 105, 945, 660)


def _layout(requested, category, bullets, nodes, rows, equation, media):
    if media:
        return "split"
    if requested == "equation" and equation:
        return requested
    if rows and (requested in ("comparison_table", "comparison_cards") or not nodes):
        return "comparison_cards" if len(rows[0]) == 2 else "comparison_table"
    if requested in CARD_LAYOUTS and requested != "concept_cards":
        return requested
    if nodes and requested != "concept_cards":
        return requested if requested not in ("comparison_table", "equation") else "concept_map"
    if equation and not nodes:
        return "equation"
    if category == "INTRO_OVERVIEW" and len(bullets) <= 4 and len(nodes) <= 3:
        return "title_visual"
    if category == "SUMMARY_CONCLUSION":
        return "summary_cards"
    if category == "BENEFITS_COMPARISON" and len(bullets) == 2 and not nodes:
        return "comparison_cards"
    return "concept_cards"


def _grid(zone, count, columns):
    x, y, right, bottom = zone
    rows = (count + columns - 1) // columns
    gap = 14
    for i in range(count):
        row, col = divmod(i, columns)
        across = min(columns, count - row * columns)
        width = (right - x + gap) / across
        height = (bottom - y + gap) / rows
        yield (round(x+col*width), round(y+row*height),
               round(x+(col+1)*width)-gap, round(y+(row+1)*height)-gap)


def _diagram_geometry(kind, count, zone):
    """Return node rectangles in reading order and their declared connections."""
    x, y, right, bottom = zone
    width, height = right-x, bottom-y
    cx, cy = (right+x)/2, (bottom+y)/2
    def box(px, py, w, h):
        return (px-w/2, py-h/2, px+w/2, py+h/2)

    if kind == "cycle":
        angles = [2*math.pi*i/count - math.pi/2 for i in range(count)]
        boxes = [box(cx+.35*width*math.cos(a), cy+.34*height*math.sin(a),
                     .23*width, .17*height) for a in angles]
        return boxes, [(i, (i+1)%count) for i in range(count)]
    if kind == "concept_map":
        leaves = count-1
        boxes = [box(cx, cy if not leaves else y+height*.22, width*.36, height*.25)]
        for i in range(leaves):
            pitch = width/leaves
            boxes.append(box(x+(i+.5)*pitch, y+height*.75, min(width*.44,pitch-12), height*.33))
        return boxes, [(0,i) for i in range(1,count)]
    if kind in RELATION_LAYOUTS or kind in ("triple", "semantic_triple"):
        columns = 3
    elif width < 650 and count <= 3:
        columns = 1
    else:
        columns = count if count <= 4 else (count+1)//2
    rows = math.ceil(count/columns)
    boxes = []
    links = []
    for i in range(count):
        row, col = divmod(i, columns)
        if kind == "flowchart" and row % 2:
            col = columns-1-col
        boxes.append(box(x+(col+.5)*width/columns, y+(row+.5)*height/rows,
                         width/columns*.80, min(80,height/rows*.68)))
        if i and (kind == "flowchart" or i%3):
            links.append((i-1,i))
    return boxes, links


def _connector(draw, a, b, color, directed):
    """Clip a straight connector to the facing borders of two rectangles."""
    ax, ay = (a[0]+a[2])/2, (a[1]+a[3])/2
    bx, by = (b[0]+b[2])/2, (b[1]+b[3])/2
    if not directed:
        # Branch in the empty gutter so an outer leaf cannot cross its neighbour.
        gutter = (a[3]+b[1])/2
        draw.line([(ax,a[3]), (ax,gutter), (bx,gutter), (bx,b[1])], fill=color, width=2)
        return
    dx, dy = bx-ax, by-ay
    def extent(rect):
        return .5/max(abs(dx)/(rect[2]-rect[0]), abs(dy)/(rect[3]-rect[1]))
    start, end = extent(a), extent(b)
    tx, ty = bx-end*dx, by-end*dy
    draw.line((ax+start*dx, ay+start*dy, tx, ty), fill=color, width=2)
    length = math.hypot(dx,dy)
    ux, uy = dx/length, dy/length
    draw.polygon([(tx,ty),(tx-8*ux+4*uy,ty-8*uy-4*ux),
                  (tx-8*ux-4*uy,ty-8*uy+4*ux)], fill=color)


def _semantic_panel(category, layout, nodes, spec, region):
    from functions.image.advanced_semantic_visual import compose_panel
    result = compose_panel({"category": category, "layout_type": layout, "diagram_nodes": nodes}, spec, region)
    return result[0] if result else None


class SlideCanvasRenderer:
    """
    Renders high-definition, professional 1280x720 educational slides
    with dark-mode cards, clean bullet points, code syntax boxes, and category branding.
    """

    def __init__(self):
        self._load_fonts()

    def _load_fonts(self):
        self.title_font, self.body_font, self.cat_font, self.code_font = load_slide_fonts()

    def render_slide(
        self,
        title: str,
        category: str,
        bullets: List[str],
        code_snippet: str = None,
        save_path: str = "slide.jpg",
        slide_number: int = 0,
        total_slides: int = 0,
        topic_name: str = "",
        visual_query: str = "",
        layout_type: str = "concept_map",
        diagram_nodes: List[str] = None,
        reference_image: str = None,
        table_rows: List[List[str]] = None,
        equation: str = "",
        semantic_visual: dict | None = None,
    ) -> str:
        title = _safe_slide_text(title, self.title_font)
        category = _safe_slide_text(category).replace(" ", "_")
        bullets = [_safe_slide_text(bullet, self.body_font) for bullet in (bullets or [])]
        visual_query = _safe_slide_text(visual_query)
        diagram_nodes = [_safe_slide_text(node, self.cat_font) for node in (diagram_nodes or [])]
        rows = limited(table_rows, 6, "rows") if isinstance(table_rows, (list, tuple)) else []
        table_rows = [
            [_safe_slide_text(str(cell), self.cat_font) for cell in row[:3]] for row in rows
            if isinstance(row, (list, tuple)) and len(row) >= 2
            and all(isinstance(cell, (str, int, float)) for cell in row[:3])
        ]
        if len(table_rows) < 2 or any(len(row) != len(table_rows[0]) or not all(row) for row in table_rows):
            table_rows = []
        equation = _safe_slide_text(equation, self.code_font) if isinstance(equation, str) else ""
        topic_name = _safe_slide_text(topic_name)
        code_lines = code_snippet.expandtabs(4).splitlines() if isinstance(code_snippet, str) else []
        theme = CATEGORY_THEMES.get(category, CATEGORY_THEMES["INTRO_OVERVIEW"])

        bg_r, bg_g, bg_b = theme["bg"]
        accent_r, accent_g, accent_b = theme["accent"]
        img = Image.new("RGB", (SLIDE_WIDTH, SLIDE_HEIGHT), theme["bg"])
        ImageDraw.Draw(img).rectangle((0, 696, SLIDE_WIDTH, 720), fill=theme["accent"])
        draw = ImageDraw.Draw(img)

        # ── 0b. Decorative Corner Accent Circles ──
        # Top-right large soft circle
        circle_color = (accent_r, accent_g, accent_b, 25)
        draw.ellipse([1100, -60, 1380, 220], fill=(*theme["accent"][:3],), outline=None)
        # Make it subtle by overdrawing with semi-transparent bg
        for i in range(3):
            offset = i * 2
            blend_r = int(bg_r * 0.85 + accent_r * 0.15)
            blend_g = int(bg_g * 0.85 + accent_g * 0.15)
            blend_b = int(bg_b * 0.85 + accent_b * 0.15)
            draw.ellipse([1100 + offset, -60 + offset, 1380 - offset, 220 - offset],
                         fill=(blend_r, blend_g, blend_b))

        # Bottom-left small accent circle
        blend_r2 = int(bg_r * 0.9 + accent_r * 0.1)
        blend_g2 = int(bg_g * 0.9 + accent_g * 0.1)
        blend_b2 = int(bg_b * 0.9 + accent_b * 0.1)
        draw.ellipse([-40, 550, 140, 730], fill=(blend_r2, blend_g2, blend_b2))

        face, lines, step = fit_label(title, self.title_font, 1150, 79)
        for i, line in enumerate(lines):
            draw.text((60, 80 - (len(lines)-i)*step), line, anchor="lt", fill=theme["text_white"], font=face)
        # ── 1b. Accent Separator Line ──
        draw.line([(60, 88), (420, 88)], fill=theme["accent"], width=3)
        # Fading tail
        for i in range(80):
            fade = max(0, 255 - i * 3)
            r = int(theme["accent"][0] * fade / 255 + bg_r * (255 - fade) / 255)
            g = int(theme["accent"][1] * fade / 255 + bg_g * (255 - fade) / 255)
            b = int(theme["accent"][2] * fade / 255 + bg_b * (255 - fade) / 255)
            draw.line([(420 + i, 88), (420 + i, 90)], fill=(r, g, b))

        # ── 2. Content Layout Cards ──
        has_code = bool(code_lines and code_snippet.strip().lower() not in ("", "null"))
        bullets = limited(list(dict.fromkeys(b for b in bullets if b)), 6, "bullets")
        nodes = limited([n for n in diagram_nodes if n], 8, "nodes")
        media = has_code or bool(reference_image)
        requested = slide_layout(layout_type)
        visual = None
        if semantic_visual and semantic_slides_enabled():
            from functions.image.semantic_visual import baseline_labels, draw_structure, validated_visual
            visual = validated_visual(semantic_visual, requested, nodes, category)
            if visual and not nodes:
                nodes = baseline_labels(visual)
        if requested in RELATION_LAYOUTS:
            # Each data row supplies its own subject, relationship and object.
            if not table_rows or [cell.casefold() for cell in table_rows[0]] != ["source", "relation", "target"]:
                requested = "comparison_table" if table_rows else "concept_cards"
        if requested == "cycle" and len(nodes) < 3:
            requested = "concept_cards"
        native = (requested in RELATION_LAYOUTS or
                  bool(nodes) and requested in DIAGRAM_LAYOUTS)
        layout_type = requested if native else _layout(requested, category, bullets, nodes, table_rows,
                                                      equation, media)
        comparison_formula = equation and layout_type in {"comparison_table", "comparison_cards"} and table_rows
        left_reference = has_code and reference_image and not (nodes or table_rows or equation)
        accent, white = theme["accent"], theme["text_white"]

        def draw_label(box, text, font, color=white):
            x, y, right, bottom = box
            face, lines, step = fit_label(text, font, right-x, bottom-y)
            top = (y + bottom - len(lines)*step) / 2
            for i, line in enumerate(lines):
                draw.text((x, top+i*step), line, font=face, fill=color, anchor="lt")

        def cards(items, zone, columns, style="concept_cards"):
            for i, (x, y, right, bottom) in enumerate(_grid(zone, len(items), columns)):
                hero = style == "title_visual" and i == 0
                draw.rounded_rectangle((x,y,right,bottom), radius=14,
                                       fill=theme["badge_bg"] if hero else theme["card_bg"],
                                       outline=accent if hero else (51,65,85))
                left = x + 20
                if style in ("timeline", "process_steps"):
                    number = f"{i+1:02d}"
                    draw.text((left,y+8), number, font=self.cat_font, fill=accent, anchor="lt")
                    if style == "timeline":
                        y += 16 + self.cat_font.getbbox(number, anchor="lt")[3]
                        draw.line((x+10,y,right-10,y), fill=accent, width=2)
                        draw.ellipse((left,y-5,left+10,y+5), fill=accent)
                        y += 12
                    else:
                        y += 22
                elif style == "summary_cards":
                    draw.rounded_rectangle((left,y+10,right-20,y+14), radius=2, fill=accent)
                    y += 16
                else:
                    inset = min(14, max(0, (bottom-y-4)//2))
                    if bottom-y > 8:
                        draw.rounded_rectangle((x+9,y+inset,x+12,bottom-inset), radius=2, fill=accent)
                font = self.title_font if hero or (style == "summary_cards" and len(items) <= 2) else self.body_font
                draw_label((left,y+8,right-16,bottom-8), items[i], font)

        def supporting(items):
            columns = 3 if len(items) in (3, 5, 6) else min(2, len(items))
            if items:
                narrow = has_code and reference_image and not left_reference
                cards(items, (60,435,695,660) if narrow else BOTTOM_STRIP, columns)

        def draw_equation(box):
            x, y, right, bottom = box
            draw.rounded_rectangle(box, radius=14, fill=theme["card_bg"], outline=(51, 65, 85))
            draw.text((x+20, y+20), "KEY RELATION", fill=accent, font=self.cat_font)
            face, lines, step = fit_label(equation, self.code_font, right-x-40, bottom-y-70)
            start = (y+bottom+30-len(lines)*step)/2
            for i, line in enumerate(lines):
                draw.text(((x+right)/2, start+i*step), line, anchor="mt", fill=white, font=face)

        has_visual_map = layout_type not in CARD_LAYOUTS and layout_type != "split"
        panel = (60,105,695,415) if media else TOP_HERO
        if native:
            if requested in RELATION_LAYOUTS:
                details = nodes.copy()
            else:
                details = [" | ".join(row) for row in table_rows]
            if equation:
                details.append(equation)
            # Give factual rows and explanations separate space; preserve row order.
            notes = [b for b in bullets if b not in details]
            if details and notes:
                strip = (60,435,695,660) if has_code and reference_image else BOTTOM_STRIP
                groups = (notes, details)
                boxes = list(_grid(strip, 2, 2))
                def line_heights(items, width):
                    heights = []
                    for item in items:
                        _, lines, step = fit_label(item, self.body_font, width-24, SLIDE_HEIGHT, warn=False)
                        heights.append(len(lines)*step + 4)
                    return heights
                heights = [line_heights(items, r-x) for items,(x,y,r,b) in zip(groups,boxes)]
                if not media and any(sum(h) > strip[3]-strip[1]-16 for h in heights):
                    boxes = list(_grid(LEFT_MAIN, 2, 1))
                    panel = RIGHT_TOP
                    heights = [line_heights(items, r-x) for items,(x,y,r,b) in zip(groups,boxes)]
                for items, box, sizes in zip(groups, boxes, heights):
                    x, y, right, bottom = box
                    draw.rounded_rectangle(box, radius=14, fill=theme["card_bg"])
                    top = y+8
                    spare = bottom-y-16-sum(sizes)
                    for i, (item, size) in enumerate(zip(items, sizes)):
                        height = size + spare/len(items) if spare >= 0 else (bottom-y-16)/len(items)
                        header = items is details and table_rows and requested not in RELATION_LAYOUTS and i == 0
                        draw_label((x+12,top,right-12,top+height-3), item, self.body_font, accent if header else white)
                        top += height
            else:
                supporting(notes or details)
        elif layout_type == "split" and (nodes or equation or table_rows):
            # Retain row membership and order beside the media.
            details = nodes + (["   |   ".join(row) for row in table_rows]) + ([equation] if equation else [])
            cards(details, (60,105,695,415), 2 if len(details) > 4 else 1)
            supporting(bullets)
        elif layout_type == "comparison_cards" and table_rows:
            for box, column in zip(_grid(RIGHT_TOP if comparison_formula else TOP_HERO, 2, 2), zip(*table_rows)):
                draw.rounded_rectangle(box, radius=14, fill=theme["card_bg"], outline=(51,65,85))
                x, y, right, bottom = box
                pitch = (bottom-y-20) // len(column)
                for i, value in enumerate(column):
                    top = y + 10 + i*pitch
                    draw_label((x+20,top,right-20,top+pitch-3), value, self.body_font, accent if i == 0 else white)
            supporting(bullets)
        elif comparison_formula or left_reference:
            supporting(bullets)
        elif (visual and layout_type == "concept_cards" and not (table_rows or equation or media)
              and draw_structure(img, visual, theme)):
            supporting(bullets)
        elif layout_type in CARD_LAYOUTS:
            primary = nodes or bullets
            if layout_type == "title_visual" and primary:
                cards(nodes or bullets[:1], TOP_HERO, min(4, len(nodes)) or 1, layout_type)
                supporting(bullets if nodes else bullets[1:])
            elif nodes or layout_type in ("timeline", "process_steps", "comparison_cards"):
                columns = len(primary) if len(primary) <= 4 else (len(primary)+1)//2
                cards(primary, TOP_HERO, max(1, columns), layout_type)
                if nodes:
                    supporting(bullets)
            elif layout_type == "summary_cards" and len(bullets) >= 2:
                cards(bullets[:2], TOP_HERO, 2, layout_type)
                supporting(bullets[2:])
            else:
                dense = any(len(b) > 95 for b in bullets)
                if not dense and len(bullets) <= 3:
                    cards(bullets, TOP_HERO, max(1, len(bullets)), layout_type)
                else:
                    cards(bullets, FULL_SAFE, 1 if dense else 2, layout_type)
        else:
            callout = not (has_code and reference_image) and len(bullets) >= 3 and len(bullets[-1]) <= 60
            if callout:
                cards(bullets[-1:], RIGHT_BOT_SAFE, 1)
            items = bullets[:-1] if callout else bullets
            cards(items, LEFT_MAIN, 1)

        if comparison_formula:
            draw_equation((60,105,695,415))

        # ── 3. Structured Diagram (Right Column, upper slot y=105..415) ──
        if has_visual_map and layout_type == "comparison_table" and table_rows:
            draw.rounded_rectangle((730, 105, 1220, 415), radius=14, fill=theme["card_bg"], outline=(51, 65, 85), width=1)
            draw.text((750, 116), "COMPARISON", fill=theme["accent"], font=self.cat_font)
            rows = table_rows
            columns = min(3, max(len(row) for row in rows))
            x0, y0, width, row_h = 746, 148, 458, min(62, 256 // len(rows))
            col_w = width / columns
            for ri, row in enumerate(rows):
                for ci in range(columns):
                    x1, y1 = x0 + ci * col_w, y0 + ri * row_h
                    x2, y2 = x0 + (ci + 1) * col_w, y1 + row_h
                    draw.rectangle((x1, y1, x2, y2), fill=theme["badge_bg"] if ri == 0 else theme["code_bg"], outline=(51, 65, 85), width=1)
                    value = row[ci] if ci < len(row) else ""
                    face, lines, step = fit_label(value, self.cat_font, col_w - 12, row_h - 6)
                    for li, line in enumerate(lines):
                        draw.text((x1 + 6, y1 + 3 + li * step), line, anchor="lt", fill=theme["text_white"], font=face)
        elif has_visual_map and layout_type == "equation" and equation:
            draw_equation(RIGHT_TOP)
        elif (has_visual_map and visual and native
              and (replacement := _semantic_panel(category, requested, nodes, visual, panel))):
            img.paste(replacement, panel[:2], replacement)
        elif has_visual_map:
            x, y, right, bottom = panel
            draw.rounded_rectangle(panel, radius=14, fill=theme["card_bg"])
            draw.text((x+16,y+10), layout_type.replace("_"," ").upper(), fill=accent, font=self.cat_font)
            zone = (x+14,y+40,right-14,bottom-12)

            def draw_node(box, label):
                draw.rounded_rectangle(box, radius=8, fill=theme["badge_bg"], outline=theme["accent"], width=2)
                x, y, right, bottom = box
                face, lines, step = fit_label(label, self.cat_font, right-x-12, bottom-y-6)
                top = (y + bottom - len(lines)*step) / 2
                for i, line in enumerate(lines):
                    draw.text(((x+right)/2, top+i*step), line, anchor="mt", fill=theme["text_white"], font=face)

            if layout_type in RELATION_LAYOUTS:
                # Row zero contains the table headings, as in comparison_table.
                labels = [value for row in table_rows[1:] for value in row]
            else:
                labels = nodes
            boxes, links = _diagram_geometry(layout_type, len(labels), zone)
            for source, target in links:
                _connector(draw, boxes[source], boxes[target], accent, layout_type != "concept_map")
            for rect, text in zip(boxes, labels):
                draw_node(rect, text)

        # ── 3b. Reference Image / Photo Slot (Right Column, upper slot y=105..415) ──
        if reference_image:
            try:
                with Image.open(reference_image) as source:
                    if left_reference:
                        slot = (60,105,695,415) if bullets else LEFT_MAIN
                    else:
                        slot = RIGHT_BOT_SAFE if has_code else RIGHT_TOP
                    x, y, right, bottom = slot
                    source = ImageOps.contain(source.convert("RGB"), (right-x-12,bottom-y-12))
                    draw.rounded_rectangle(slot, radius=14, fill=theme["card_bg"])
                    img.paste(source, ((x+right-source.width)//2, (y+bottom-source.height)//2))
            except (OSError, ValueError):
                pass

        # ── 4. Code Block Card (Right Column, upper slot y=105..415) ──
        if has_code:
            right_x = 730
            draw.rounded_rectangle([right_x, 105, 1220, 415], radius=14,
                                   fill=theme["card_bg"], outline=(51, 65, 85), width=1)

            # Code Header Badge
            code_badge_text = "CODE EXAMPLE"
            draw.rounded_rectangle([right_x + 20, 118, right_x + 160, 144], radius=4,
                                   fill=theme["badge_bg"], outline=theme["accent"], width=1)
            draw.text((right_x + 28, 123), code_badge_text, fill=theme["accent"], font=self.cat_font)

            # Monospace Code Container Box
            draw.rounded_rectangle([right_x + 20, 154, 1200, 400], radius=8,
                                   fill=theme["code_bg"], outline=(30, 41, 59), width=1)

            # Line numbers + Code Text
            code_y = 168
            visible = code_lines[:7]
            overflow = len(code_lines) > len(visible)
            if overflow:
                visible.append("...")
            code_width = 1200 - right_x - 68
            for line_num, line in enumerate(visible, 1):
                if draw.textlength(line, font=self.code_font) > code_width:
                    overflow = True
                    low, high = 0, len(line)
                    while low < high:
                        mid = (low + high + 1) // 2
                        if draw.textlength(line[:mid] + "...", font=self.code_font) <= code_width:
                            low = mid
                        else:
                            high = mid - 1
                    line = line[:low] + "..."
                # Line number in muted color
                draw.text((right_x + 28, code_y), str(line_num).rjust(2),
                          fill=theme["text_muted"], font=self.code_font)
                # Code text
                draw.text((right_x + 60, code_y), line,
                          fill=(226, 232, 240), font=self.code_font)
                code_y += 30
            if overflow:
                logging.warning("Code snippet exceeds available slide space")

        # ── 5. Presenter Video Frame Slot (Bottom-Right, y=435..660, non-overlapping) ──
        draw.rounded_rectangle([965, 435, 1220, 660], radius=14,
                               fill=theme["card_bg"], outline=(51, 65, 85), width=1)

        # ── 5. Bottom Accent Branding Bar ──
        draw.rectangle([0, 696, SLIDE_WIDTH, SLIDE_HEIGHT], fill=theme["accent"])

        # ── 6. Progress Indicator (bottom-right) ──
        if total_slides > 0:
            progress_text = f"{slide_number} / {total_slides}"
            progress_bbox = draw.textbbox((0, 0), progress_text, font=self.cat_font)
            pw = progress_bbox[2] - progress_bbox[0]
            # Draw on the accent bar
            draw.text((SLIDE_WIDTH - pw - 30, 699), progress_text,
                      fill=theme["bg"], font=self.cat_font)

        # ── 7. Topic Footer Watermark ──
        if topic_name:
            footer_text = topic_name.upper()
            face, lines, _ = fit_label(footer_text, self.cat_font, 1150-(pw if total_slides else 0), 17)
            draw.text((30, 699), lines[0], anchor="lt", fill=theme["bg"], font=face)

        # Save slide image file
        img.save(save_path, "JPEG", quality=95)
        return save_path


def get_image(chunk_queries: List[Dict[str, Any]] | Dict[str, Dict[str, Any]], timestamp: str, topic_name: str = "", search_service=None) -> List[str]:
    """
    Retrieve a validated scene image when available, with a generated Pillow slide fallback.
    Produces 1280x720 JPEG slide images in <timestamp>/images/seg_X.jpg.
    """
    save_dir = os.path.join(timestamp, "images")
    os.makedirs(save_dir, exist_ok=True)

    if isinstance(chunk_queries, dict):
        entries = list(chunk_queries.values())
        for chunk_id, entry in zip(chunk_queries.keys(), entries):
            entry.setdefault("chunk_id", chunk_id)
    else:
        entries = chunk_queries

    renderer = SlideCanvasRenderer()
    all_images: List[str] = []
    visual_manifest: list[dict] = []
    total_slides = len(entries)
    if (search_service is None and any(entry.get("image_search_enabled", True) for entry in entries)
            and os.environ.get("IMAGE_SEARCH_ENABLED", "true").casefold() not in {"0", "false", "no"}):
        from functions.image.image_providers import ImageSearchService
        search_service = ImageSearchService()

    # Extract topic_name from chunk_queries if not provided
    if not topic_name and entries:
        topic_name = entries[0].get("chunk_text", "")[:30] if entries[0].get("chunk_text") else ""

    print(f"\nGenerating {total_slides} dynamic 1280x720 slide(s)...")

    for idx, entry in enumerate(entries):
        chunk_id = entry["chunk_id"]
        category = entry.get("category", "INTRO_OVERVIEW")
        title = entry.get("title", "Tutorial Slide")
        bullets = entry.get("bullets", [])
        code_snippet = entry.get("code_snippet")
        visual_query = entry.get("visual_query") or f"{title} educational diagram"
        diagram_nodes = entry.get("diagram_nodes") or []
        layout_type = entry.get("layout_type") or "concept_cards"

        optional = {}
        if entry.get("semantic_visual") and semantic_slides_enabled():
            from functions.image.semantic_visual import validated_visual
            visual = validated_visual(entry["semantic_visual"], layout_type, diagram_nodes, category)
            if visual:
                optional["semantic_visual"] = visual

        file_path = os.path.join(save_dir, f"{chunk_id}.jpg")
        selected = None
        attribution = None
        search_data = {"query": visual_query, "candidate_count": 0, "attempt_count": 0,
                       "rejected": [], "source": None}
        search_started = time.monotonic()
        animated_media_path = None
        animated_media_type = None
        visual_type = entry.get("visual_type", "slide")

        if search_service is not None and entry.get("image_search_enabled", True):
            try:
                selected, attribution, query, attempts, rejected = search_service.find(
                    entry.get("chunk_text", ""), visual_query,
                    must_show=entry.get("must_show", ()),
                    must_not_show=entry.get("must_not_show", ()),
                    topic_name=topic_name,
                )
                search_data.update(query=query, attempt_count=attempts, rejected=rejected,
                                   candidate_count=int(attribution.get("candidate_count", 1)) if selected and attribution else 0)
                if attribution:
                    search_data["source"] = attribution
            except Exception as error:
                search_data["rejected"].append(f"provider error: {error}")
        retrieval_seconds = time.monotonic() - search_started
        render_started = time.monotonic()
        renderer.render_slide(
            title=title,
            category=category,
            bullets=bullets,
            code_snippet=code_snippet,
            save_path=file_path,
            slide_number=idx + 1,
            total_slides=total_slides,
            topic_name=topic_name,
            visual_query=visual_query,
            layout_type=layout_type,
            diagram_nodes=diagram_nodes,
            table_rows=entry.get("table_rows", []),
            equation=entry.get("equation", ""),
            reference_image=str(selected) if selected else None,
            **optional,
        )
        render_seconds = time.monotonic() - render_started

        scene_id = entry.get("scene_id")
        if scene_id is None:
            match = re.search(r"(\d+)$", str(chunk_id))
            scene_id = int(match.group(1)) if match else idx
        visual_manifest.append({
            "scene_id": int(scene_id),
            "scene_fingerprint": entry.get("scene_fingerprint"),
            "slide_sha256": file_sha256(file_path),
            "visual_type": visual_type,
            "media_type": "animated" if animated_media_path else "static",
            "animated_media_path": animated_media_path,
            "animated_media_type": animated_media_type,
            "visual_query": search_data["query"],
            "search_query_used": attribution.get("search_query") if attribution else None,
            "candidate_count": search_data["candidate_count"],
            "selected_image_path": file_path,
            "selected_image_source": attribution.get("provider") if (selected or animated_media_path) else "canvas",
            "similarity_score": attribution.get("semantic_score") if attribution else None,
            "quality_score": attribution.get("quality_score") if attribution else None,
            "required_feature_scores": attribution.get("required_feature_scores", {}) if attribution else {},
            "excluded_feature_scores": attribution.get("excluded_feature_scores", {}) if attribution else {},
            "source_url": attribution.get("page_url") if attribution else None,
            "asset_url": attribution.get("image_url") if attribution else None,
            "creator": attribution.get("creator") if attribution else None,
            "license_id": attribution.get("license_id") if attribution else None,
            "license_url": attribution.get("license_url") if attribution else None,
            "attribution": attribution.get("attribution") if attribution else None,
            "retrieved_at": attribution.get("retrieved_at") if attribution else None,
            "attempt_count": search_data["attempt_count"],
            "retrieval_latency_seconds": round(retrieval_seconds, 3),
            "slide_render_latency_seconds": round(render_seconds, 3),
            "rejected_candidates": search_data["rejected"],
            "fallback_used": not bool(selected or animated_media_path),
            "fallback_reason": "; ".join(search_data["rejected"]) if not (selected or animated_media_path) and search_data["rejected"] else ("image_search_disabled_for_scene" if not (selected or animated_media_path) and not entry.get("image_search_enabled", True) else ("no_candidate_passed_validation" if not (selected or animated_media_path) else None)),
            "title": title, "bullets": bullets, "category": category,
            "code_snippet": code_snippet,
            "layout_type": layout_type,
            "diagram_nodes": diagram_nodes,
            "table_rows": entry.get("table_rows", []), "equation": entry.get("equation", ""),
            "content_source": entry.get("content_source", "provided_slide_spec"),
            "image_search_used": bool(selected or animated_media_path),
            **optional,
        })

        print(f"  [OK] Saved slide [{chunk_id}]: {file_path}")
        all_images.append(file_path)

    with open(os.path.join(timestamp, "visual_manifest.json"), "w", encoding="utf-8") as manifest_file:
        json.dump(visual_manifest, manifest_file, indent=2)

    print(f"\n[OK] Total {len(all_images)} HD slides generated in {save_dir}")
    return all_images
