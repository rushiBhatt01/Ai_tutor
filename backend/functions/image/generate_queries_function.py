import os
import json
import random
from typing import List, Dict, Any, Optional
from dotenv import load_dotenv

from functions.script.cerebras_client import (
    resolve_cerebras_api_key,
    generate_cerebras_completion,
    strip_markdown_code_fences,
    CEREBRAS_DEFAULT_MODEL,
)


from functions.visual.visual_routing import semantic_slides_enabled
from slide_utils import DIAGRAM_LAYOUTS, SLIDE_LAYOUTS, limited, slide_layout


def resolve_gemini_api_key() -> Optional[str]:
    """Retrieve Gemini API key from env or apikeys.json."""
    load_dotenv()
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        keys_file = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "apikeys.json"))
        if os.path.exists(keys_file):
            try:
                with open(keys_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    keys = data.get("api_keys", [])
                    if keys:
                        api_key = random.choice(keys)
            except Exception as e:
                print(f"Warning loading apikeys.json: {e}")
    return api_key


def _semantic_response_format(roles):
    """Use only the documented Cerebras strict schema subset."""
    def array(items):
        return {"type": "array", "items": items}

    def obj(properties, *required):
        return {"type": "object", "properties": properties, "required": list(required),
                "additionalProperties": False}

    string = {"type": "string"}
    integer = {"type": "integer"}
    strings = array(string)

    def choice(kind, fields, *required):
        return obj({"kind": {"type": "string", "enum": [kind]}, **fields}, "kind", *required)

    visual = {"anyOf": [
        choice("none", {"layout_type": {"type": "string", "enum": sorted(SLIDE_LAYOUTS)}}),
        choice("array", {"items": strings, "focus": array(integer)}, "items"),
        choice("matrix", {"rows": array(strings), "row_labels": strings,
                          "column_labels": strings, "focus": array(array(integer))}, "rows"),
        *(choice(kind, {"icon_roles": array({"type": "string", "enum": roles})}, "icon_roles")
          for kind in ("process", "concept")),
    ]}
    slide = obj({"scene_id": integer, "title": string, "bullets": strings,
                 "diagram_nodes": strings, "table_rows": array(strings), "equation": string,
                 "visual": visual}, "scene_id", "title", "bullets", "visual")
    return {"type": "json_schema", "json_schema": {"name": "semantic_slide_plan", "strict": True,
                                                    "schema": obj({"slides": array(slide)}, "slides")}}


def _planner_semantic_visual(item, layout, nodes):
    """Translate planner-only icon_roles without changing the cached visual format."""
    spec = item.get("semantic_visual")
    kind = {"flowchart": "process", "concept_map": "concept"}.get(layout)
    if "icon_roles" in item:
        if spec is not None or kind is None:
            return None
        spec = {"version": 3, "kind": kind, "roles": item["icon_roles"]}
    if kind is None or not isinstance(spec, dict) or spec.get("kind") != kind:
        return spec

    roles = spec.get("roles")
    raw_nodes = item.get("diagram_nodes")
    if (not isinstance(roles, list) or not isinstance(raw_nodes, list)
            or not 3 <= len(roles) == len(nodes) == len(raw_nodes) <= 5):
        return None
    ordered = []
    for role, node in zip(roles, nodes):
        if isinstance(role, dict):
            # A redundant label must match this exact node. Never guess an order or role.
            if set(role) != {"role", "label"} or role["label"] != node:
                return None
            role = role["role"]
        ordered.append(role)
    return {**spec, "roles": ordered}


def _explicit_semantic_visual(item, layout, nodes):
    """Keep the stable layout unless the explicit visual validates."""
    if "visual" not in item:
        return _planner_semantic_visual(item, layout, nodes), layout
    visual = item["visual"]
    if (not isinstance(visual, dict) or "icon_roles" in item or "semantic_visual" in item):
        return None, layout
    kind = visual.get("kind")
    if kind in ("array", "matrix") and layout == "concept_cards" and "version" not in visual:
        return {**visual, "version": 1}, layout
    if kind not in ("process", "concept") or set(visual) != {"kind", "icon_roles"}:
        return None, layout
    target = "flowchart" if kind == "process" else "concept_map"
    if (layout == "process_steps" and kind == "process"
            and not (item.get("table_rows") or item.get("equation"))):
        # Ordered process cards and a linear flowchart use the same supplied sequence.
        layout = target
    if layout != target:
        return None, layout
    return _planner_semantic_visual({**item, "icon_roles": visual["icon_roles"]}, layout, nodes), layout


def generate_storyboard_slide_specs(
    topic_name: str,
    scenes: list,
    categories: List[str] | None = None,
) -> Dict[int, Dict[str, Any]]:
    """Generate concise slide copy and diagram plans for all scenes in one API call."""
    if not scenes:
        return {}

    categories = categories or ["KEY_CONCEPTS"] * len(scenes)
    scene_payload = [
        {
            "scene_id": scene.scene_id,
            "category": categories[idx],
            "key_concept": scene.key_concept,
            "visual_intent": scene.visual_query,
            "narration": scene.narration,
        }
        for idx, scene in enumerate(scenes)
    ]
    enabled = semantic_slides_enabled()
    budget = 3000 if enabled else 2400
    if enabled:
        from functions.image.semantic_visual import ROLES, baseline_labels, validated_visual
        guidance = (
            'Each slide requires one "visual" object. Use kind none for prose, overview, summary, comparison or uncertain roles. '
            'Only none permits visual.layout_type: timeline for dates, cycle for loops, comparison_table, equation, '
            'flowchart for ordered steps, concept_map for a hub, semantic_triple, process_steps or '
            'cause_effect/architecture_diagram with explicit table_rows headed Source, Relation, Target. '
            'For eligible data choose array with items (2-8 strings) or matrix with rows (2-4 by 2-4 strings). Copy exact values, signs, '
            'row_labels and column_labels when supplied, without diagram_nodes. Only include focus for stated highlights '
            '(up to two zero-based indices or [row,column] pairs). Keep required explanatory bullets. '
            'For 3-5 explicit diagram_nodes use process (ordered steps) or concept (center then related nodes), '
            'with one visual.icon_roles entry per node: ' + ", ".join(ROLES) + '. Files use document, requesting devices client, '
            'tabular results table, persistent storage data_store, explicit choices decision, ordinary actions process.\n'
        )
        example = ('{"slides":[{"scene_id":0,"title":"Request path","bullets":["Client sends request",'
                   '"Network carries request","Worker handles request"],"diagram_nodes":["Client","Network","Worker"],'
                   '"visual":{"kind":"process","icon_roles":["client","network","compute"]}}]}')
    else:
        guidance = (
            "Use concept_cards for independent points, timeline for dated milestones, process_steps for simple sequences. Other layouts: flowchart, cycle, concept_map, semantic_triple, comparison_table, equation. Use comparison_table only for explicit comparisons, equation only when a meaningful formula appears in the narration, semantic_triple for entity relationships, flowchart for ordered steps, cycle for a repeating loop, "
            "and concept_map for a central concept and its related labels. For explicit causal or architecture relationships use cause_effect or architecture_diagram with table_rows containing the exact header Source, Relation, Target followed by factual subject, relationship, object rows. Otherwise use concept_cards. Do not use flowcharts on every slide; reserve them for real sequences.\n"
            "For architecture, prefer a flowchart when showing a sequence.\n"
        )
        example = ('{"slides":[{"scene_id":0,"title":"...","bullets":["..."],"layout_type":"flowchart",'
                   '"diagram_nodes":["..."],"table_rows":[["Aspect","A","B"]],"equation":"..."}]}')
    prompt = (
        f"Create one PowerPoint-style slide specification for each scene in a tutorial about '{topic_name}'.\n"
        "The spoken narration is for audio only. Do not copy sentences from it onto slides.\n"
        "Write for scanning: each title is at most 6 words. Use short, informative phrases, not narration sentences.\n"
        "For INTRO_OVERVIEW, KEY_CONCEPTS, and SUMMARY_CONCLUSION slides, provide 3 to 6 informative bullets, each at most 10 words.\n"
        "For other slides, provide 2 to 6 bullets, each at most 8 words.\n"
        f"{guidance}"
        "For diagrams, process_steps and timeline give 3 to 8 diagram_nodes, retaining every named stage. For comparison_table supply a header and data rows (6 rows total). For equation supply the complete formula. Each node is a concrete label of at most 4 words. "
        "For flowcharts, nodes are process steps; for cycles, nodes are loop stages; for concept maps, the first node is central.\n"
        "Use plain text only. Do not include emoji, arrows, bullets, decorative glyphs, or unusual symbols.\n"
        "Use only facts supported by each scene. Keep each slide distinct from its neighbors.\n"
        f"Return strict JSON with this shape: {example}\n"
        f"Create exactly {len(scenes)} slides, preserving scene IDs and order.\n\n"
        f"SCENES:\n{json.dumps(scene_payload, ensure_ascii=False)}"
    )

    def normalize(raw_text: str) -> Dict[int, Dict[str, Any]]:
        payload = json.loads(strip_markdown_code_fences(raw_text))
        items = payload.get("slides") if isinstance(payload, dict) else None
        if not isinstance(items, list) or len(items) != len(scenes):
            raise ValueError("Slide planner must return exactly one slide per scene")

        expected_ids = {scene.scene_id for scene in scenes}
        category_by_id = {item["scene_id"]: item["category"] for item in scene_payload}
        normalized = {}
        for item in items:
            scene_id = item.get("scene_id")
            if scene_id not in expected_ids or scene_id in normalized:
                raise ValueError("Slide planner returned missing, duplicate, or unknown scene IDs")

            def concise(value: Any, words: int) -> str:
                return " ".join(str(value or "").replace("\n", " ").split()[:words]).strip()

            layout = slide_layout(item.get("layout_type"))
            # Only the new wire format derives layout. Legacy rows keep their explicit contract.
            if enabled and "layout_type" not in item and "visual" in item:
                selection = item["visual"] if isinstance(item["visual"], dict) else {}
                kind = selection.get("kind")
                layout = "concept_cards"
                hint = selection.get("layout_type")
                if kind == "none" and isinstance(hint, str) and hint in SLIDE_LAYOUTS:
                    layout = hint
                elif item.get("table_rows") or item.get("equation"):
                    layout = "comparison_table" if item.get("table_rows") else "equation"
                elif kind in ("process", "concept"):
                    layout = "flowchart" if kind == "process" else "concept_map"
            category = category_by_id[scene_id]
            raw_bullets = item.get("bullets", [])
            raw_nodes = item.get("diagram_nodes", [])
            if not isinstance(raw_bullets, list):
                raise ValueError(f"Slide {scene_id} bullets must be an array")
            detailed_categories = {"INTRO_OVERVIEW", "KEY_CONCEPTS", "SUMMARY_CONCLUSION"}
            minimum_bullets = 3 if category in detailed_categories else 2
            bullets = limited([v.strip() for v in raw_bullets if isinstance(v, str) and v.strip()], 6, "bullets")
            nodes = limited([v.strip() for v in raw_nodes if isinstance(v, str) and v.strip()], 8, "nodes") if isinstance(raw_nodes, list) else []
            table_rows = item.get("table_rows", [])
            if not isinstance(table_rows, list):
                table_rows = []
            table_rows = [
                [str(cell).strip() for cell in row[:3]] for row in limited(table_rows, 6, "rows")
                if isinstance(row, list) and len(row) >= 2
                and all(isinstance(cell, (str, int, float)) and str(cell).strip() for cell in row[:3])
            ]
            equation = item.get("equation")
            equation = equation.strip() if isinstance(equation, str) else ""
            if layout == "comparison_table" or (layout == "comparison_cards" and table_rows):
                valid = len(table_rows) >= 2 and all(len(row) == len(table_rows[0]) for row in table_rows)
            elif layout == "equation":
                valid = bool(equation)
            else:
                valid = layout not in DIAGRAM_LAYOUTS or len(nodes) >= 3
            if len(bullets) < minimum_bullets or not valid:
                raise ValueError(f"Slide {scene_id} lacks bullets or required {layout} metadata")
            normalized[scene_id] = {
                "title": concise(item.get("title"), 6) or f"{topic_name} key idea",
                "bullets": bullets,
                "category": category,
                "layout_type": layout,
                "diagram_nodes": nodes,
                "table_rows": table_rows,
                "equation": equation,
                "content_source": "llm_slide_planner",
            }
            if enabled:
                candidate, target_layout = _explicit_semantic_visual(item, layout, nodes)
                visual = validated_visual(candidate, target_layout, nodes, category)
                if visual:
                    normalized[scene_id]["layout_type"] = target_layout
                    normalized[scene_id]["semantic_visual"] = visual
                    if not nodes:
                        normalized[scene_id]["diagram_nodes"] = baseline_labels(visual)
        return normalized

    cerebras_key = resolve_cerebras_api_key()
    if cerebras_key:
        try:
            raw_text = generate_cerebras_completion(
                prompt=prompt,
                system_prompt="You design concise visual teaching slides and return valid JSON only.",
                model=CEREBRAS_DEFAULT_MODEL,
                temperature=0.2,
                max_tokens=budget,
                json_mode=True,
                api_key=cerebras_key,
                **({"reasoning_effort": "low", "response_format": _semantic_response_format(ROLES)}
                   if enabled and CEREBRAS_DEFAULT_MODEL == "gpt-oss-120b" else {}),
            )
            if raw_text:
                return normalize(raw_text)
        except Exception as error:
            print(f"⚠️ Cerebras slide planning failed: {error}. Trying Gemini fallback.")

    gemini_key = resolve_gemini_api_key()
    if gemini_key:
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=gemini_key)
            response = client.models.generate_content(
                model="gemini-2.5-flash-lite",
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.2,
                    max_output_tokens=budget,
                    response_mime_type="application/json",
                ),
            )
            if response.text:
                return normalize(response.text)
        except Exception as error:
            print(f"⚠️ Gemini slide planning failed: {error}. Using concise deterministic slides.")

    fallback_specs = {}
    for idx, scene in enumerate(scenes):
        category = categories[idx]
        # Required features are independent labels, not evidence of a sequence.
        nodes = limited([v.strip() for v in (getattr(scene, "must_show", None) or []) if isinstance(v, str) and v.strip()], 8, "nodes")
        title = (getattr(scene, "on_screen_text", "") or "").strip() or scene.key_concept or topic_name
        points = [scene.key_concept, getattr(scene, "learning_objective", "")]
        fallback_specs[scene.scene_id] = {
            "title": title,
            "bullets": [v for v in points if v and v != title] or ([] if nodes else [scene.narration]),
            "layout_type": "concept_cards",
            "category": category,
            "diagram_nodes": nodes,
            "table_rows": [],
            "equation": "",
            "content_source": "deterministic_fallback",
        }
    return fallback_specs
