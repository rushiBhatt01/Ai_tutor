"""
Integration tests for Story 2.2: Pipeline Integration & Scene-Driven Media Orchestration.

Tests verify:
  1. create_audio_image iterates over storyboard.scenes (audio & slide specs match per scene_id).
  2. create_audio_image supports both positional and keyword storyboard argument styles.
  3. create_audio_image falls back to deterministic scene generation when storyboard is None.
  4. storyboard.json persistence to both run_dir and artifacts/ directories.
  5. Resumption loads storyboard from disk without rerunning LLM.
  6. Numeric chunk sorting in combine_videos prevents timeline drift.
  7. DAG evaluator validates storyboard stage and cascades on missing artifacts.
"""

import asyncio
import json
from pathlib import Path
import os
import sys
import tempfile
import pytest
from unittest.mock import patch

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from functions.script.storyboard_schema import Scene, Storyboard
from functions.pipeline.create_audio_image_function import create_audio_image
from functions.pipeline.checkpoint_manager import (
    init_run,
    load_checkpoint,
    update_stage_status,
    get_run_dir,
    PIPELINE_STAGES,
)
from functions.pipeline.dag_evaluator import evaluate_run_dag
from functions.pipeline import video_main_function as pipeline
from functions.video.combine_videos_function import match_chunk_videos


@pytest.fixture
def sample_storyboard():
    """A realistic 3-scene Storyboard for integration testing."""
    return Storyboard(
        title="Docker Basics",
        scenes=[
            Scene(
                scene_id=0,
                key_concept="Introduction to Containers",
                narration="Welcome to our guide on Docker and containerization technology.",
                visual_query="Docker architecture diagram showing containers and host OS",
                on_screen_text="What is Docker?",
                estimated_seconds=15,
            ),
            Scene(
                scene_id=1,
                key_concept="Images vs Containers",
                narration="An image is a read-only template with instructions for creating a container.",
                visual_query="Comparison diagram between Docker image and running container",
                on_screen_text="Images vs Containers",
                estimated_seconds=20,
            ),
            Scene(
                scene_id=2,
                key_concept="Deployment and Scaling",
                narration="Containers can be deployed anywhere consistently from development to production.",
                visual_query="Cloud deployment pipeline with Docker containers",
                on_screen_text="Deployment & Scaling",
                estimated_seconds=18,
            ),
        ]
    )


@pytest.fixture(autouse=True)
def isolate_pipeline(monkeypatch, tmp_path):
    monkeypatch.setattr("functions.pipeline.checkpoint_manager.RUNS_DIR", str(tmp_path))
    monkeypatch.setattr("functions.image.generate_queries_function.resolve_cerebras_api_key", lambda: None)
    monkeypatch.setattr("functions.image.generate_queries_function.resolve_gemini_api_key", lambda: None)


class TestCreateAudioImageStoryboardDriven:
    """Verifies that create_audio_image orchestrates strictly per-scene when given a Storyboard."""

    @patch("functions.pipeline.create_audio_image_function.get_image")
    @patch("functions.pipeline.create_audio_image_function.create_speech")
    def test_per_scene_audio_and_image_generation(self, mock_speech, mock_get_image, sample_storyboard):
        with tempfile.TemporaryDirectory() as tmpdir:
            create_audio_image(
                topic_name="Docker Basics",
                script_or_storyboard="raw script fallback",
                character_name="Benjamin",
                timestamp=tmpdir,
                storyboard=sample_storyboard,
            )

            # TTS should be called once per scene (3 times)
            assert mock_speech.call_count == 3

            # Verify audio paths correspond to seg_0, seg_1, seg_2
            expected_audio_files = [
                os.path.join(tmpdir, "audio", f"seg_{i}.wav") for i in range(3)
            ]
            actual_audio_paths = [call.args[1] for call in mock_speech.call_args_list]
            assert actual_audio_paths == expected_audio_files

            # get_image should receive queries matching the 3 scenes
            assert mock_get_image.call_count == 1
            chunk_queries = mock_get_image.call_args[0][0]
            assert len(chunk_queries) == 3

            for idx, entry in enumerate(chunk_queries):
                assert entry["chunk_id"] == f"seg_{idx}"
                assert entry["title"] == sample_storyboard.scenes[idx].on_screen_text
                assert entry["visual_query"] == sample_storyboard.scenes[idx].visual_query
                scene = sample_storyboard.scenes[idx]
                assert scene.key_concept in entry["must_show"]
                expected = scene.narration if scene.on_screen_text == scene.key_concept else scene.key_concept
                assert entry["bullets"] == [expected]
                assert entry["chunk_text"] == mock_speech.call_args_list[idx].args[0] == scene.narration

    @patch("functions.pipeline.create_audio_image_function.get_image")
    @patch("functions.pipeline.create_audio_image_function.create_speech")
    def test_polymorphic_storyboard_as_second_argument(self, mock_speech, mock_get_image, sample_storyboard):
        """Verifies create_audio_image(topic, storyboard, character, timestamp) works cleanly."""
        with tempfile.TemporaryDirectory() as tmpdir:
            create_audio_image(
                "Docker Basics",
                sample_storyboard,  # passed as 2nd positional arg
                "Sophia",
                tmpdir,
            )

            assert mock_speech.call_count == 3
            assert mock_get_image.call_count == 1
            chunk_queries = mock_get_image.call_args[0][0]
            assert len(chunk_queries) == 3
            assert chunk_queries[0]["chunk_id"] == "seg_0"

    @patch("functions.pipeline.create_audio_image_function.get_image")
    @patch("functions.pipeline.create_audio_image_function.create_speech")
    def test_script_only_builds_aligned_fallback_scenes(self, mock_speech, mock_get_image):
        """Verifies backward compatibility when storyboard is None."""
        script = (
            "This is a sample script without a storyboard. "
            "It will be chunked using the smart chunker function. "
            "Each chunk will produce an audio file and slide image."
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            create_audio_image(
                topic_name="Legacy Topic",
                script_or_storyboard=script,
                character_name="Benjamin",
                timestamp=tmpdir,
                storyboard=None,
            )

            queries = mock_get_image.call_args.args[0]
            assert len(queries) == mock_speech.call_count == 3
            assert " ".join(q["chunk_text"] for q in queries) == script
            for i, (query, speech) in enumerate(zip(queries, mock_speech.call_args_list)):
                assert query["chunk_id"] == f"seg_{i}"
                assert speech.args[:2] == (query["chunk_text"], os.path.join(tmpdir, "audio", f"seg_{i}.wav"))
            assert mock_get_image.call_count == 1


class TestNumericSortingAndPairing:
    """Verifies that filename parsing and sorting avoids timeline drift."""

    @pytest.mark.parametrize("ids,expected", [
        (["seg_10", "seg_0", "seg_2", "seg_1", "seg_9"], ["seg_0", "seg_1", "seg_2", "seg_9", "seg_10"]),
        (["002", "000", "010", "001"], ["000", "001", "002", "010"]),
    ])
    def test_numeric_pairing(self, tmp_path, ids, expected):
        for role in ("character", "slides"):
            folder = tmp_path / role
            folder.mkdir()
            for chunk_id in ids:
                (folder / f"{chunk_id}.mp4").touch()
        pairs = match_chunk_videos(tmp_path / "character", tmp_path / "slides")
        assert [item[0] for item in pairs] == expected


class TestDagAndStoryboardPersistence:
    """Verifies pipeline stage tracking and DAG evaluation with storyboard stage."""

    def test_storyboard_is_in_pipeline_stages(self):
        assert "storyboard" in PIPELINE_STAGES
        # Must come right after "script" and before "audio_tts"
        script_idx = PIPELINE_STAGES.index("script")
        sb_idx = PIPELINE_STAGES.index("storyboard")
        audio_idx = PIPELINE_STAGES.index("audio_tts")
        assert sb_idx == script_idx + 1
        assert audio_idx == sb_idx + 1

    def test_dag_evaluator_validates_storyboard_artifact(self, sample_storyboard):
        run_id = init_run("Test Topic")
        run_dir = get_run_dir(run_id)

        try:
            # Mark script completed and write script artifact
            update_stage_status(run_id, "script", "COMPLETED")
            script_path = os.path.join(run_dir, "artifacts", "script.json")
            with open(script_path, "w", encoding="utf-8") as f:
                json.dump({"topic": "Test Topic", "script": "Sample script text."}, f)

            # Mark storyboard completed and save storyboard.json
            update_stage_status(run_id, "storyboard", "COMPLETED")
            sb_path = os.path.join(run_dir, "artifacts", "storyboard.json")
            with open(sb_path, "w", encoding="utf-8") as f:
                f.write(sample_storyboard.model_dump_json())

            next_stage, report = evaluate_run_dag(run_id)
            # Script and storyboard should both be valid, next stage is audio_tts
            assert report["stage_checks"]["script"]["valid"] is True
            assert report["stage_checks"]["storyboard"]["valid"] is True
            assert next_stage == "audio_tts"
            assert Storyboard.model_validate_json(Path(sb_path).read_text(encoding="utf8")) == sample_storyboard

            # Stop at the first media call after the real resume path reloads artifacts.
            with patch.object(pipeline, "run_script_pipeline") as plan, \
                 patch.object(pipeline, "create_storyboard") as regenerate, \
                 patch.object(pipeline, "create_audio_image", side_effect=RuntimeError("resume boundary")) as media:
                with pytest.raises(RuntimeError, match="resume boundary"):
                    asyncio.run(pipeline.video_main("Test Topic", "beginner", "18", "8", "6",
                                                    "Benjamin", run_id=run_id))
            plan.assert_not_called()
            regenerate.assert_not_called()
            media.assert_called_once()
            assert media.call_args.kwargs["storyboard"] == sample_storyboard
            assert media.call_args.args[1] == "Sample script text."

        finally:
            # Clean up test run directory
            import shutil
            if os.path.exists(run_dir):
                shutil.rmtree(run_dir, ignore_errors=True)

    def test_dag_evaluator_cascades_on_missing_storyboard(self):
        run_id = init_run("Test Topic")
        run_dir = get_run_dir(run_id)

        try:
            # Script complete
            update_stage_status(run_id, "script", "COMPLETED")
            script_path = os.path.join(run_dir, "artifacts", "script.json")
            with open(script_path, "w", encoding="utf-8") as f:
                json.dump({"topic": "Test Topic", "script": "Sample script text."}, f)

            # Storyboard marked COMPLETED but physical file missing
            update_stage_status(run_id, "storyboard", "COMPLETED")

            next_stage, report = evaluate_run_dag(run_id)
            assert report["stage_checks"]["storyboard"]["valid"] is False
            assert next_stage == "storyboard"
            assert report["cascading_invalidation"] is True
            assert load_checkpoint(run_id)["stages"]["audio_tts"]["status"] == "INVALID"

        finally:
            import shutil
            if os.path.exists(run_dir):
                shutil.rmtree(run_dir, ignore_errors=True)
