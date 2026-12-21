import json
import copy
import sys
import unittest
from unittest.mock import patch
import os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import semantic_animation_poc as poc


FIXTURES = Path(__file__).with_name("semantic_animation_fixtures")


def fixture(name):
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


class SemanticAnimationStabilizationTests(unittest.TestCase):
    def test_fixture_specs_validate(self):
        for path in FIXTURES.glob("*.json"):
            with self.subTest(path=path.name):
                poc.validate_semantic_spec(json.loads(path.read_text(encoding="utf-8")), 5)

    def test_explicit_rows_columns_and_crowded_process_layout(self):
        data = fixture("neural_network")
        positions, _ = poc._compute_layout(data)
        self.assertLess(positions["in1"]["cx"], positions["h1"]["cx"])
        self.assertLess(positions["h1"]["cx"], positions["out"]["cx"])
        self.assertNotEqual(positions["in1"]["cy"], positions["in2"]["cy"])
        crowded = {"layout": "process", "elements": [{"id": str(i), "kind": "box"} for i in range(9)], "steps": []}
        packed, _ = poc._compute_layout(crowded)
        self.assertGreater(len({p["cy"] for p in packed.values()}), 1)
        dijkstra = json.loads((Path(__file__).with_name("semantic_animation_regressions") / "02_dijkstra.json").read_text(encoding="utf-8"))
        placed, _ = poc._compute_layout(dijkstra)
        cells = [(p["cx"], p["cy"]) for p in placed.values() if "w" in p]
        self.assertEqual(len(cells), len(set(cells)))

    def test_cpu_moves_get_distinct_collision_free_slots(self):
        data = fixture("cpu_scheduling")
        positions, curves = poc._compute_layout(data)
        state = poc._initial_state(data, data["steps"], positions, curves)
        poc._finish_step_state(state, data["steps"][0], data, positions)
        during = poc._frame_state(data["steps"][1], state, data, positions, 0.5)
        moving, waiting = during["positions"]["p1"], during["positions"]["p2"]
        separated = abs(moving[0] - waiting[0]) >= (positions["p1"]["w"] + positions["p2"]["w"]) / 2 + 8 or abs(moving[1] - waiting[1]) >= (positions["p1"]["h"] + positions["p2"]["h"]) / 2 + 8
        self.assertTrue(separated or during["opacity"]["p1"] == 0)
        poc._finish_step_state(state, data["steps"][1], data, positions)
        poc._finish_step_state(state, data["steps"][2], data, positions)
        a, b = state["positions"]["p1"], state["positions"]["p2"]
        x_clear = abs(a[0] - b[0]) >= (positions["p1"]["w"] + positions["p2"]["w"]) / 2 + 8
        y_clear = abs(a[1] - b[1]) >= (positions["p1"]["h"] + positions["p2"]["h"]) / 2 + 8
        self.assertTrue(x_clear or y_clear)

    def test_scale_is_clamped_before_overlapping_neighbor(self):
        positions = {"a": {"cx": 150, "cy": 200, "w": 100, "h": 60, "corner_radius": 12}, "b": {"cx": 260, "cy": 200, "w": 100, "h": 60, "corner_radius": 12}}
        scaled = poc._scaled_positions(positions, {"positions": {"a": (150, 200), "b": (260, 200)}, "scales": {"a": 2, "b": 1}})
        self.assertLessEqual(scaled["a"]["w"], positions["a"]["w"])

    def test_curve_series_share_bounds_and_stay_inside_chart(self):
        data = fixture("multiple_chart_series")
        poc.validate_semantic_spec(data, 5)
        positions, pts = poc._compute_layout(data)
        self.assertEqual(positions["series_a"]["box"], positions["series_b"]["box"])
        self.assertTrue(all(positions["series_a"]["box"][0] <= x <= positions["series_a"]["box"][2] and positions["series_a"]["box"][1] <= y <= positions["series_a"]["box"][3] for x, y in pts["series_a"]))

    def test_fonts_are_reused_and_caches_are_bounded(self):
        self.assertIs(poc._load_fonts(), poc._load_fonts())
        self.assertLessEqual(poc._cached_node_layer.cache_info().maxsize, 64)
        self.assertLessEqual(poc._measure_text.cache_info().maxsize, 4096)

    def test_packet_pulse_action_normalizes_to_existing_edge_field(self):
        data = fixture("tcp_handshake")
        edge = next(e for e in data["elements"] if e["kind"] == "edge")
        data["steps"][0]["actions"].append({"type": "pulse_arrow", "target": edge["id"], "label": "SYN"})
        poc.validate_semantic_spec(data, 5)
        self.assertEqual(data["steps"][0]["pulse_arrow"]["arrow_id"], edge["id"])
        self.assertFalse(any(a["type"] == "pulse_arrow" for a in data["steps"][0]["actions"]))

    def test_original_failed_layouts_are_valid_or_return_structured_layout_failure(self):
        regressions = Path(__file__).with_name("semantic_animation_regressions")
        for name in ("04_round_robin.json", "07_photosynthesis.json"):
            data = json.loads((regressions / name).read_text(encoding="utf-8"))
            poc.validate_semantic_spec(data, 5)
            with self.subTest(name=name):
                try:
                    positions, curves = poc._compute_layout(data)
                    state = poc._initial_state(data, data["steps"], positions, curves)
                    for step in data["steps"]:
                        for action in step["actions"]:
                            if action["type"] == "move":
                                poc._movement(action["target"], action["to"], positions, state)
                except poc.SemanticSpecError as exc:
                    self.assertEqual(exc.stage, "layout")

    def test_table_updates_and_group_transforms(self):
        table_spec = fixture("power_bi_transform")
        positions, curves = poc._compute_layout(table_spec)
        state = poc._initial_state(table_spec, table_spec["steps"], positions, curves)
        poc._finish_step_state(state, table_spec["steps"][1], table_spec, positions)
        self.assertEqual(state["table_data"]["source"][1][0], "Ana")
        group_data = {"elements": [{"id": "g", "kind": "group", "children": ["a"]}, {"id": "a", "kind": "box"}], "steps": []}
        self.assertEqual(poc._expand_group_targets(["g"], {e["id"]: e for e in group_data["elements"]}), ["g", "a"])

    def test_visibility_numeric_labels_and_transform_groups(self):
        data = {"title": "State", "elements": [{"id": "g", "kind": "group", "children": ["value"], "visible": False}, {"id": "value", "kind": "badge", "label": "2", "visible": False}], "steps": [{"t_start": 0, "t_end": 5, "actions": [{"type": "appear", "targets": ["g", "value"]}, {"type": "update_label", "target": "value", "label": "10"}, {"type": "transform", "target": "g", "scale": 1.5}]}]}
        poc.validate_semantic_spec(data, 5)
        positions, curves = poc._compute_layout(data)
        before = poc._initial_state(data, data["steps"], positions, curves)
        self.assertFalse(before["visible"]["value"])
        middle = poc._frame_state(data["steps"][0], before, data, positions, 0.5)
        self.assertEqual(middle["labels"]["value"]["label"], "6")
        self.assertGreater(middle["scales"]["value"], 1)

    def test_circle_sublabel_is_inside_raster_layer(self):
        fonts = poc._load_fonts()
        layer = poc._make_node_layer("circle", 84, 84, 42, 2, poc.PALETTE["blue"], poc.PALETTE["cyan"], poc.PALETTE["text"], "node", "7", fonts["label"], fonts["sub"], poc.PALETTE["muted"])
        self.assertEqual(layer.size, (84, 84))
        self.assertGreater(len(set(layer.getchannel("A").crop((20, 52, 64, 82)).getdata())), 1)

    def test_table_highlight_draws_colored_border(self):
        data = fixture("power_bi_transform")
        positions, curves = poc._compute_layout(data)
        fonts = poc._load_fonts()
        state = poc._initial_state(data, data["steps"], positions, curves)
        state["highlights"]["source"] = "red"
        frame, _ = poc._render_step_base(data, data["steps"][0], {}, positions, curves, fonts, state)
        table = positions["source"]
        self.assertEqual(frame.getpixel((table["cx"] - table["w"] // 2, table["cy"] - table["h"] // 2)), poc.ACCENT_RGB["red"])

    def test_numeric_sublabel_updates_and_rollback_colors(self):
        data = fixture("dijkstra")
        positions, curves = poc._compute_layout(data)
        before = poc._initial_state(data, data["steps"], positions, curves)
        visual = poc._frame_state(data["steps"][1], before, data, positions, 1)
        self.assertEqual(visual["labels"]["c"], {"sublabel": "5"})
        original_dijkstra = json.loads((Path(__file__).with_name("semantic_animation_regressions") / "dijkstra_states_before.json").read_text(encoding="utf-8"))
        self.assertEqual(next(e for e in original_dijkstra["elements"] if e["id"] == "c")["sublabel"], "5")
        self.assertEqual(next(e for e in data["elements"] if e["id"] == "c")["sublabel"], "∞")
        self.assertEqual(next(a for a in data["steps"][1]["actions"] if a.get("type") == "update_label")["label"], "5")
        db = fixture("database_transaction")
        positions, curves = poc._compute_layout(db)
        before = poc._initial_state(db, db["steps"], positions, curves)
        visual = poc._frame_state(db["steps"][2], before, db, positions, 1)
        self.assertEqual(visual["highlights"]["commit"], "green")
        self.assertEqual(visual["highlights"]["rollback"], "red")
        original = json.loads((Path(__file__).with_name("semantic_animation_regressions") / "database_transaction_rollback_before.json").read_text(encoding="utf-8"))
        old = original["steps"][2]["actions"][-1]
        self.assertEqual(old["targets"], ["commit", "rollback"])

    def test_connector_geometry_cache_reuses_stable_edges(self):
        poc._connector_geometry.cache_clear()
        args = ((0, 0), (300, 0), (0, 0, 80, 60, 0), (300, 0, 80, 60, 0), 0, ())
        first = poc._connector_geometry(*args)
        second = poc._connector_geometry(*args)
        self.assertEqual(first, second)
        self.assertEqual(poc._connector_geometry.cache_info().hits, 1)

    def test_binary_search_moves_pointer_without_relocating_array_value(self):
        fixed = fixture("binary_search")
        original = json.loads((Path(__file__).with_name("semantic_animation_regressions") / "binary_search_value_moved_before.json").read_text(encoding="utf-8"))
        poc.validate_semantic_spec(original, 5)
        self.assertEqual(original["steps"][2]["actions"][0]["type"], "move")
        positions, curves = poc._compute_layout(original)
        before = poc._initial_state(original, original["steps"], positions, curves)
        during = poc._frame_state(original["steps"][2], before, original, positions, 0.5)
        moved = during["positions"]["n4"]
        self.assertNotEqual(moved, (positions["n4"]["cx"], positions["n4"]["cy"]))
        self.assertEqual(fixed["steps"][2]["pointer"]["from"], "n4")
        self.assertFalse(any(a.get("type") == "move" for a in fixed["steps"][2]["actions"]))

    def test_bad_references_and_overlapping_timeline_rejected(self):
        data = fixture("tcp_handshake")
        data["elements"][2]["src"] = "missing"
        with self.assertRaises(ValueError): poc.validate_semantic_spec(data, 5)
        data = fixture("gradient_descent")
        data["elements"].append({"id": "bad_edge", "kind": "edge", "src": "loss", "dst": "point"})
        with self.assertRaisesRegex(ValueError, "references missing src/dst"): poc.validate_semantic_spec(data, 5)
        data = fixture("tcp_handshake")
        data["steps"][1]["t_start"] = 1
        with self.assertRaises(ValueError): poc.validate_semantic_spec(data, 5)

    def test_strict_generation_schema_is_closed_and_excludes_point(self):
        schema = poc._semantic_output_schema()["json_schema"]
        self.assertTrue(schema["strict"])
        self.assertFalse(schema["schema"]["additionalProperties"])
        self.assertFalse(any("const" in node for node in self._schema_nodes(schema["schema"])))
        kinds = {kind for variant in schema["schema"]["properties"]["elements"]["items"]["anyOf"] for kind in variant["properties"]["kind"].get("enum", [])}
        self.assertNotIn("point", kinds)
        self.assertIn("rows", next(v for v in schema["schema"]["properties"]["elements"]["items"]["anyOf"] if "table" in v["properties"]["kind"].get("enum", []))["required"])

    @staticmethod
    def _schema_nodes(node):
        if isinstance(node, dict):
            yield node
            for value in node.values():
                yield from SemanticAnimationStabilizationTests._schema_nodes(value)
        elif isinstance(node, list):
            for value in node:
                yield from SemanticAnimationStabilizationTests._schema_nodes(value)

    def test_safe_scalar_target_normalization_and_legacy_specs(self):
        data = fixture("tcp_handshake")
        data["steps"][0]["actions"] = [{"type": "highlight", "target": ["client"], "color": "blue"}]
        poc.validate_semantic_spec(data, 5)
        self.assertEqual(data["steps"][0]["actions"][0]["target"], "client")
        partial_position = {"elements": [{"id": "x", "kind": "box", "row": None, "column": None}], "steps": []}
        poc._normalize_semantic_spec(partial_position)
        self.assertNotIn("row", partial_position["elements"][0])
        self.assertNotIn("column", partial_position["elements"][0])
        nullable = fixture("tcp_handshake")
        nullable["elements"][0]["label"] = None
        nullable["elements"][0]["sublabel"] = None
        nullable["elements"][2]["label"] = None
        nullable["steps"][0]["actions"] = [{"type": "transform", "target": "client", "scale": 1.1, "color": None, "field": "sublabel", "label": None}]
        poc.validate_semantic_spec(nullable, 5)
        self.assertEqual(nullable["elements"][0]["label"], "")
        self.assertEqual(nullable["elements"][0]["sublabel"], "")
        self.assertEqual(nullable["elements"][2]["label"], "")
        self.assertNotIn("color", nullable["steps"][0]["actions"][0])
        self.assertEqual(nullable["steps"][0]["actions"][0]["label"], "")
        positions, curves = poc._compute_layout(nullable)
        state = poc._initial_state(nullable, nullable["steps"], positions, curves)
        frame, _ = poc._render_step_base(nullable, nullable["steps"][0], {}, positions, curves, poc._load_fonts(), state)
        self.assertEqual(frame.size, (poc.WIDTH, poc.HEIGHT))
        regressions = Path(__file__).with_name("semantic_animation_regressions")
        for path in regressions.glob("*.json"):
            with self.subTest(path=path.name):
                poc.validate_semantic_spec(json.loads(path.read_text(encoding="utf-8")), 5)

    def test_previous_live_failure_patterns_are_rejected_cleanly(self):
        base = fixture("tcp_handshake")
        cases = {}
        missing_appear = copy.deepcopy(base)
        missing_appear["steps"][0]["actions"] = [{"type": "appear", "target": "missing"}]
        cases["Dijkstra missing appear target"] = missing_appear
        for name, action in (
            ("Photosynthesis invalid pulse target", {"type": "pulse_arrow", "target": "missing"}),
            ("Database Transactions invalid pulse target", {"type": "pulse_arrow", "target": "missing"}),
            ("Power BI missing dim target", {"type": "dim", "target": "missing"}),
            ("DNA Transcription invalid pulse target", {"type": "pulse_arrow", "target": "missing"}),
        ):
            spec = copy.deepcopy(base)
            spec["steps"][0]["actions"] = [action]
            cases[name] = spec
        unsupported = copy.deepcopy(base)
        unsupported["elements"][0]["kind"] = "point"
        cases["Supply and Demand unsupported point kind"] = unsupported
        missing_edge = copy.deepcopy(base)
        edge = next(element for element in missing_edge["elements"] if element["kind"] == "edge")
        edge.pop("dst")
        cases["edge endpoints"] = missing_edge
        for name, spec in cases.items():
            with self.subTest(name=name), self.assertRaises(ValueError):
                poc.validate_semantic_spec(spec, 5)
        for fixture_name, kind, required in (("power_bi_transform", "table", "rows"), ("gradient_descent", "curve", "points")):
            spec = fixture(fixture_name)
            next(element for element in spec["elements"] if element["kind"] == kind).pop(required)
            with self.subTest(name=fixture_name), self.assertRaises(ValueError):
                poc.validate_semantic_spec(spec, 5)

    def test_generation_uses_cerebras_strict_schema_and_legacy_settings(self):
        payload = json.dumps(fixture("tcp_handshake"))
        with patch("functions.script.llm_providers.invoke_with_fallback", return_value=payload) as invoke:
            result = poc.generate_semantic_spec("TCP", "A handshake", 5)
        self.assertEqual(result["title"], fixture("tcp_handshake")["title"])
        kwargs = invoke.call_args.kwargs
        self.assertEqual(kwargs["max_tokens"], 4000)
        self.assertEqual(kwargs["reasoning_effort"], "low")
        self.assertEqual(kwargs["response_format"], poc._semantic_output_schema())
        self.assertFalse(kwargs.get("json_mode", False))
        prompt = invoke.call_args.args[0][1].content
        self.assertIn("2-6 rectangular rows with 2-4 cells", prompt)
        self.assertIn("never a curve, path or axis", prompt)
        self.assertIn("prefer grid or process layout", prompt)

    def test_structured_provider_failure_is_not_retried(self):
        import functions.script.llm_providers as providers
        with patch.object(providers, "_resolve_cerebras_key", return_value="key"), patch.object(providers, "_resolve_gemini_key", return_value=None), patch.object(providers, "get_chat_model", side_effect=RuntimeError("bad schema")) as create:
            with self.assertRaisesRegex(ValueError, "All LLM providers failed"):
                providers.invoke_with_fallback([], response_format={"type": "json_schema"})
        create.assert_called_once()

    def test_opt_in_storyboard_schema_and_default_static_routing(self):
        from functions.script.storyboard_schema import storyboard_response_format
        from functions.visual.visual_routing import route_scene

        spec = fixture("tcp_handshake")
        scene = {
            "scene_id": 0, "key_concept": "TCP connection setup", "narration": "The client sends a request and the server responds before the connection is ready.",
            "visual_query": "TCP connection setup", "on_screen_text": "Three way handshake", "estimated_seconds": 5,
            "visual_type": "semantic_animation", "animation_spec": spec,
        }
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("SEMANTIC_ANIMATION_ENABLED", None)
            self.assertEqual(route_scene(scene).strategy, "pillow")
        with patch.dict(os.environ, {"SEMANTIC_ANIMATION_ENABLED": "true"}):
            self.assertEqual(route_scene(scene).strategy, "semantic_animation")

        response_format = storyboard_response_format(include_animation=True)
        self.assertEqual(response_format["type"], "json_schema")
        schema = response_format["json_schema"]["schema"]
        animation = schema["$defs"]["Scene"]["properties"]["animation_spec"]
        self.assertTrue(schema["additionalProperties"] is False)
        self.assertTrue(animation["anyOf"][0]["additionalProperties"] is False)
        self.assertNotIn("minItems", json.dumps(response_format))
        for node in self._schema_nodes(schema):
            if node.get("type") == "object":
                self.assertEqual(set(node["required"]), set(node["properties"]))
                self.assertFalse(node["additionalProperties"])

    def test_storyboard_generation_includes_animation_without_an_extra_call(self):
        from functions.script.langgraph_pipeline import generate_storyboard

        payload = {"title": "TCP", "scenes": [{
            "scene_id": 0, "key_concept": "TCP connection setup",
            "narration": "The client sends a request and the server responds before the connection is ready.",
            "visual_query": "TCP connection setup", "on_screen_text": "Three way handshake",
            "estimated_seconds": 5, "visual_type": "semantic_animation",
            "animation_spec": fixture("tcp_handshake"),
        }]}
        with patch.dict(os.environ, {"SEMANTIC_ANIMATION_ENABLED": "true"}), patch(
            "functions.script.langgraph_pipeline.invoke_with_fallback", return_value=json.dumps(payload)
        ) as invoke:
            result = generate_storyboard({"topic_name": "TCP", "script_text": "The client sends a request and the server responds."})
        self.assertIn("animation_spec", result["storyboard_json"])
        self.assertEqual(invoke.call_count, 1)
        self.assertEqual(invoke.call_args.kwargs["response_format"]["type"], "json_schema")
        self.assertEqual(invoke.call_args.kwargs["max_tokens"], 6000)
        self.assertEqual(invoke.call_args.kwargs["reasoning_effort"], "low")
        self.assertIn("at least two educational states", invoke.call_args.args[0][1].content)
        self.assertIn("visible=false", invoke.call_args.args[0][1].content)

        payload["scenes"][0]["visual_type"] = "pillow"
        payload["scenes"][0].pop("animation_spec")
        with patch.dict(os.environ, {"SEMANTIC_ANIMATION_ENABLED": "false"}), patch(
            "functions.script.langgraph_pipeline.invoke_with_fallback", return_value=json.dumps(payload)
        ) as invoke:
            generate_storyboard({"topic_name": "TCP", "script_text": "The client sends a request and the server responds."})
        self.assertEqual(invoke.call_count, 1)
        self.assertTrue(invoke.call_args.kwargs["json_mode"])
        self.assertEqual(invoke.call_args.kwargs["max_tokens"], 3500)
        self.assertIsNone(invoke.call_args.kwargs["reasoning_effort"])
        self.assertNotIn("response_format", invoke.call_args.kwargs)
        self.assertNotIn("Optional animation metadata", invoke.call_args.args[0][1].content)

    def test_storyboard_token_settings_are_shared_and_bounded(self):
        from functions.script.llm_providers import storyboard_generation_options

        self.assertEqual(storyboard_generation_options(False), {"max_tokens": 3500, "reasoning_effort": None})
        self.assertEqual(storyboard_generation_options(True), {"max_tokens": 6000, "reasoning_effort": "low"})

    def test_gemini_provider_receives_native_json_schema(self):
        from types import ModuleType, SimpleNamespace
        from functions.script import llm_providers as providers

        calls = {}

        class Chat:
            def __init__(self, **kwargs):
                calls["init"] = kwargs

            def bind(self, **kwargs):
                calls["bind"] = kwargs
                return self

        schema = {"type": "json_schema", "json_schema": {"schema": {"type": "object", "properties": {"ok": {"type": "boolean"}}}}}
        module = ModuleType("langchain_google_genai")
        module.ChatGoogleGenerativeAI = Chat
        with patch.object(providers, "_resolve_cerebras_key", return_value=None), \
             patch.object(providers, "_resolve_gemini_key", return_value="test-key"), \
             patch.dict(sys.modules, {"langchain_google_genai": module}):
            providers.get_chat_model(provider="gemini", max_tokens=6000, response_format=schema)
        self.assertEqual(calls["bind"]["response_mime_type"], "application/json")
        self.assertEqual(calls["bind"]["response_json_schema"], schema["json_schema"]["schema"])
        self.assertEqual(calls["init"]["max_output_tokens"], 6000)

    def test_failed_cerebras_request_falls_back_once_with_schema(self):
        from types import SimpleNamespace
        from functions.script import llm_providers as providers

        spec = fixture("tcp_handshake")
        content = json.dumps({"title": "TCP", "scenes": [{
            "scene_id": 0, "key_concept": "Connection setup", "narration": "The client sends a request and the server responds before the connection is ready.",
            "visual_query": "TCP connection setup", "on_screen_text": "Handshake", "estimated_seconds": 5,
            "visual_type": "semantic_animation", "animation_spec": spec,
        }]})
        cerebras = SimpleNamespace(invoke=unittest.mock.Mock(side_effect=RuntimeError("forced Cerebras failure")))
        gemini = SimpleNamespace(invoke=unittest.mock.Mock(return_value=SimpleNamespace(content=content)))
        with patch.object(providers, "_resolve_cerebras_key", return_value="c-key"), \
             patch.object(providers, "_resolve_gemini_key", return_value="g-key"), \
             patch.object(providers, "get_chat_model", side_effect=[cerebras, gemini]) as get_model:
            result = providers.invoke_with_fallback([], max_tokens=6000, response_format={"json_schema": {"schema": {}}}, reasoning_effort="low")
        from functions.script.storyboard_schema import Storyboard
        storyboard = Storyboard.model_validate_json(result)
        self.assertEqual(storyboard.scenes[0].animation_spec["title"], spec["title"])
        self.assertEqual(get_model.call_count, 2)
        self.assertEqual([call.kwargs["provider"] for call in get_model.call_args_list], ["cerebras", "gemini"])
        self.assertTrue(all(call.kwargs["max_tokens"] == 6000 for call in get_model.call_args_list))
        self.assertEqual(get_model.call_args_list[0].kwargs["reasoning_effort"], "low")

    def test_secondary_storyboard_generator_uses_same_opt_in_schema(self):
        from functions.script import create_storyboard_function as planner

        payload = {"title": "TCP", "scenes": [{
            "scene_id": 0, "key_concept": "TCP setup", "narration": "The client starts a connection and the server responds before data can be sent.",
            "visual_query": "TCP connection setup", "on_screen_text": "Handshake", "estimated_seconds": 5,
            "visual_type": "semantic_animation", "animation_spec": fixture("tcp_handshake"),
        }]}
        with patch.dict(os.environ, {"SEMANTIC_ANIMATION_ENABLED": "true"}), \
             patch.object(planner, "resolve_cerebras_api_key", return_value="test-key"), \
             patch.object(planner, "generate_cerebras_completion", return_value=json.dumps(payload)) as generate:
            result = planner.create_storyboard("TCP", "A client starts a connection and the server responds.")
        self.assertEqual(result.scenes[0].visual_type, "semantic_animation")
        self.assertEqual(generate.call_count, 1)
        self.assertEqual(generate.call_args.kwargs["response_format"]["type"], "json_schema")
        self.assertEqual(generate.call_args.kwargs["max_tokens"], 6000)
        self.assertEqual(generate.call_args.kwargs["reasoning_effort"], "low")

        payload["scenes"][0]["visual_type"] = "pillow"
        payload["scenes"][0].pop("animation_spec")
        with patch.dict(os.environ, {"SEMANTIC_ANIMATION_ENABLED": "false"}), \
             patch.object(planner, "resolve_cerebras_api_key", return_value="test-key"), \
             patch.object(planner, "generate_cerebras_completion", return_value=json.dumps(payload)) as generate:
            planner.create_storyboard("TCP", "A client starts a connection and the server responds.")
        self.assertEqual(generate.call_args.kwargs["max_tokens"], 3500)
        self.assertIsNone(generate.call_args.kwargs["reasoning_effort"])
        self.assertIsNone(generate.call_args.kwargs["response_format"])

    def test_cerebras_client_forwards_reasoning_effort_only_when_requested(self):
        from types import SimpleNamespace
        from functions.script import cerebras_client as client_module

        create = unittest.mock.Mock(return_value=SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="{}"))]))
        client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        with patch.object(client_module, "get_cerebras_client", return_value=client):
            client_module.generate_cerebras_completion("{}", model="gpt-oss-120b", max_tokens=6000, response_format={"type": "json_schema"}, reasoning_effort="low")
        self.assertEqual(create.call_args.kwargs["reasoning_effort"], "low")
        self.assertEqual(create.call_args.kwargs["max_tokens"], 6000)

        create.reset_mock()
        with patch.object(client_module, "get_cerebras_client", return_value=client):
            client_module.generate_cerebras_completion("{}", model="gpt-oss-120b", max_tokens=3500, json_mode=True)
        self.assertNotIn("reasoning_effort", create.call_args.kwargs)
        self.assertEqual(create.call_args.kwargs["max_tokens"], 3500)

    def test_secondary_gemini_fallback_gets_native_storyboard_schema(self):
        from types import ModuleType, SimpleNamespace
        from functions.script import create_storyboard_function as planner

        payload = {"title": "TCP", "scenes": [{
            "scene_id": 0, "key_concept": "TCP setup", "narration": "The client starts a connection and the server responds before data can be sent.",
            "visual_query": "TCP connection setup", "on_screen_text": "Handshake", "estimated_seconds": 5,
            "visual_type": "semantic_animation", "animation_spec": fixture("tcp_handshake"),
        }]}
        captured = []
        responses = [SimpleNamespace(text=json.dumps({"title": "TCP", "scenes": []})), SimpleNamespace(text=json.dumps(payload))]
        genai = ModuleType("google.genai")
        genai.Client = lambda **kwargs: SimpleNamespace(models=SimpleNamespace(
            generate_content=lambda **request: (captured.append(request) or responses.pop(0))
        ))
        types = ModuleType("google.genai.types")
        types.GenerateContentConfig = lambda **kwargs: kwargs
        google = ModuleType("google")
        google.__path__ = []
        google.genai = genai
        with patch.dict(os.environ, {"SEMANTIC_ANIMATION_ENABLED": "true"}), \
             patch.object(planner, "resolve_cerebras_api_key", return_value=None), \
             patch.object(planner, "_resolve_gemini_api_key", return_value="test-key"), \
             patch.dict(sys.modules, {"google": google, "google.genai": genai, "google.genai.types": types}):
            result = planner.create_storyboard("TCP", "A client starts a connection and the server responds.")
        self.assertNotEqual(result.scenes[0].visual_type, "semantic_animation")
        self.assertEqual(len(captured), 1)
        for request in captured:
            config = request["config"]
            self.assertEqual(config["max_output_tokens"], 6000)
            self.assertEqual(config["response_mime_type"], "application/json")
            self.assertIn("$defs", config["response_json_schema"])

    def test_visual_pipeline_falls_back_to_static_when_animation_fails(self):
        import os
        import tempfile
        from functions.script.langgraph_pipeline import _validated_visual_specs
        from functions.script.storyboard_schema import Scene, Storyboard
        from functions.visual.visual_artifacts import MediaInfo, load_visual_manifest
        from functions.visual.visual_renderer import render_all_visual_scenes

        scene = Scene(
            scene_id=0, key_concept="TCP connection setup",
            narration="The client sends a request and the server responds before the connection is ready.",
            visual_query="TCP connection setup", on_screen_text="Three way handshake", estimated_seconds=5,
            visual_type="semantic_animation", animation_spec=fixture("tcp_handshake"),
        )
        storyboard = Storyboard(title="TCP", scenes=[scene])
        media = MediaInfo(duration_seconds=5, width=1280, height=720, fps=25, codec="h264", pixel_format="yuv420p")

        with tempfile.TemporaryDirectory() as run_dir:
            Path(run_dir, "audio").mkdir()
            Path(run_dir, "images").mkdir()
            Path(run_dir, "audio", "seg_0.wav").write_bytes(b"audio")
            def write_slide(_scene, path, spec=None):
                Path(path).write_bytes(b"slide")
            def write_video(path, chunk_ids=None):
                output = Path(path, "image_videos", "seg_0.mp4")
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_bytes(b"video")

            with patch.dict(os.environ, {"SEMANTIC_ANIMATION_ENABLED": "true"}), \
                 patch("functions.visual.visual_renderer._render_semantic_scene", side_effect=ValueError("invalid layout")), \
                 patch("functions.visual.visual_renderer._render_scene_concept_slide", side_effect=write_slide), \
                 patch("functions.video.create_image_videos_function.create_image_videos", side_effect=write_video), \
                 patch("functions.visual.visual_renderer.probe_visual_video", return_value=media):
                paths = render_all_visual_scenes(run_dir, storyboard, _validated_visual_specs(storyboard))

            manifest = load_visual_manifest(run_dir)
            self.assertEqual(len(paths), 1)
            self.assertEqual(manifest.scenes[0].actual_strategy, "pillow")
            self.assertIn("Animation fallback", manifest.scenes[0].fallback_reason)
            self.assertEqual(manifest.scenes[0].status, "accepted")


if __name__ == "__main__":
    unittest.main()
