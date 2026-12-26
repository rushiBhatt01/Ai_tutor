import json
import os
import sys
import threading
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch

import pytest

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from functions.audio.create_speech_function import create_speech
from functions.pipeline.create_audio_image_function import create_audio_image
from functions.script.storyboard_schema import Scene, Storyboard
from functions.visual.semantic_animation import SemanticSpecError, _semantic_output_schema, validate_semantic_spec
from functions.visual.visual_renderer import _align_animation_timeline, _edge_subtitle_words


def _stamp(seconds):
    whole = int(seconds)
    millis = round((seconds - whole) * 1000)
    return f"00:00:{whole:02d},{millis:03d}"


def _write_srt(path, entries):
    path.write_text("\n\n".join(
        f"{index}\n{_stamp(start)} --> {_stamp(end)}\n{word}"
        for index, (word, start, end) in enumerate(entries, 1)
    ), encoding="utf-8")


def _spec(anchors):
    return {"steps": [
        {"t_start": float(i), "t_end": float(i + 1), "caption": "state", "mode": "simultaneous",
         "narration_anchor": anchor, "actions": []}
        for i, anchor in enumerate(anchors)
    ]}


def test_edge_subtitle_anchors_align_monotonically_and_preserve_transition_speed(tmp_path):
    words = [(word, at, at + 0.1) for phrase, at in [
        ("client sends SYN", 2.0), ("server sends SYN ACK", 8.0), ("client sends ACK", 15.0)
    ] for word in phrase.split()]
    subtitles = tmp_path / "scene.srt"
    _write_srt(subtitles, words)
    narration = "The client sends SYN. The server sends SYN ACK. The client sends ACK."
    aligned, info = _align_animation_timeline(
        _spec(["client sends SYN", "server sends SYN ACK", "client sends ACK"]), narration, 21.288, str(subtitles)
    )
    assert info["mode"] == "timestamp_based"
    assert info["matched_anchors"] == 3
    assert info["median_anchor_error_seconds"] == 0
    assert [step["t_start"] for step in aligned["steps"]] == [2.0, 8.0, 15.0]
    assert [step["t_end"] - step["t_start"] for step in aligned["steps"]] == [1.0, 1.0, 1.0]


def test_repeated_phrases_consume_later_boundary_and_missing_metadata_estimates(tmp_path):
    subtitles = tmp_path / "repeat.srt"
    _write_srt(subtitles, [("client", 1, 1.1), ("sends", 1.1, 1.2), ("SYN", 1.2, 1.3),
                           ("client", 10, 10.1), ("sends", 10.1, 10.2), ("SYN", 10.2, 10.3)])
    aligned, info = _align_animation_timeline(
        _spec(["client sends SYN", "client sends SYN"]),
        "Client sends SYN, then client sends SYN again.", 20, str(subtitles),
    )
    assert [step["t_start"] for step in aligned["steps"]] == [1.0, 10.0]
    assert info["mode"] == "timestamp_based"

    estimated, info = _align_animation_timeline(_spec([None, "missing phrase"]), "Narration without the phrase.", 46, "missing.srt")
    assert info["mode"] == "proportional_estimate"
    assert info["unmatched_steps"] == [1]
    assert estimated["steps"][-1]["t_start"] == 45.0
    assert estimated["steps"][-1]["t_end"] == 46.0


def test_sentence_level_srt_is_reported_as_estimated_timing(tmp_path):
    subtitles = tmp_path / "sentence.srt"
    subtitles.write_text("1\n00:00:04,000 --> 00:00:06,000\nThe client sends SYN now", encoding="utf-8")
    _, info = _align_animation_timeline(
        _spec(["client sends SYN"]), "The client sends SYN now.", 10, str(subtitles)
    )
    assert info["mode"] == "sentence_estimated"
    assert info["timing_precision"] == "sentence-level estimate"
    assert info["median_anchor_error_seconds"] is None


def test_long_scene_validation_and_bad_references_remain_strict():
    fixture = json.loads((BACKEND / "tools/semantic_animation_fixtures/binary_search.json").read_text(encoding="utf-8"))
    assert validate_semantic_spec(fixture, 46)
    schema_step = _semantic_output_schema()["json_schema"]["schema"]["properties"]["steps"]["items"]
    assert "narration_anchor" in schema_step["required"]
    fixture["steps"][0]["narration_anchor"] = ["not", "text"]
    with pytest.raises(SemanticSpecError, match="Narration anchors"):
        validate_semantic_spec(fixture, 46)
    fixture = json.loads((BACKEND / "tools/semantic_animation_fixtures/binary_search.json").read_text(encoding="utf-8"))
    fixture["steps"][0]["actions"].append({"type": "appear", "target": "undeclared"})
    with pytest.raises(SemanticSpecError):
        validate_semantic_spec(fixture, 46)


def test_create_speech_requests_subtitles_in_the_same_edge_tts_call(tmp_path):
    audio, subtitles = tmp_path / "scene.wav", tmp_path / "scene.srt"

    def fake_run(command, **kwargs):
        Path(command[command.index("--write-media") + 1]).write_bytes(b"a" * 200)
        Path(command[command.index("--write-subtitles") + 1]).write_text("boundary", encoding="utf-8")
        return CompletedProcess(command, 0, "", "")

    with patch("functions.audio.create_speech_function.subprocess.run", side_effect=fake_run) as run:
        assert create_speech("Hello", str(audio), "en-IN-NeerjaNeural", subtitle_path=str(subtitles)) == str(audio)
    command = run.call_args.args[0]
    assert command.count("--write-subtitles") == 1
    assert run.call_count == 1
    assert subtitles.is_file()


@pytest.mark.parametrize("enabled", [False, True])
def test_storyboard_requests_boundaries_only_for_enabled_animation(tmp_path, enabled):
    storyboard = Storyboard(title="Timeline", scenes=[Scene(
        scene_id=0, key_concept="A changing state", narration="The first state changes into a second state.",
        visual_query="State transition diagram", on_screen_text="State transition", estimated_seconds=5,
        visual_type="semantic_animation", animation_spec={"title": "State", "layout": "horizontal", "elements": [], "steps": []},
    )])
    with patch.dict(os.environ, {"SEMANTIC_ANIMATION_ENABLED": str(enabled).lower()}), \
         patch("functions.pipeline.create_audio_image_function.generate_storyboard_slide_specs", return_value={}), \
         patch("functions.pipeline.create_audio_image_function.create_speech") as speech, \
         patch("functions.pipeline.create_audio_image_function.get_image"):
        create_audio_image("Timeline", storyboard, "Sophia", str(tmp_path))
    assert speech.call_count == 1
    if enabled:
        assert speech.call_args.kwargs["subtitle_path"].endswith("seg_0.srt")
    else:
        assert not speech.call_args.kwargs


def test_image_preparation_overlaps_existing_tts_calls(tmp_path):
    image_started = threading.Event()
    storyboard = Storyboard(title="Overlap", scenes=[Scene(
        scene_id=0, key_concept="A fixed concept", narration="A fixed concept can be represented on a static slide.",
        visual_query="Concept diagram", on_screen_text="Concept", estimated_seconds=5,
    )])

    def prepare_images(*args, **kwargs):
        image_started.set()

    def synthesize(*args, **kwargs):
        assert image_started.wait(1), "Image preparation should start before TTS completes"

    with patch("functions.pipeline.create_audio_image_function.generate_storyboard_slide_specs", return_value={}), \
         patch("functions.pipeline.create_audio_image_function.create_speech", side_effect=synthesize), \
         patch("functions.pipeline.create_audio_image_function.get_image", side_effect=prepare_images):
        create_audio_image("Overlap", storyboard, "Sophia", str(tmp_path))


def test_malformed_subtitle_metadata_uses_proportional_timing(tmp_path):
    malformed = tmp_path / "bad.srt"
    malformed.write_text("not an SRT cue", encoding="utf-8")
    assert _edge_subtitle_words(str(malformed)) == []
    _, info = _align_animation_timeline(_spec(["spoken phrase"]), "spoken phrase", 10, str(malformed))
    assert info["mode"] == "proportional_estimate"
