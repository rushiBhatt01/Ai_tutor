# AI Tutor — Technical Architecture

This document describes the current source architecture. The README contains installation and endpoint quick reference; phase reports retain detailed implementation and acceptance evidence.

## Request and lesson workflow

`backend/main.py` serves the synchronous `/videoCreate` endpoint and imports the shared lesson pipeline. `backend/jobs_api.py` provides the queued job endpoints when `JOB_QUEUE_ENABLED=true`. The request schema validates lesson input before submission. The worker uses the same generation pipeline and stores its completed artifact through the configured `ArtifactStorage` implementation.

`backend/functions/pipeline/video_main_function.py::video_main()` checks the topic cache for ordinary runs, creates or resumes a run checkpoint, invokes the LangGraph script/storyboard workflow, prepares scene media, builds scene video, and asks the FFmpeg compositor for the final artifact. Stage state and event history are handled by `checkpoint_manager.py`; DAG evaluation selects a safe recovery stage.

## Script, storyboard, and visual planning

- `backend/functions/script/langgraph_pipeline.py` coordinates script and storyboard steps and returns scene-level metadata.
- `create_script_function.py`, `create_storyboard_function.py`, `storyboard_schema.py`, and `llm_providers.py` define prompts, structured scene fields, and configured provider fallback behavior.
- Visual type and optional visual metadata are carried in the same storyboard response. Animation does not trigger a per-scene LLM call.
- `backend/functions/visual/visual_routing.py::route_storyboard()` applies generic suitability and feature-flag rules to each scene. `SEMANTIC_ANIMATION_ENABLED` defaults to false.

## Slides, diagrams, and visual fallback

`generate_queries_function.py` creates and normalizes slide specifications. `get_image_function.py::SlideCanvasRenderer` renders the existing adaptive layouts and native diagrams using Pillow; `backend/slide_utils.py` supplies shared text fitting and slide utilities. Specifications preserve bounded supported content such as diagram nodes, bullets and comparison rows. When image or animation rendering cannot be used, `visual_renderer.py` sends the validated `VisualSpec.input_data` through the same Pillow fallback path. Validated specification fields take precedence over legacy manifest data.

The fallback is deterministic: an unsuitable or failed external visual does not invalidate the tutorial. Reference images are contained within the layout slot, and slides reserve the presenter-safe area used by the compositor.

## Experimental semantic slides

Production integration and independent acceptance are **deferred**. With `SEMANTIC_SLIDES_ENABLED=false`, the batched slide planner uses its original 2,400-token budget and the adaptive Pillow path. The experimental 3,000-token mode adds a visual choice within that batch. The planner derives a compatible layout, checks required copy and diagram data, then validates the optional metadata. A rejected enhancement leaves valid slide content available to the stable layout. A missing required field can reject the entire batch.

Under `backend/functions/image/`, `semantic_visual.py` draws indexed arrays and labelled matrices. `advanced_semantic_visual.py` composes process and concept panels with local icon masks. Both use the existing presenter-safe zones. The visual manifest carries validated metadata. Scene and final video caches distinguish enabled results from ordinary runs. See the [closure and verification record](project_reports/handovers/phase7_6c_experimental_feature_closure.md).

## Planner provider boundaries

`backend/functions/image/generate_queries_function.py::generate_storyboard_slide_specs` directly tries Cerebras, then Gemini Flash Lite, then local deterministic slides. It owns slide normalization. The separate script workflow uses `backend/functions/script/llm_providers.py::invoke_with_fallback`. With `GROQ_FALLBACK_ENABLED=true` and a configured key, an eligible availability failure in a synchronous plain-text Cerebras request substitutes Groq for the existing second Cerebras slot. Configured Gemini remains the final fallback. JSON and strict structured requests, direct script and storyboard paths, and the slide planner do not use Groq. Redirects are rejected on the shared synchronous provider path. The default is off. [Independent Phase 8.4 acceptance](project_reports/validation/phase8_4_groq_independent_acceptance.md) is conditional for local opt-in use and documents async, proxy and timing limits.

## Restricted image retrieval

The visual router first decides whether external imagery is suitable. The current policy keeps mathematical plots, code, analogies, scientific processes, cellular imagery, anatomy, semiconductor fabrication, and abstract systems architecture on the local slide path. Eligible physical subjects and suitable technical diagrams may be sent to retrieval.

`image_providers.py::ImageSearchService.find()` selects configured provider adapters, observes per-provider pacing and the scene retrieval budget, rejects unsafe or unsuitable candidates, downloads bounded candidates, and returns a deterministic fallback if no suitable image is available. `semantic_visual_matcher.py` shares CLIP image-feature work across ranking signals when the model is available. The image cache records provider and visual metadata; cache entries are not evidence that every subject was externally retrieved.

External image use requires `IMAGE_SEARCH_ENABLED=true` and an eligible route. The accepted live Power BI tutorial made no external image request because each scene correctly routed to Pillow.

## Semantic animation

`backend/functions/visual/semantic_animation.py` validates semantic scene data and renders the supported semantic timeline through the existing Pillow and FFmpeg path. It is topic-agnostic and has a static/Pillow fallback. The storyboard schema can carry optional semantic animation data, but the production switch stays `SEMANTIC_ANIMATION_ENABLED=false`. The release configuration therefore does not request animation planning or render animation scenes. Animation timing and renderer prototype fixtures are documented in the Phase 3 reports; they do not establish production default-on acceptance.

## Narration and presenter generation

`backend/functions/pipeline/create_audio_image_function.py` coordinates scene audio and visual preparation. `backend/functions/audio/create_speech_function.py` calls Edge TTS using the selected character voice and stores scene audio and metadata. Scene identity and duration metadata are carried into video assembly to preserve order and audio/video duration compatibility.

`backend/functions/video/create_video_from_audio_function.py` selects the configured presenter path. `AVATAR_MODE=static` uses the static presenter path and does not require CUDA or Wav2Lip weights. Wav2Lip remains an optional alternative and requires its model files and supported runtime. CPU-only production keeps `CPU_ONLY=true` and hides CUDA with `CUDA_VISIBLE_DEVICES=-1`.

## FFmpeg composition

`create_image_videos_function.py` creates visual scene clips. `combine_videos_function.py::combine_videos()` pairs scene media by scene identity, applies presenter composition when configured, concatenates in scene order, and writes the final MP4. Accepted outputs are 1280×720 H.264/AAC; the final compositor uses the existing 30 FPS contract. Semantic-animation rendering, while disabled by default, uses its existing 25 FPS contract.

In Oracle worker mode, `PIPELINE_JOB_MODE=true` returns the completed run artifact into job storage rather than publishing the same artifact through the local topic cache branch. This is separate from `JOB_QUEUE_ENABLED=true`, which enables the queued HTTP API. Local cache publication uses safe cross-platform topic names and atomic replacement.

## Cache and recovery behavior

- `cache_utils.py` normalizes topic names, preserves on-disk filename casing, checks hashed entries before safe legacy matching, rejects ambiguous punctuation matches, and atomically publishes local videos.
- Checkpoints retain stage state and event history. Successful completion clears active stage errors while retaining historical error events.
- The local topic cache, queued job artifacts, and checkpoint state are distinct storage paths. Configure state and artifact directories explicitly for a deployed worker.
- The V2 acceptance verified a Power BI cache hit streamed the existing video with matching SHA-256 and bypassed lesson generation, TTS, visual work, and FFmpeg.

## Key endpoints

| Endpoint | Purpose |
| --- | --- |
| `GET /healthz`, `GET /readyz` | Liveness and configured worker readiness |
| `POST /videoCreate` | Basic-authenticated lesson generation or queued submission |
| `GET /checkVideoCache/{topic_name}` | Topic cache lookup |
| `GET /prevVideos`, `GET /api/videos/list` | Cached video listing |
| `GET /api/pipeline/runs/{run_id}/status` | Checkpoint and recovery status |
| `POST /api/pipeline/runs/{run_id}/resume` | Resume an interrupted pipeline run |
| `GET /api/pipeline/runs/{run_id}/events` | Pipeline event stream |
| `POST /api/jobs`, `GET /api/jobs/{job_id}` | Submit and inspect queued jobs |
| `POST /api/jobs/{job_id}/retry`, `GET /api/jobs/{job_id}/video` | Retry and retrieve a completed job |

FastAPI publishes the request schema and interactive API documentation at `/docs` in the local development server.

## Verification evidence and current limits

- Phase 5.6 independently accepted renderer correctness, restricted routing, and local CPU-only compatibility with an overall **CONDITIONAL PASS**.
- The live Power BI video quality assessment is **PASS, 8.55/10**. One local live generation completed in 72.19 seconds and produced a 78.72-second video.
- Cache Publication V2 is independently **PASS / APPROVED FOR RELEASE** for the tested local CPU profile and worker artifact path.
- There is no matched pre-adaptive end-to-end source baseline. Do not claim that total generation time is unchanged against such a baseline.
- Actual Oracle Linux/ARM64 rendering, fonts, FFmpeg speed, and OCI storage were not tested on the target host. Live external-image retrieval latency and relevance were not exercised in the accepted Power BI run.
- Phase 9.2 migrated the three historical test contracts and added an offline runner under backend/tools. See the [verification record](project_reports/handovers/phase9_2_test_maintenance_and_hygiene.md).

See `project_reports/validation/phase5_6_final_acceptance_report.md`, `project_reports/validation/live_video_quality_acceptance_report.md`, and `project_reports/validation/cache_publication_v2_acceptance_report.md` for acceptance evidence and reproduction details.
