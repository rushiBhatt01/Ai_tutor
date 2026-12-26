"""
Unit and integration tests for LangGraph Script Generation Pipeline.

Validates:
1. Pipeline state schema and routing logic
2. Topic classification (technical vs general)
3. Technical vs general script generation
4. Storyboard generation and fallback resiliency
5. LangGraph graph compilation and visual planning
"""

import os
import sys
import json
import pytest
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from functions.script.langgraph_pipeline import (
    PipelineState,
    classify_topic,
    generate_technical_script,
    generate_general_script,
    generate_storyboard,
    plan_visuals,
    route_by_topic_type,
    build_script_graph,
    run_script_pipeline,
)
from functions.script.storyboard_schema import Storyboard, Scene


# ─────────────────────────────────────────────────────────────────────────────
# 1. Routing Logic Tests
# ─────────────────────────────────────────────────────────────────────────────

class TestRoutingLogic:
    def test_route_technical_topic(self):
        state = {
            "topic_name": "Breadth First Search",
            "is_technical": True,
            "topic_type": "bfs",
        }
        route = route_by_topic_type(state)
        assert route == "generate_technical_script"

    def test_route_general_topic(self):
        state = {
            "topic_name": "World War II",
            "is_technical": False,
            "topic_type": "general",
        }
        route = route_by_topic_type(state)
        assert route == "generate_general_script"

    def test_route_missing_flag_defaults_to_general(self):
        state = {"topic_name": "Something"}
        route = route_by_topic_type(state)
        assert route == "generate_general_script"


# ─────────────────────────────────────────────────────────────────────────────
# 2. Topic Classification Tests
# ─────────────────────────────────────────────────────────────────────────────

class TestTopicClassification:
    @patch("functions.langgraph_pipeline.invoke_with_fallback")
    def test_classify_technical_success(self, mock_invoke):
        mock_invoke.return_value = '{"is_technical": true, "topic_type": "bfs"}'
        state = {"topic_name": "Breadth-First Search Algorithm"}
        result = classify_topic(state)
        assert result["is_technical"] is True
        assert result["topic_type"] == "bfs"

    @patch("functions.langgraph_pipeline.invoke_with_fallback")
    def test_classify_general_success(self, mock_invoke):
        mock_invoke.return_value = '{"is_technical": false, "topic_type": "general"}'
        state = {"topic_name": "History of Coffee"}
        result = classify_topic(state)
        assert result["is_technical"] is False
        assert result["topic_type"] == "general"

    @patch("functions.langgraph_pipeline.invoke_with_fallback")
    def test_classify_llm_failure_falls_back_to_regex(self, mock_invoke):
        mock_invoke.side_effect = RuntimeError("API unavailable")
        state = {"topic_name": "Breadth First Search (BFS)"}
        result = classify_topic(state)
        # Should fall back to regex detection in create_script_function
        assert result["is_technical"] is True
        assert result["topic_type"] == "bfs"


# ─────────────────────────────────────────────────────────────────────────────
# 3. Storyboard Generation Tests
# ─────────────────────────────────────────────────────────────────────────────

class TestStoryboardGeneration:
    @patch("functions.langgraph_pipeline.invoke_with_fallback")
    def test_generate_storyboard_success(self, mock_invoke):
        valid_storyboard = {
            "title": "BFS Tutorial",
            "scenes": [
                {
                    "scene_id": 0,
                    "key_concept": "Intro",
                    "narration": "Welcome to Breadth First Search.",
                    "visual_query": "graph diagram",
                    "on_screen_text": "BFS Intro",
                    "estimated_seconds": 10,
                    "visual_type": "slide",
                },
                {
                    "scene_id": 1,
                    "key_concept": "Walkthrough",
                    "narration": "Watch the node queue expand level by level.",
                    "visual_query": "BFS traversal steps",
                    "on_screen_text": "Level by Level",
                    "estimated_seconds": 15,
                    "visual_type": "slide",
                },
            ],
        }
        mock_invoke.return_value = json.dumps(valid_storyboard)

        state = {
            "topic_name": "BFS",
            "script_text": "Welcome to BFS. Watch the node queue expand level by level.",
            "is_technical": True,
        }

        result = generate_storyboard(state)
        sb = Storyboard.model_validate_json(result["storyboard_json"])
        assert len(sb.scenes) == 2
        assert sb.scenes[0].visual_type == "slide"
        assert sb.scenes[1].visual_type == "slide"

    @patch("functions.langgraph_pipeline.invoke_with_fallback")
    def test_generate_storyboard_fallback_produces_valid_slides(self, mock_invoke):
        mock_invoke.side_effect = Exception("LLM failure")
        state = {
            "topic_name": "BFS Traversal",
            "script_text": "Sentence one is intro. Sentence two is walkthrough. Sentence three is conclusion.",
            "is_technical": True,
        }

        result = generate_storyboard(state)
        sb = Storyboard.model_validate_json(result["storyboard_json"])
        assert len(sb.scenes) > 0
        assert all(s.visual_type in {"pillow", "web_image", "hybrid_image"} for s in sb.scenes)

        planned = plan_visuals(result)
        assert len(planned["visual_plan"]) == len(sb.scenes)
        assert len(planned["visual_specs"]) == len(sb.scenes)


# ─────────────────────────────────────────────────────────────────────────────
# 4. Graph Compilation Test
# ─────────────────────────────────────────────────────────────────────────────

class TestGraphStructure:
    def test_build_script_graph_compiles(self):
        compiled = build_script_graph()
        assert compiled is not None
        # Check that nodes exist in compiled graph
        node_keys = list(compiled.nodes.keys())
        for expected in ["classify_topic", "generate_technical_script", "generate_general_script", "generate_storyboard", "plan_visuals"]:
            assert expected in node_keys
