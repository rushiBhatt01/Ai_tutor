# Live Production Smoke Report

**Date:** 16 Dec 2026\
**Topic:** Power BI: Data Transformation using Power Query\
**Pipeline run:** `power_bi_data_transformation_using_power_query_20261216_200021`

## Result

The normal production pipeline generated a real six-scene storyboard, live slide specifications, six Edge TTS audio segments, slide images, presenter clips and a valid final MP4. Total elapsed time before the final cache-publish error was **72.19 seconds**, below the project's practical 2–5 minute target. This is one live run and is not a matched historical performance comparison.

The final MP4 exists and probes successfully, but `video_main()` returned an error after FFmpeg completed: cache publication used the raw topic as a Windows filename, and the colon in `Power BI:` caused `WinError 87`. The run checkpoint is marked `FAILED` at `stitching` even though its run-directory `final_video.mp4` is complete. No retry was made.

## Configuration and Live Generation

The smoke runner loaded existing credentials from `backend/.env` without printing or storing credential values. It invoked the production `video_main()` entry point with the requested topic, intermediate explanation level and `character_name="Sophia"`.

| Setting | Value used |
|---|---|
| `CPU_ONLY` | `true` |
| `CUDA_VISIBLE_DEVICES` | `-1` |
| `AVATAR_MODE` | `static` |
| `SEMANTIC_ANIMATION_ENABLED` | `false` |
| `IMAGE_SEARCH_ENABLED` | `true` |
| Sophia voice mapping | `en-IN-NeerjaNeural` |
| LLM provider/model | Cerebras `gpt-oss-120b` |

The LangGraph pipeline created a 160-word script and a live six-scene storyboard. The batched slide planner generated specifications from that storyboard. The resulting slide manifest records `content_source: llm_slide_planner` for all six slides.

## Timing and Requests

| Operation | Measurement |
|---|---:|
| Total wall time through completed MP4 and failed cache publication | **72.19 s** |
| Script + storyboard stage | 6.520 s |
| Live Cerebras HTTP inference calls | **5 requests**, 3.894 s aggregate network time; individual: 0.398, 0.901, 1.074, 0.313, 1.208 s |
| Edge TTS | **6 requests**, 23.642 s summed per-scene call time |
| TTS + concurrent image preparation wall interval | 23.643 s |
| Static presenter video stage | 15.083 s |
| Visual stage | 13.554 s |
| Pillow slide drawing | 0.203 s summed across six slides |
| FFmpeg scene overlays | 21.289 s summed across six scenes |
| FFmpeg stream-copy concatenation | 0.205 s |

The five Cerebras HTTP requests were counted by host and timed around the actual `httpx` request calls. Slide-planning calls are included in this total. The current pipeline does not emit an isolated slide-planner timer. TTS and image preparation overlap, so those durations must not be added as fully sequential stages.

## Visual and Media Review

Live slide selection produced these layouts:

- `concept_cards`: scenes 0, 1, 4 and 5
- `architecture_diagram`: scene 2, with explicit M-language/data-lineage and engine/operation/source relationships
- `process_steps`: scene 3, with six ordered data transformation steps

All scenes were routed to native Pillow (`visual_type: pillow`). Consequently image retrieval had **0 attempts, 0 candidate downloads and 0 seconds recorded retrieval latency**. `IMAGE_SEARCH_ENABLED=true` did not force retrieval against the storyboard's visual choices. There was no external reference image to assess for relevance in this run.

The full-resolution slide contact sheet is [power_bi_live_slide_contact_sheet.jpg](../../temp/power_bi_live_slide_contact_sheet.jpg). It shows the process and relationship diagrams clearly. It also shows unused empty card slots on some concept-card slides; this is a visual quality issue for independent review. The six-slide manifest marks `fallback_used=true` because these are canvas-only visuals, not because rendering failed.

The composed five-second video frame is [power_bi_live_video_frame_5s.jpg](../../temp/power_bi_live_video_frame_5s.jpg). The static presenter is visible in the lower-right reserved area and does not cover the slide's main instructional content. The requested Indian female voice mapping was passed through the production character selection; this smoke did not perform acoustic speaker identification.

`ffprobe` verified the final file:

- **Path:** `backend/runs/power_bi_data_transformation_using_power_query_20261216_200021/final_video.mp4`
- **Video:** H.264, 1280×720, 30 FPS, 78.647 s
- **Audio:** AAC, mono, 24 kHz, 78.720 s
- **Container duration:** 78.720 s
- **Size:** 1,317,289 bytes

Audio exceeds video stream duration by about 73 ms, within the previously accepted container-level timing range. No narration truncation was observed from the file duration metadata.

## Failure and Warnings

The only terminal error was cache publication after successful final MP4 creation. `combine_videos()` attempted to rename a temporary cache file to `Power BI: Data Transformation using Power Query.mp4`; Windows rejected the colon in the filename. The exception was `[WinError 87] The parameter is incorrect`. The completed run-directory MP4 remains available for Gemini evaluation. The normal pipeline did not return success and the cached-video copy was not published.

The review did not detect a live-provider fallback. Six canvas-only routes are expected from the actual storyboard selections. No production source was modified, no dependency was added, and no second generation attempt was made.

## Graphify

`graphify check-update .` reported no pending extraction. Targeted `graphify explain` queries covered `video_main_function`, `run_script_pipeline`, `create_speech`, `render_all_visual_scenes` and `create_image_videos`, then the findings were checked against the existing production call path. The installed Graphify package (0.9.53) reports that its local skill metadata is newer (0.17.1); no upgrade or reinitialization was performed.

## Artifacts and Reproduction

- Final MP4: `backend/runs/power_bi_data_transformation_using_power_query_20261216_200021/final_video.mp4`
- Storyboard: `backend/runs/power_bi_data_transformation_using_power_query_20261216_200021/storyboard.json`
- Slide plan: `backend/runs/power_bi_data_transformation_using_power_query_20261216_200021/artifacts/visual_specs.json`
- Visual manifest: `backend/runs/power_bi_data_transformation_using_power_query_20261216_200021/visual_manifest.json`
- Captured run log: `temp/live_production_smoke.log` (contains no credential values)
- Temporary runner: `temp/live_production_smoke.py`
- Contact sheet: `temp/power_bi_live_slide_contact_sheet.jpg`
- Composed frame: `temp/power_bi_live_video_frame_5s.jpg`

The single production attempt was started with:

```powershell
backend/.venv/Scripts/python.exe temp/live_production_smoke.py
```

Do not rerun this command to improve appearance. The runner forces the requested CPU/static/animation/image-search settings in its own process, invokes the regular `video_main()` production function and uses a fresh run ID to avoid cache hits.

## Handover

The MP4 and evidence are ready for independent Gemini evaluation. Review the visible empty card slots, verify the narration acoustically, and decide whether the Windows cache-filename failure blocks acceptance. No historical matched performance parity is claimed.
