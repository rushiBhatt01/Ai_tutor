"""
Unit and integration tests for Cerebras AI migration (lowest credit model: llama3.1-8b).
"""

import json
import os
import sys
from unittest.mock import MagicMock, patch
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from functions.script.cerebras_client import (
    resolve_cerebras_api_key,
    get_cerebras_client,
    generate_cerebras_completion,
    strip_markdown_code_fences,
    CEREBRAS_DEFAULT_MODEL,
)
from functions.script.create_script_function import create_script, sanitize_script_for_tts
from functions.script.create_storyboard_function import create_storyboard
from functions.script.storyboard_schema import Storyboard


def test_cerebras_configured_model():
    assert CEREBRAS_DEFAULT_MODEL == "gpt-oss-120b"


def test_strip_markdown_code_fences():
    raw_with_fences = "```json\n{\"title\": \"Test\", \"scenes\": []}\n```"
    cleaned = strip_markdown_code_fences(raw_with_fences)
    assert cleaned == '{"title": "Test", "scenes": []}'

    plain = '{"title": "No fences"}'
    assert strip_markdown_code_fences(plain) == plain


def test_resolve_cerebras_api_key(monkeypatch):
    monkeypatch.setenv("CEREBRAS_API_KEY", "csk-test-token-12345")
    assert resolve_cerebras_api_key() == "csk-test-token-12345"


def test_create_script_with_cerebras(monkeypatch):
    monkeypatch.setenv("CEREBRAS_API_KEY", "csk-test-token-12345")
    mock_script_output = (
        "Welcome to this quick tutorial on Docker Containers. "
        "Docker allows developers to package applications and dependencies into isolated environments. "
        "Think of it like a standardized shipping container for your software. "
        "Start containerizing today. Sincerely, Tutor."
    )

    with patch("functions.create_script_function.generate_cerebras_completion", return_value=mock_script_output) as mock_gen:
        script = create_script(
            topic_name="Docker",
            level_of_explanation="beginner",
            age="20",
            creativity_level=5,
            humour_level=4,
            character_name="Tutor",
        )

        assert mock_gen.called
        assert mock_gen.call_args.kwargs["model"] == "gpt-oss-120b"
        assert "Docker" in script
        assert "Sincerely, Tutor." in script


def test_create_storyboard_with_cerebras(monkeypatch):
    monkeypatch.setenv("CEREBRAS_API_KEY", "csk-test-token-12345")
    valid_storyboard_json = json.dumps({
        "title": "Docker Containers Explained",
        "scenes": [
            {
                "scene_id": 0,
                "key_concept": "Introduction to Containers",
                "narration": "Docker packages applications into standardized units called containers.",
                "visual_query": "Docker container software shipping architecture diagram",
                "on_screen_text": "What is Docker?",
                "estimated_seconds": 15
            },
            {
                "scene_id": 1,
                "key_concept": "Container Isolation",
                "narration": "Containers isolate libraries and runtime environments on the host system.",
                "visual_query": "Operating system virtualization vs container diagram",
                "on_screen_text": "Lightweight Isolation",
                "estimated_seconds": 20
            },
            {
                "scene_id": 2,
                "key_concept": "Deployment Workflow",
                "narration": "Deploy your containerized apps seamlessly across any cloud infrastructure.",
                "visual_query": "Cloud infrastructure container deployment workflow",
                "on_screen_text": "Deploy Anywhere",
                "estimated_seconds": 18
            }
        ]
    })

    with patch("functions.create_storyboard_function.generate_cerebras_completion", return_value=valid_storyboard_json) as mock_gen:
        storyboard = create_storyboard("Docker Containers", "Docker packages applications into standardized units.")
        
        assert isinstance(storyboard, Storyboard)
        assert len(storyboard.scenes) == 3
        assert storyboard.title == "Docker Containers Explained"
        assert mock_gen.called
        assert mock_gen.call_args.kwargs["model"] == "gpt-oss-120b"


def test_create_storyboard_cerebras_repair_on_invalid_json(monkeypatch):
    monkeypatch.setenv("CEREBRAS_API_KEY", "csk-test-token-12345")
    bad_json = json.dumps({"title": "Bad", "scenes": [{"scene_id": 99}]})  # Non-contiguous / missing fields
    good_json = json.dumps({
        "title": "Repaired Storyboard",
        "scenes": [
            {
                "scene_id": 0,
                "key_concept": "Concept 1",
                "narration": "First scene narration text.",
                "visual_query": "Diagram for scene 1",
                "on_screen_text": "Scene 1",
                "estimated_seconds": 15
            },
            {
                "scene_id": 1,
                "key_concept": "Concept 2",
                "narration": "Second scene narration text.",
                "visual_query": "Diagram for scene 2",
                "on_screen_text": "Scene 2",
                "estimated_seconds": 15
            },
            {
                "scene_id": 2,
                "key_concept": "Concept 3",
                "narration": "Third scene narration text.",
                "visual_query": "Diagram for scene 3",
                "on_screen_text": "Scene 3",
                "estimated_seconds": 15
            }
        ]
    })

    with patch("functions.create_storyboard_function.generate_cerebras_completion", side_effect=[bad_json, good_json]) as mock_gen:
        storyboard = create_storyboard("Docker", "Script text for test.")
        
        assert isinstance(storyboard, Storyboard)
        assert len(storyboard.scenes) == 3
        assert storyboard.title == "Repaired Storyboard"
        assert mock_gen.call_count == 2


