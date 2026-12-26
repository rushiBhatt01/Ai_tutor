"""Regression tests for chunk metadata and video pairing by chunk_id."""

import os
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from functions.image import generate_queries_function as planner
from functions.pipeline.create_audio_image_function import create_audio_image
from functions.script.storyboard_schema import Scene, Storyboard
from functions.video.combine_videos_function import match_chunk_videos
from functions.video.create_image_videos_function import create_image_videos


def test_generated_visual_specs_keep_query_text_and_chunk_id_bound(tmp_path):
    chunks = ["First chunk about image binding.", "Second chunk about audio alignment."]
    scenes = [Scene(scene_id=i, key_concept=label, narration=chunk,
                    visual_query=f"Diagram of {label}", on_screen_text=f"Slide {i}", estimated_seconds=12)
              for i, (label, chunk) in enumerate(zip(["Image binding", "Audio alignment"], chunks))]
    board = Storyboard(title="Alignment", scenes=scenes)
    with patch.object(planner, "resolve_cerebras_api_key", return_value=None), \
         patch.object(planner, "resolve_gemini_api_key", return_value=None), \
         patch("functions.pipeline.create_audio_image_function.create_speech"), \
         patch("functions.pipeline.create_audio_image_function.get_image") as images:
        create_audio_image(board.title, board, "Benjamin", str(tmp_path))
    images.assert_called_once()
    specs = images.call_args.args[0]
    assert [(item["chunk_id"], item["chunk_text"]) for item in specs] == [
        ("seg_0", chunks[0]), ("seg_1", chunks[1])]
    for item, scene in zip(specs, scenes):
        assert item["scene_id"] == scene.scene_id
        assert item["visual_query"] == scene.visual_query
        assert item["title"] == scene.on_screen_text
        assert scene.key_concept in item["bullets"]


def test_combine_pairs_video_files_by_chunk_id_not_directory_order():
    with TemporaryDirectory() as directory:
        character_folder = os.path.join(directory, "character")
        image_folder = os.path.join(directory, "images")
        os.makedirs(character_folder)
        os.makedirs(image_folder)
        for folder, names in (
            (character_folder, ["seg_10.mp4", "seg_2.mp4"]),
            (image_folder, ["seg_2.mp4", "seg_10.mp4"]),
        ):
            for name in names:
                open(os.path.join(folder, name), "wb").close()

        pairs = match_chunk_videos(character_folder, image_folder)

    assert [pair[0] for pair in pairs] == ["seg_2", "seg_10"]
    assert os.path.basename(pairs[0][1]) == os.path.basename(pairs[0][2]) == "seg_2.mp4"
    assert os.path.basename(pairs[1][1]) == os.path.basename(pairs[1][2]) == "seg_10.mp4"


def test_combine_rejects_missing_chunk_without_truncating():
    with TemporaryDirectory() as directory:
        character_folder = os.path.join(directory, "character")
        image_folder = os.path.join(directory, "images")
        os.makedirs(character_folder)
        os.makedirs(image_folder)
        open(os.path.join(character_folder, "seg_0.mp4"), "wb").close()
        open(os.path.join(character_folder, "seg_1.mp4"), "wb").close()
        open(os.path.join(image_folder, "seg_0.mp4"), "wb").close()

        with pytest.raises(ValueError, match="seg_1"):
            match_chunk_videos(character_folder, image_folder)


def test_image_video_creation_rejects_mismatched_chunk_ids_and_preserves_inputs():
    with TemporaryDirectory() as directory:
        for folder in ("images", "audio"):
            os.makedirs(os.path.join(directory, folder))
        image_path = os.path.join(directory, "images", "seg_4.jpg")
        audio_path = os.path.join(directory, "audio", "seg_5.wav")
        open(image_path, "wb").close()
        open(audio_path, "wb").close()

        with pytest.raises(ValueError, match="seg_5"):
            create_image_videos(directory)

        assert os.path.exists(image_path)
        assert os.path.exists(audio_path)
