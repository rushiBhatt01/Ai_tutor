# Phase 5.5 Production Integration and Performance

Branch `wave2lip-integration`. Developer verification on Windows using the Oracle CPU-only settings.

## Production changes

| File | Change | Lines |
|---|---|---:|
| `backend/functions/image/get_image_function.py` | Preserve code lines, empty lines and indentation (tabs display as four-space stops). Measure each line in the existing monospace font and show a visible ellipsis plus a warning on width or line-count overflow. Reserve timeline axis and marker clearance from the measured badge ink bounds. Remove the unused gradient calculation. Carry supplied code in the visual manifest. | +28 / −8 |
| `backend/functions/visual/visual_renderer.py` | Pass supplied code to the shared renderer on the fallback path. The validated spec retains precedence over the matching legacy manifest. | +1 / −0 |

Net **+21 production LOC** relative to the incoming files. The existing planner still supplies its current fields, and the production adapter still initializes `code_snippet` to `None`. The change supports supplied snippets through the renderer and its existing fallback interface. No dependencies, provider calls, pipeline stages, routing changes or toggle changes were added.

## Production path verified

1. The script LangGraph creates and routes the storyboard. `video_main()` validates the storyboard and persists visual plan/spec artifacts.
2. `create_audio_image()` calls the existing batched slide planner once. It assembles scene-ID-keyed entries, consults the restricted routing result for retrieval and prepares Pillow slides on the image worker while the caller synthesizes the existing narration in scene order.
3. `get_image()` creates one shared renderer and records slide hashes and scene fingerprints. The visual pipeline verifies manifest provenance before reusing a slide. When a slide needs rebuilding, `_render_scene_concept_slide()` uses the same Pillow renderer and merges validated fields with compatible legacy metadata.
4. The independent presenter and visual jobs generate scene videos from the same audio and IDs. The static presenter branch uses FFmpeg and a local image. `combine_videos()` matches scene clips, overlays the presenter at `(968,438)` with 250×220 dimensions and concatenates the scenes in numeric order. The renderer reserve remains `[965,435,1220,660]`.

## Benchmark method and baseline limits

`temp/phase5_5/replay.py` invokes the production pipeline with a saved storyboard checkpoint and a fresh run directory for each replay. The two runs per topic keep the storyboard, audio, slide planner inputs, local image fixture, avatar, FFmpeg and CPU settings fixed. Cloud and photosynthesis replay their archived scene narration exactly. Binary Search derives a three-scene storyboard from the existing binary-search fixture captions. Power BI reuses its saved storyboard. Those two use WAV narration prepared once with Windows' local Microsoft David Desktop speech engine. The timed replay copies all WAVs. This holds audio fixed without incurring Edge TTS requests and does not benchmark the local speech synthesis step.

The baseline replay pairs use the existing deterministic slide planner path with provider keys disabled. Approved retrieval uses an offline candidate fixture. Retrieval values therefore measure fixture lookup and may round to zero. Cloud additionally checks an archived source record with genuine attribution and hashes. A separate Binary Search replay supplies a recorded native-flowchart fixture to the production normalizer and produces a complete video. Those two coverage runs are distinct from the repeated timing group.

The available Phase 5.2 artifacts verify pre-Gamma renderer-only performance at **44.61 ms mean** across six slide fixtures. I found benchmark JPEGs and JSON but no verified Phase 5.2 source snapshot in the available history, stash or phase artifacts. The repository HEAD `e56e60e` predates the accepted Phase 5.2 working-tree changes. The earlier archived live video runs vary in provider, narrator or pipeline conditions. These sources cannot establish a matching pre-Gamma total. The measurements below establish current CPU replay timings and variability. Historical end-to-end parity remains open. Full live storyboard generation, live Edge TTS and production retrieval latency were outside the controlled replay.

Configuration used in the runner `CPU_ONLY=true`, `CUDA_VISIBLE_DEVICES=-1`, `AVATAR_MODE=static`, `SEMANTIC_ANIMATION_ENABLED=false`, and `IMAGE_SEARCH_ENABLED=true` with the existing restricted routing gate. Python's socket audit hook blocked external addresses. The test ran locally with these settings. The Oracle host and OCI storage were outside this verification.

## Current controlled replay timings

Load covers routing and writing the saved storyboard checkpoint. Plan is deterministic slide planning. Audio copy and retrieval are replay operations. Slide time is summed from the production manifest. The scene stage is wall time for parallel static presenter and visual work. Compose includes overlays and concat. Total starts at `video_main()` and includes planning, audio/visual prep and final assembly. Positive delta is output container duration minus total source narration duration.

| Topic / run | Scenes | Load (ms) | Plan (ms) | Audio copy (ms) | Retrieval (ms) | Slide render (ms) | Scene stage (s) | Compose (s) | Wall (s) | Output (s) | Delta (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| binary 1 | 3 | 12.7 | 0.12 | 21.1 | 0 | 64 | 4.87 | 4.80 | 9.92 | 9.01 | +118 |
| binary 2 | 3 | 22.5 | 0.13 | 19.7 | 0 | 63 | 3.53 | 4.70 | 8.52 | 9.01 | +118 |
| power bi 1 | 3 | 17.8 | 0.13 | 30.8 | 0 | 77 | 4.42 | 7.66 | 12.39 | 16.49 | +86 |
| power bi 2 | 3 | 23.6 | 0.13 | 23.6 | 0 | 79 | 4.87 | 7.57 | 12.74 | 16.49 | +86 |
| cloud 1 | 5 | 19.5 | 0.32 | 114.6 | 0 | 217 | 18.73 | 35.79 | 55.00 | 85.89 | +137 |
| cloud 2 | 5 | 31.8 | 1.05 | 34.7 | 0 | 186 | 18.33 | 37.55 | 56.43 | 85.89 | +137 |
| photosynthesis 1 | 5 | 29.0 | 0.33 | 179.6 | 0 | 188 | 17.33 | 27.18 | 45.21 | 88.36 | +139 |
| photosynthesis 2 | 5 | 27.0 | 0.89 | 38.7 | 0 | 93 | 15.22 | 26.78 | 42.30 | 88.36 | +139 |
| Cloud with provenance 1 | 5 | 18.1 | 0.30 | 53.8 | 0 | 220 | 17.13 | 29.06 | 46.68 | 85.89 | +137 |
| Binary with native flowchart 1 | 3 | 15.6 | 3.32 | 55.4 | 0 | 125 | 2.77 | 3.83 | 6.87 | 9.01 | +118 |

The Windows process sample recorded **561.6 MiB peak working set** for the Python replay process during the paired run sequence. This is a process lifetime peak through the sample time, for the Python process alone. There is no historical memory comparison. The samples show FFmpeg scene work and final composition dominate current replay time. The stages can overlap and their individual timings should not be summed to calculate wall time.

## Videos and raw artifacts

Each completed run preserves its storyboard, visual manifests, checkpoint, slide JPEGs, audio WAVs, scene clips and final MP4. The two added coverage replays are listed last.

| Fixture | Complete videos |
|---|---|
| Binary Search | [Run 1](../../temp/phase5_5/runs/binary_search_20261216_192234/final_video.mp4) · [Run 2](../../temp/phase5_5/runs/binary_search_20261216_192245/final_video.mp4) |
| Power BI | [Run 1](../../temp/phase5_5/runs/power_bi_data_transformation_20261216_192257/final_video.mp4) · [Run 2](../../temp/phase5_5/runs/power_bi_data_transformation_20261216_192310/final_video.mp4) |
| Cloud architecture | [Run 1](../../temp/phase5_5/runs/cloud_computing_data_center_server_racks_architecture_20261216_192324/final_video.mp4) · [Run 2](../../temp/phase5_5/runs/cloud_computing_data_center_server_racks_architecture_20261216_192420/final_video.mp4) |
| Photosynthesis | [Run 1](../../temp/phase5_5/runs/photosynthesis_in_plant_chloroplasts_20261216_192517/final_video.mp4) · [Run 2](../../temp/phase5_5/runs/photosynthesis_in_plant_chloroplasts_20261216_192603/final_video.mp4) |
| Native Binary Search flowchart | [Final MP4](../../temp/phase5_5/runs/binary_search_20261216_192848/final_video.mp4) |
| Cloud with archived provenance | [Final MP4](../../temp/phase5_5/runs/cloud_computing_data_center_server_racks_architecture_20261216_192731/final_video.mp4) |

Raw timing and stream metadata are in [paired results](../../temp/phase5_5/replay_results.json), [cloud provenance results](../../temp/phase5_5/replay_results_cloud.json) and [native-flowchart results](../../temp/phase5_5/replay_results_binary.json). See [paired logs](../../temp/phase5_5/replay.log), [cloud logs](../../temp/phase5_5/cloud_provenance_replay.log), [native logs](../../temp/phase5_5/native_replay.log) and [memory sample](../../temp/phase5_5/memory_sample.json). The existing FFmpeg stream-copy concat logged small AAC DTS adjustments on some outputs. Final container durations were 86–139 ms longer than the sum of scene narration across these 3- and 5-scene examples. The scene checks below describe the scope of sync verification.

## Replay commands

Run from the repository root. The default run performs two fresh replays of each topic. Windows System.Speech is used only to create the two local WAV fixtures when missing. The paired group predates addition of full provenance metadata to the cloud fixture. The replay script now uses the complete metadata on future runs.

```powershell
$py = 'backend/.venv/Scripts/python.exe'
& $py -X utf8 temp/phase5_5/replay.py
$env:PHASE55_REPLAY_REPEATS = '1'
$env:PHASE55_NATIVE_BINARY = 'true'
& $py -X utf8 temp/phase5_5/replay.py binary
& $py -X utf8 temp/phase5_5/replay.py cloud
& $py -X utf8 temp/phase5_5/summarize.py
& $py -X utf8 temp/phase5_5/inspect_replay.py
```

## Media and regression verification

- All ten replays produced 1280×720 H.264/AAC final videos with accepted scene manifests. The compositor requested 30 FPS and ffprobe reported 30/1 or 30000/1001 after concat. The inspection decoded one complete output per topic, verified three or five ordered scenes, and checked per-scene composed clip duration against the source audio. The largest absolute per-scene container difference was **41.0 ms**. This checks order, decode and duration, with sync precision limited to the media timestamps and durations.
- I inspected the [frame contact sheet](../../temp/phase5_5/video_contact_sheet.jpg). The native Binary Search flowchart and the cloud reference both stay clear of the presenter. The cloud run accepted one attributed `web_image` and used native slides without fetching images from the Internet. Photosynthesis used Pillow. A second visual pass on the native Binary Search run found **3/3 cache hits** and identical clip modification times. [Inspection evidence](../../temp/phase5_5/inspection.json)
- **15 focused tests passed** in 16.40 s. They include the original 13, multiline/code parity with a visible overflow check, and timeline badge clearance and order. **17/17 deterministic visual fixtures passed**, including presenter-margin pixels, reference containment and expected overflow. The local Phase 5.34D report contains only `CHECK_PERSIST`. I used the conditional verdict and defect list in PROJECT_STATE.md. Gemini's seven unseen fixture inputs were unavailable locally.
- The broad suite ran once after final changes. **203 passed, 1 historical failure, 2 historical collection errors, 30 subtests passed, 1 deselected** in 31.63 s. The historical failure still calls the removed `generate_image_queries` API. The collection errors still reference the missing `functions/cache_utils.py` and `split_script_into_smart_chunks`. The known provider-dependent `test_successful_llm_generation` was deselected. The remaining legacy storyboard tests used their local mocks with Cerebras disabled for that test class. The socket guard reported zero blocked external events on the focused and broad runs. [Focused log](../../temp/phase5_5/focused_pytest.txt) · [Visual fixture log](../../temp/phase5_5/visual_fixtures.txt) · [Broad log](../../temp/phase5_5/broad_pytest.txt)

```powershell
$env:PYTHONPATH = 'backend'
$env:CPU_ONLY = 'true'
$env:CUDA_VISIBLE_DEVICES = '-1'
$env:AVATAR_MODE = 'static'
$env:SEMANTIC_ANIMATION_ENABLED = 'false'
$env:IMAGE_SEARCH_ENABLED = 'false'
$py = 'backend/.venv/Scripts/python.exe'
& $py -X utf8 temp/phase5_5/visual_fixtures/verify.py
& $py -X utf8 temp/phase5_5/offline_pytest.py backend/tools/test_phase5_2_slides.py backend/tools/test_semantic_animation_stabilization.py::SemanticAnimationStabilizationTests::test_visual_pipeline_falls_back_to_static_when_animation_fails -q
& $py -X utf8 temp/phase5_5/offline_pytest.py backend/tests backend/tools --continue-on-collection-errors -q -k 'not test_successful_llm_generation'
```

## Graphify status

The existing graph was current when reviewed. Targeted queries located the slide renderer and fallback, scene video generator and FFmpeg compositor. After source changes, the local AST refresh completed with **4,969 nodes and 8,579 edges**. The refreshed fallback node includes the new regression test. A final `check-update .` returned no pending update. Graphify reported the existing vendored extraction warnings and CLI/skill version mismatch. The refresh used no LLM. [Graphify refresh log](../../temp/phase5_5/graphify_update.txt)

## Phase 5.6 handoff

**Ready for independent review of the corrections, integration and local CPU compatibility. Historical performance parity remains open.** Independent QA should keep the current measured replay results separate from the 5.2 renderer-only benchmark. A verified pre-Gamma renderer snapshot and identical replay inputs are needed to close the end-to-end comparison. Full live latency, Oracle-host verification, Gemini's unseen fixture rerun and very small reference labels in dense layouts remain outside this result.
