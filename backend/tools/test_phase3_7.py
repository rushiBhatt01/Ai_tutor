import asyncio
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from functions.video import combine_videos_function
from functions.visual.semantic_animation import PRESENTER, SemanticSpecError, _compute_layout, validate_semantic_spec
from functions.visual.visual_renderer import _align_animation_timeline
from slide_utils import safe_slide_text

@pytest.mark.parametrize("dest", ["cell", "array:2", "array:last", "cell_new", "up", "down", "axis"])
def test_move_uses_declared_destination(dest):
    step = dict(t_start=0, t_end=1, actions=[dict(type="move", target="p", to=dest)])
    spec = dict(title="Cells", elements=[
        dict(kind="pointer", id="p"), dict(kind="box", id="cell"),
        dict(kind="axis", id="axis", points=[[0, 0], [1, 0]]),
    ], steps=[step])
    if dest == "cell":
        validate_semantic_spec(spec,1)
    else:
        with pytest.raises(SemanticSpecError,match="move requires"):
            validate_semantic_spec(spec,1)

def test_accidentals_and_math():
    text = "B♭ E♭ C♯ F♮ √ π ≤"
    assert safe_slide_text(text) == text
    class Missing:
        def getmask(self, char):
            return b"x"
    assert safe_slide_text(text, Missing()) == "B flat E flat C sharp F natural sqrt pi <="

def test_long_and_ambiguous_anchors(tmp_path):
    step = dict(t_start=0, t_end=1, narration_anchor="one two three four five six seven eight nine")
    spec = dict(title="A", elements=[dict(id="x", kind="box")], steps=[step])
    with pytest.raises(SemanticSpecError,match="Narration anchors"):
        validate_semantic_spec(spec,5)
    srt = tmp_path / "sample.srt"
    srt.write_text("1\n00:00:00,000 --> 00:00:04,000\nturn then turn", encoding="utf-8")
    for anchor in ("turn", "turn... then", "rotate then turn"):
        step["narration_anchor"] = anchor
        result = _align_animation_timeline(spec, "Turn then turn.", 5, srt)[1]
        assert result["unmatched_steps"] == [0]
        assert result["mode"] == "proportional_estimate"
    step["narration_anchor"] = "turn"
    spec["steps"].append(dict(t_start=1, t_end=2, narration_anchor="turn"))
    aligned, result = _align_animation_timeline(spec, "Turn then turn.", 5, srt)
    assert result["mode"] == "sentence_estimated"
    assert result["matched_anchors"] == 2
    assert aligned["steps"][0]["t_end"] <= aligned["steps"][1]["t_start"]


@pytest.mark.parametrize("fixture,kind", [("gradient_descent", "curve"), ("power_bi_transform", "table")])
def test_chart_and_table_layouts_leave_presenter_space(fixture, kind):
    path = Path(__file__).with_name("semantic_animation_fixtures") / f"{fixture}.json"
    spec = validate_semantic_spec(json.loads(path.read_text(encoding="utf-8")), 5)
    assert any(element["kind"] == kind for element in spec["elements"])
    positions, curves = _compute_layout(spec)
    assert all(node["cx"] + node.get("w", 0) / 2 < PRESENTER[0] for node in positions.values())
    assert all(x < PRESENTER[0] for points in curves.values() for x, _ in points)


@pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="FFmpeg required")
def test_assembly_preserves_audio_after_visual_ends(tmp_path, monkeypatch):
    for folder, inputs, options in [
        ("video", ["-i", "color=r=25:s=320x240:d=0.8", "-f", "lavfi", "-i", "sine=d=1.2"], ["-c:a", "aac"]),
        ("image_videos", ["-i", "color=r=25:s=320x240:d=0.8"], []),
    ]:
        (tmp_path / folder).mkdir()
        subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "lavfi", *inputs, "-c:v", "libx264", *options,
             str(tmp_path / folder / "seg_0.mp4")],
            check=True,
        )
    monkeypatch.setenv("PIPELINE_JOB_MODE", "true")
    monkeypatch.setattr(combine_videos_function, "manifest_video_paths", lambda *_args, **_kwargs: None)
    asyncio.run(combine_videos_function.combine_videos(str(tmp_path), "Test"))
    info = subprocess.check_output(
        ["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=duration",
         "-of", "csv=p=0", str(tmp_path / "final_video.mp4")],
        text=True,
    )
    assert float(info.strip()) >= 1.18
