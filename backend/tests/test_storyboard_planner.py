"""
Unit tests for Story 2.1: Storyboard Schema & LLM Planner Function.

Tests cover:
  - Pydantic schema validation (valid, missing fields, non-contiguous IDs)
  - Deterministic fallback storyboard generation
  - LLM planner with mocked responses (success, validation failure, repair)
"""

import json
import sys
import os
import pytest
from unittest.mock import patch, MagicMock
from pydantic import ValidationError

# Ensure backend is on the path so `functions.*` imports resolve
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from functions.script.storyboard_schema import Scene, Storyboard
from functions.script.create_storyboard_function import (
    generate_fallback_storyboard,
    create_storyboard,
    _parse_and_validate,
)


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# 1. Schema Validation Tests
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€


class TestSceneModel:
    """Tests for the Scene Pydantic model."""

    def test_valid_scene(self):
        scene = Scene(
            scene_id=0,
            key_concept="What is Docker",
            narration="Docker is a platform for building and running containerized applications. It simplifies deployment.",
            visual_query="Docker container architecture diagram",
            on_screen_text="What is Docker?",
            estimated_seconds=15,
        )
        assert scene.scene_id == 0
        assert scene.key_concept == "What is Docker"
        assert scene.estimated_seconds == 15

    def test_scene_id_negative_rejected(self):
        with pytest.raises(ValidationError):
            Scene(
                scene_id=-1,
                key_concept="Bad ID",
                narration="This scene has an invalid negative scene ID value.",
                visual_query="error diagram",
                on_screen_text="Error",
                estimated_seconds=10,
            )

    def test_narration_too_short_rejected(self):
        with pytest.raises(ValidationError):
            Scene(
                scene_id=0,
                key_concept="Short narration test",
                narration="Too short.",  # < 20 chars
                visual_query="some query",
                on_screen_text="Short",
                estimated_seconds=5,
            )

    def test_estimated_seconds_out_of_bounds(self):
        with pytest.raises(ValidationError):
            Scene(
                scene_id=0,
                key_concept="Duration test",
                narration="This narration is long enough to pass the minimum length check.",
                visual_query="duration diagram",
                on_screen_text="Duration",
                estimated_seconds=200,  # > 90
            )


class TestStoryboardModel:
    """Tests for the Storyboard Pydantic model."""

    def _make_scene(self, scene_id: int) -> dict:
        return {
            "scene_id": scene_id,
            "key_concept": f"Concept for scene {scene_id}",
            "narration": f"This is the narration text for scene number {scene_id} with enough words.",
            "visual_query": f"educational diagram for scene {scene_id}",
            "on_screen_text": f"Scene {scene_id}",
            "estimated_seconds": 15,
        }

    def test_valid_storyboard(self):
        sb = Storyboard(
            title="Docker Tutorial",
            scenes=[Scene(**self._make_scene(i)) for i in range(4)],
        )
        assert sb.title == "Docker Tutorial"
        assert len(sb.scenes) == 4
        assert sb.scenes[0].scene_id == 0
        assert sb.scenes[3].scene_id == 3

    def test_non_contiguous_scene_ids_rejected(self):
        """scene_ids [0, 2, 3] should fail the contiguous validator."""
        with pytest.raises(ValidationError, match="contiguous"):
            Storyboard(
                title="Bad Ordering",
                scenes=[
                    Scene(**self._make_scene(0)),
                    Scene(**self._make_scene(2)),  # gap: missing 1
                    Scene(**self._make_scene(3)),
                ],
            )

    def test_scene_ids_not_starting_at_zero_rejected(self):
        """scene_ids [1, 2, 3] should fail."""
        with pytest.raises(ValidationError, match="contiguous"):
            Storyboard(
                title="Offset IDs",
                scenes=[
                    Scene(**self._make_scene(1)),
                    Scene(**self._make_scene(2)),
                    Scene(**self._make_scene(3)),
                ],
            )

    def test_empty_scenes_rejected(self):
        with pytest.raises(ValidationError):
            Storyboard(title="Empty", scenes=[])

    def test_title_too_short_rejected(self):
        with pytest.raises(ValidationError):
            Storyboard(
                title="A",  # min_length=2
                scenes=[Scene(**self._make_scene(0))],
            )

    def test_json_round_trip(self):
        """Validate serialization and deserialization."""
        sb = Storyboard(
            title="Round Trip Test",
            scenes=[Scene(**self._make_scene(i)) for i in range(3)],
        )
        json_str = sb.model_dump_json()
        restored = Storyboard.model_validate_json(json_str)
        assert restored.title == sb.title
        assert len(restored.scenes) == len(sb.scenes)


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# 2. Deterministic Fallback Tests
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€


class TestFallbackStoryboard:
    """Tests for generate_fallback_storyboard()."""

    def test_basic_fallback(self):
        script = (
            "Docker is a containerization platform. It packages applications. "
            "Containers are lightweight virtual machines. They share the host kernel. "
            "Docker uses images to create containers. Images are read-only templates."
        )
        sb = generate_fallback_storyboard("Docker", script)
        assert isinstance(sb, Storyboard)
        assert 3 <= len(sb.scenes) <= 5
        assert sb.scenes[0].scene_id == 0
        # Verify contiguous IDs
        for idx, scene in enumerate(sb.scenes):
            assert scene.scene_id == idx

    def test_fallback_with_very_short_script(self):
        script = "Python is great."
        sb = generate_fallback_storyboard("Python", script)
        assert isinstance(sb, Storyboard)
        assert len(sb.scenes) >= 3
        # Narration should be padded to meet minimum length
        for scene in sb.scenes:
            assert len(scene.narration) >= 20

    def test_fallback_with_empty_script(self):
        sb = generate_fallback_storyboard("Empty Topic", "")
        assert isinstance(sb, Storyboard)
        assert len(sb.scenes) >= 3


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# 3. LLM Planner Tests (Mocked)
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€


class TestCreateStoryboard:
    """Tests for create_storyboard() with mocked LLM calls."""

    @pytest.fixture(autouse=True)
    def isolate_mocked_gemini(self, monkeypatch):
        monkeypatch.setattr("functions.script.create_storyboard_function.resolve_cerebras_api_key", lambda: None)

    VALID_LLM_RESPONSE = json.dumps({
        "title": "Docker Explained",
        "scenes": [
            {
                "scene_id": 0,
                "key_concept": "What is Docker",
                "narration": "Docker is a platform that lets you build, ship, and run applications in containers.",
                "visual_query": "Docker logo and container ship analogy diagram",
                "on_screen_text": "What is Docker?",
                "estimated_seconds": 20,
            },
            {
                "scene_id": 1,
                "key_concept": "How containers work",
                "narration": "Containers package your application code with its dependencies into a single portable unit.",
                "visual_query": "Container layers diagram showing app, libs, and OS",
                "on_screen_text": "How Containers Work",
                "estimated_seconds": 25,
            },
            {
                "scene_id": 2,
                "key_concept": "Benefits of Docker",
                "narration": "Docker makes deployment consistent and reproducible across any environment.",
                "visual_query": "Comparison chart of traditional vs containerized deployment",
                "on_screen_text": "Why Docker?",
                "estimated_seconds": 15,
            },
        ],
    })

    def test_successful_llm_generation(self):
        """Mock a successful LLM response that parses into a valid Storyboard."""
        mock_response = MagicMock()
        mock_response.text = self.VALID_LLM_RESPONSE

        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = mock_response

        with patch("functions.script.create_storyboard_function._resolve_gemini_api_key", return_value="fake-key"), \
             patch("google.genai.Client", return_value=mock_client):
            sb = create_storyboard("Docker", "Docker is a containerization platform...")
            assert isinstance(sb, Storyboard)
            assert len(sb.scenes) == 3
            assert sb.title == "Docker Explained"

    def test_malformed_json_triggers_repair_then_succeeds(self):
        """First response has bad JSON, repair attempt succeeds."""
        bad_response = MagicMock()
        bad_response.text = '{"title": "Bad", "scenes": [{"scene_id": 5}]}'  # Invalid

        good_response = MagicMock()
        good_response.text = self.VALID_LLM_RESPONSE

        mock_client = MagicMock()
        mock_client.models.generate_content.side_effect = [bad_response, good_response]

        with patch("functions.script.create_storyboard_function._resolve_gemini_api_key", return_value="fake-key"), \
             patch("google.genai.Client", return_value=mock_client):
            sb = create_storyboard("Docker", "Docker is a containerization platform...")
            assert isinstance(sb, Storyboard)
            assert len(sb.scenes) == 3

    def test_all_llm_attempts_fail_uses_fallback(self):
        """Both LLM attempts fail, should fall back to deterministic generation."""
        mock_client = MagicMock()
        mock_client.models.generate_content.side_effect = Exception("API timeout")

        with patch("functions.script.create_storyboard_function._resolve_gemini_api_key", return_value="fake-key"), \
             patch("google.genai.Client", return_value=mock_client):
            sb = create_storyboard(
                "Docker",
                "Docker is a containerization platform. It packages apps. Containers are lightweight."
            )
            assert isinstance(sb, Storyboard)
            assert 3 <= len(sb.scenes) <= 5

    def test_no_api_key_uses_fallback(self):
        """No API key available, should use deterministic fallback directly."""
        with patch("functions.script.create_storyboard_function._resolve_gemini_api_key", return_value=None):
            sb = create_storyboard(
                "Python",
                "Python is a programming language. It is easy to learn. Python supports multiple paradigms."
            )
            assert isinstance(sb, Storyboard)
            assert 3 <= len(sb.scenes) <= 5


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# 4. Parse and Validate Helper Tests
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€


class TestParseAndValidate:
    """Tests for _parse_and_validate() helper."""

    def test_valid_json_parses(self):
        valid = json.dumps({
            "title": "Test",
            "scenes": [{
                "scene_id": 0,
                "key_concept": "Test concept",
                "narration": "This is the test narration with enough characters to pass validation.",
                "visual_query": "test diagram image",
                "on_screen_text": "Test Slide",
                "estimated_seconds": 10,
            }],
        })
        sb = _parse_and_validate(valid)
        assert isinstance(sb, Storyboard)

    def test_invalid_json_raises(self):
        with pytest.raises(Exception):
            _parse_and_validate("not json at all {{{")

    def test_missing_required_field_raises(self):
        missing_narration = json.dumps({
            "title": "Test",
            "scenes": [{
                "scene_id": 0,
                "key_concept": "Test",
                # narration is missing
                "visual_query": "diagram",
                "on_screen_text": "Slide",
                "estimated_seconds": 10,
            }],
        })
        with pytest.raises(ValidationError):
            _parse_and_validate(missing_narration)
