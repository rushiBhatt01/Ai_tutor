# Phase 3.5 Production Performance Optimization Handover

## Status

**PARTIAL IMPLEMENTATION** — measured local optimizations and instrumentation are in place. No standard Cerebras/Gemini key variables are configured, so I made no live provider requests. Wav2Lip inference could not be launched because the available Python environments lack `face_detection`. The supplied 253.33-second production baseline remains the only full end-to-end measurement.

## Graph and source analysis

Used `graphify-out/GRAPH_REPORT.md` to navigate pipeline ownership. It was generated from `e56e60e5` before the current uncommitted Phase 1–3 changes; the Graphify CLI was unavailable for refresh, so affected source was inspected directly. The production critical path is:

1. Script/storyboard generation.
2. Audio TTS and image preparation.
3. Wav2Lip and visual rendering run concurrently.
4. Presenter overlay encoding per scene, followed by stream-copy concatenation.

The supplied Phase 3.4 baseline is 253.33s total. Its stages were script/storyboard 6.153s, TTS + image preparation 112.295s, Wav2Lip 116.948s, visual rendering 11.405s, and assembly 17.703s. Wav2Lip and visual work overlap, so the wall-time path is approximately `6.153 + 112.295 + max(116.948, 11.405) + 17.703 = 253.099s` (rounding accounts for the small difference from the recorded total). Preparation and Wav2Lip are the main critical-path costs.

## Optimizations and measurements

| Change / operation | Before | After / evidence |
|---|---|---|
| Scene audio + image preparation | Sequential in `create_audio_image()` | One bounded image worker now overlaps existing image search/slide rendering with the existing serial TTS requests; no requests are added. A matched mocked 4-scene fixture took 0.830s serial versus 0.495–0.510s across five overlapped runs (median 0.509s, 38.7% lower preparation wall time for that controlled fixture only). |
| Image timings | Search and rendering combined in one latency field | `visual_manifest.json` separates image retrieval from Pillow slide render latency. |
| Edge TTS timings | Only overall stage was available | Per-scene TTS subprocess latency and combined TTS/image-preparation wall time are logged. Subtitle metadata remains on the same TTS request and only for enabled animation scenes. |
| Semantic render and mux | Combined scene timing | Existing artifact sync trace now includes render and mux seconds. |
| Wav2Lip stages | Aggregate Wav2Lip stage only | `inference.py` now logs presenter/model initialization, face detection, audio features, model batches, frame composition/write, FFmpeg mux, process total and CUDA peak allocated memory on the next run. |
| Overlay + concatenation | One overlay re-encode per scene, stream-copy final concat, plus a redundant post-encode resolution probe | Kept the necessary overlay encode and stream-copy concat. Removed `ensure_16_9()` from this path because its filter already emits exactly 1280×720; added per-scene overlay and concat timings. |
| Static Pillow canvas | No separated cold/warm measurements | With image search disabled (no network), first render was 0.062s; four warm renders were 0.0314–0.0325s. |
| CPU semantic animation | Phase 3.4 already demonstrated CPU fixture rendering | Rechecked a 5-second scene at 1.397s Pillow/FFmpeg rendering + 0.138s mux (1.656s total), output 1280×720 H.264, 25 FPS, with 5.000s audio/video duration. |

The 38.7% fixture improvement is not an end-to-end claim. It isolates only overlap of controlled TTS-like delays and image preparation. It makes no statement about live network variance or the 20% full-pipeline target.

## Wav2Lip findings

The current production code already invokes one batch inference subprocess per tutorial. `inference.py` loads one Wav2Lip model and detects the static presenter once before iterating scene audio; the batch-size default is 128. I kept model, presenter, batch size, and inference behavior unchanged because a matched GTX 1650 quality/VRAM benchmark was unavailable. The host reports a GTX 1650 with 4096 MiB VRAM, but no Wav2Lip inference ran in this task. `face_detection` is missing from both the active interpreter and the project Wav2Lip virtual environment. No package was installed.

The previous full run's peak working set was 1262.25 MB. No comparable post-change end-to-end RAM measurement was available; new Wav2Lip timing and CUDA peak memory logs will provide measurements on a compatible run. Environment variables `CEREBRAS_API_KEY`, `GEMINI_API_KEY`, and `GOOGLE_API_KEY` were absent, so live-provider latency, request counts and cold/warm provider-cache runs could not be collected. I did not inspect local secrets files or make provider calls.

## Storyboard quality and synchronization

`STORYBOARD_ANIMATION_GUIDANCE` now asks for semantic animation when narrated state changes materially teach the concept, while leaving definitions and summaries static. It gives general examples for changing search bounds, movement along a loss curve, directional network messages, and narrated before/after table transformations. It also requires each anchor to be an exact contiguous phrase from that same scene's narration, without ellipses or abbreviations, in narration order, tied to its event.

The synchronizer now distinguishes true one-word-per-cue timing (`timestamp_based`) from phrase timing estimated within sentence-level SRT cues (`sentence_estimated`). It does not claim word-level accuracy for sentence cues. Existing exact matching, monotonic repeated-phrase handling, estimated fallback, cache invalidation, 1–90 second bound, and static fallback remain.

The animation feature remains default-off. Disabled scenes retain the old TTS call shape, make no subtitle output, and do not add animation prompt tokens. No LLM/TTS calls occurred during these local tests; production request counts remain unchanged from the existing pipeline (Phase 3.4 measured 3 LLM calls and 4 TTS calls for its TCP tutorial).

## Files changed

- `backend/functions/pipeline/create_audio_image_function.py` — bounded TTS/image overlap and per-operation timing.
- `backend/functions/image/get_image_function.py` — separate search and slide-render timing metadata.
- `backend/functions/script/storyboard_schema.py` — selection and same-scene anchor instructions.
- `backend/functions/visual/visual_renderer.py` — render/mux timing trace and correct anchor timing precision classification.
- `backend/Wav2Lip/inference.py` — phase-level inference and optional CUDA memory profiling logs.
- `backend/functions/pipeline/video_main_function.py` — script, concurrent Wav2Lip/visual, and total pipeline timing.
- `backend/functions/video/combine_videos_function.py` — overlay/concat timing and removal of the unnecessary post-overlay probe.
- `backend/Wav2Lip/inference.py` (Wav2Lip submodule) — timing instrumentation only on top of pre-existing submodule modifications; its worktree also contains unrelated pre-existing changes (`audio.py`, `results/README.md`, `face.png`, `inputs/`, and `wav2lip_env/`), which were preserved.
- `backend/tests/test_phase3_4_narration_sync.py` — checks for bounded stage overlap and sentence-cue estimated classification, alongside the existing Phase 3.4 sync checks.
- `backend/tools/phase3_5_samples/cpu_semantic_5s.mp4` — CPU semantic render + synthetic silent-audio mux sample.
- `phase3_5_implementation_handover.md` — this report.

No dependencies were added or removed. `backend/tests/` is ignored by this repository's `.gitignore`, so the test file is available in the working tree but does not appear in normal Git status. The Wav2Lip timing edit is inside its own submodule and is a nested worktree change; it must be reviewed/committed within that submodule if retained. The total incremental LOC cannot be computed reliably against HEAD because extensive Phase 1–3 changes were already uncommitted at task start; this phase adds targeted timing and synchronization checks and changes no renderer architecture.

## Validation

- `84 passed`, including Phase 3.4 synchronization, renderer stabilization, LLM migration, visual engine, LangGraph pipeline, cache and semantic matcher suites; 30 renderer subtests passed.
- Python syntax compilation passed for pipeline, image, storyboard, FFmpeg assembly and Wav2Lip inference modules.
- `git diff --check` passed except pre-existing line-ending warnings on unrelated changed files.
- A separate existing storyboard integration test could not be collected because it imports `split_script_into_smart_chunks`, which is absent in the current working tree; this was not modified.
- No live LLM/TTS calls and no Wav2Lip model inference were performed.

## Sample output

- CPU semantic scene: `backend/tools/phase3_5_samples/cpu_semantic_5s.mp4`.
- Prior Phase 3.4 topic fixtures remain in `backend/tools/phase3_4_samples/`; they were not regenerated as matched production benchmarks in this phase.

## Reproduction

From the repository root:

```powershell
python -m pytest backend/tests/test_cerebras_migration.py backend/tests/test_hybrid_visual_engine.py backend/tests/test_langgraph_pipeline.py backend/tests/test_prev_videos_cache.py backend/tests/test_semantic_visual_matcher.py backend/tests/test_phase3_4_narration_sync.py backend/tools/test_semantic_animation_stabilization.py -q
python -m py_compile backend/functions/pipeline/create_audio_image_function.py backend/functions/image/get_image_function.py backend/functions/script/storyboard_schema.py backend/functions/video/combine_videos_function.py backend/functions/pipeline/video_main_function.py backend/Wav2Lip/inference.py
ffprobe -v error -show_entries stream=codec_type,codec_name,width,height,avg_frame_rate,duration -show_entries format=duration -of json backend/tools/phase3_5_samples/cpu_semantic_5s.mp4
```

## Gemini validation instructions and remaining work

Run a matched static and animation-enabled TCP tutorial with the same narration, scene count, presenter, output settings, and cache state. Capture per-scene TTS, image search, Pillow render, Wav2Lip initialization/detection/inference/composition/mux, visual animation render/mux, overlay encode, concat, total wall time, process RSS, and CUDA peak allocated. Repeat cold and warm cache. Validate with Cerebras and Edge TTS only if available; record requests/tokens/provider time separately and confirm no per-scene animation calls. Check Binary Search, TCP, Round Robin, Gradient Descent, Power BI, and one static tutorial; inspect the actual sentence-level SRT and classify anchor timing as estimated unless the provider emits one-word cues. Verify 1280×720 30 FPS final contract, 25 FPS semantic clips, audio completeness, presenter placement, CPU-only semantic rendering, and no CUDA OOM. Do not enable animation by default until the matched end-to-end and visual acceptance checks pass.

PARTIAL IMPLEMENTATION
