# Phase 3.4 Implementation Handover

## Status

**PARTIAL IMPLEMENTATION** — the synchronization path and offline samples are implemented and sanity-checked. Live Edge TTS/storyboard generation and the full avatar tutorial pipeline were not run, so production acceptance remains with Gemini.

## Audio pipeline and timestamps

`create_audio_image()` synthesizes one Edge TTS audio file per storyboard scene through `create_speech()`. The installed Edge TTS version is 7.3.1. Its CLI supports `--write-subtitles`; the subtitle cues are emitted from the same synthesis stream, so enabling them does not add a TTS request. The production integration requests an SRT only for semantic-animation scenes when `SEMANTIC_ANIMATION_ENABLED=true`. Static scenes and the default-off path retain the original three-argument TTS call.

The visual renderer already probes each scene WAV with ffprobe for the actual duration. It now reads the sibling SRT, normalizes narration and cue text, and greedily matches each optional exact-phrase anchor in forward order. This handles repeated phrases without moving later events backward. Missing, malformed or unmatched boundary metadata uses deterministic proportional placement and is recorded as estimated; no speech recognition or forced alignment is claimed.

## Changes

- `backend/functions/audio/create_speech_function.py` — optional `subtitle_path` adds Edge TTS `--write-subtitles` to the existing request.
- `backend/functions/pipeline/create_audio_image_function.py` — emits boundaries only for routed, enabled animation scenes.
- `backend/functions/script/storyboard_schema.py` — compact storyboard guidance requires exact declared IDs and optional anchors copied from the scene narration.
- `backend/functions/visual/semantic_animation.py` — strict animation schema includes nullable `narration_anchor`; validates its type and length; accepts production timelines up to 90 seconds; rounds frame count upward so video covers the audio endpoint; uses a bounded render deadline. Existing 30-second CLI cap is raised to 90 seconds.
- `backend/functions/visual/visual_renderer.py` — parses Edge SRT cues, aligns copied timelines, preserves original transition spans, distributes unanchored events proportionally, supports 1–90 second narrated scenes, muxes without `-shortest` to avoid truncating audio by a video frame, invalidates visual cache when boundary metadata changes, and stores synchronization mode and anchor error in artifact trace events.
- `backend/tests/test_phase3_4_narration_sync.py` — 106 lines of focused checks for same-request TTS subtitles, opt-in behavior, timestamp alignment, repeated phrases, missing metadata, strict references and long-duration validation.

No dependencies were added. Phase 1 voices, Phase 2 visuals, Wav2Lip, static fallback and scene identifiers were not modified. The default animation flag remains false.

## Long narration and synchronization behavior

The production renderer now has a hard 90-second bound, matching the storyboard scene-duration maximum. A 46-second Binary Search fixture rendered instead of being rejected at 30 seconds. Event transition spans are preserved; only the gaps between events are distributed over the narration. A synchronized timeline may hold its initial state until the first anchored phrase. The renderer’s existing identical-frame reuse avoids repeated Pillow drawing during stable intervals.

Audio and video may differ by at most one 25 FPS frame after muxing. The 21.288-second TCP sample has 21.288005 seconds of audio and a 21.320-second video stream (32 ms difference); audio is not cut short. The 46-second sample has matching 46.000-second audio and video durations.

## Development checks and measurements

| Offline fixture | Narration duration | Render + mux | Boundary mode | ffprobe result |
|---|---:|---:|---|---|
| TCP Handshake | 21.288 s | 3.585 s | Timestamp-based; 3/3 anchors matched | H.264, 1280×720, 25 FPS |
| Binary Search | 46.000 s | 6.238 s | Timestamp-based; 3/3 anchors matched | H.264, 1280×720, 25 FPS |
| Round Robin Scheduling | 6.000 s | 1.756 s | Proportional estimate | H.264, 1280×720, 25 FPS |
| Gradient Descent | 6.000 s | 1.896 s | Proportional estimate | H.264, 1280×720, 25 FPS |
| Power BI table transformation | 6.000 s | 1.445 s | Proportional estimate | H.264, 1280×720, 25 FPS |

For the synthetic SRT fixtures, scheduled anchor-to-event start error had a measured median of 0.000 seconds. This measurement is not a live speech alignment result; displayed events are frame-quantized at 25 FPS (up to 40 ms). A local 1,000-iteration aligner measurement averaged 0.214 ms per call.

Tests: `41 passed, 1 deselected, 30 subtests passed`; the deselected test performs live TTS. Python syntax compilation passed. `git diff --check` reported only pre-existing LF/CRLF working-tree warnings. A broader pipeline test module could not be collected because it imports the already-missing `split_script_into_smart_chunks` symbol; this existing issue is unrelated and was not changed.

Live generation was not attempted: **0 LLM requests and 0 TTS requests** during these checks. In production, the existing storyboard request remains the only LLM call; subtitles are outputs of the existing per-scene TTS call. Provider token deltas therefore were not measurable. Local rendering was CPU-only. No full Edge TTS + Wav2Lip tutorial was generated, so no end-to-end production performance or synchronization claim is made.

The production-code LOC delta cannot be isolated exactly because the repository already had extensive uncommitted Phase 3 changes when this task began. This task added one 106-line focused test file and roughly 140 lines of production code across existing modules; no files or dependencies were removed.

## Sample MP4s and inspected frames

These are offline fixture renders muxed with synthetic silent audio, not live tutorial generations:

- `backend/tools/phase3_4_samples/tcp_handshake_21.288s.mp4`
- `backend/tools/phase3_4_samples/binary_search_46s.mp4`
- `backend/tools/phase3_4_samples/round_robin_6s.mp4`
- `backend/tools/phase3_4_samples/gradient_descent_6s.mp4`
- `backend/tools/phase3_4_samples/power_bi_transform_6s.mp4`

Representative inspected frames are in `backend/tools/phase3_4_samples/frames/` (TCP before/during/after events, Binary Search states and Power BI table transition). Text remained readable and the presenter-safe region remained unobstructed in the inspected frames.

## Reproduction

From the repository root:

```powershell
python -m pytest backend/tests/test_phase3_4_narration_sync.py backend/tools/test_semantic_animation_stabilization.py backend/tests/test_create_speech.py -q -k "not real_synthesis"
python -m py_compile backend/functions/audio/create_speech_function.py backend/functions/pipeline/create_audio_image_function.py backend/functions/script/storyboard_schema.py backend/functions/visual/semantic_animation.py backend/functions/visual/visual_renderer.py
# Renderer-only 46-second duration smoke test; this CLI command does not run audio-anchor alignment.
python backend/tools/semantic_animation_poc.py --topic "Binary search" --narration "We compare the middle value, narrow the ordered range, and locate the target." --duration 46 --spec backend/tools/semantic_animation_fixtures/binary_search.json --output backend/tools/phase3_4_samples/binary_search_poc_46s.mp4
ffprobe -v error -show_entries stream=codec_type,codec_name,width,height,avg_frame_rate,duration -show_entries format=duration -of json backend/tools/phase3_4_samples/binary_search_46s.mp4
```

The existing production path creates the SRT while synthesizing `audio/seg_<id>.wav`; `render_all_visual_scenes()` consumes both and writes the existing `image_videos/seg_<id>.mp4` artifact.

## Limitations and Gemini validation

- Exact phrase matching needs anchors copied faithfully from narration. Missing or paraphrased anchors fall back to proportional event placement.
- SRT cue timing is millisecond-based and rendered timing is frame-quantized. Alignment quality must be checked against actual Edge TTS output.
- Scenes above 90 seconds fail through the existing static fallback; narration is not truncated.
- Stable visual states may remain visible during narration pauses by design.
- Synthetic samples do not validate real voice timing, final scene composition, presenter synchronization, or Wav2Lip behavior.
- Graphify’s generated report is stale for the current implementation; it was used only for navigation and affected source was inspected directly. No graph refresh was available in the current setup.

Gemini should independently run enabled and disabled production generations for TCP Handshake (~21 seconds), Binary Search (~46 seconds), Round Robin, Gradient Descent and Power BI. Confirm one storyboard call per tutorial and one TTS request per scene; inspect the generated SRT cues, compare anchor timestamps with visible event frames, check unmatched anchors and the 25 FPS frame tolerance, probe final audio/video stream durations, verify static fallback for malformed references and >90-second narration, and inspect Wav2Lip composition. Also repeat at least one disabled-animation run to ensure no SRT option or synchronization trace is produced.

PARTIAL IMPLEMENTATION
