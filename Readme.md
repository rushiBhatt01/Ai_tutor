# AI Tutor

AI Tutor turns a lesson topic into a narrated, scene-based tutorial video. It combines script and storyboard planning, readable educational slides, restricted image retrieval, speech synthesis, presenter composition, and resumable video assembly.

The project addresses a practical authoring problem: producing a coherent video requires several separate steps such as lesson planning, visual selection, narration, timing, and media composition. AI Tutor connects those steps through one backend pipeline while preserving a static, CPU-compatible production mode.

## Highlights

- **Structured lesson planning:** LangGraph coordinates script, storyboard, visual specifications, and scene ordering through the configured LLM provider.
- **Educational slides:** Pillow renders adaptive layouts, comparison tables, equations, code panels, process diagrams, cycles, and concept maps at 1280x720.
- **Restricted image retrieval:** eligible physical subjects can use the configured Pixabay, Wikimedia Commons, or Unsplash adapters. The visual router sends unsuitable scientific processes, mathematical plots, code, analogies, and abstract concepts to local slides.
- **Candidate ranking and safety:** CLIP ranks downloaded candidates when available; provider pacing, request deadlines, host checks, cache reuse, and deterministic slide fallback bound retrieval behavior.
- **Scene narration:** Edge TTS creates audio for each scene. The Sophia presenter maps to the Indian female voice `en-IN-NeerjaNeural`.
- **Presenter modes:** the release profile uses a static presenter and works without a GPU. Wav2Lip remains available as an optional presenter path when its weights and runtime are configured.
- **Video assembly and recovery:** FFmpeg builds scene clips and the final H.264/AAC video. Checkpoints record stage state for recovery; cache filenames are safe across operating systems.
- **Experimental visuals:** semantic animation and advanced semantic slides remain disabled by default. Their independent production acceptance is pending.

Groq availability fallback is independently accepted for local opt-in use on eligible synchronous plain-text calls. It remains disabled by default. The shared script provider can substitute Groq for the second Cerebras attempt after an eligible availability failure and retain Gemini as the final configured fallback. JSON, strict structured requests and the separate slide planner keep their existing paths. See the [Phase 8.4 acceptance](project_reports/validation/phase8_4_groq_independent_acceptance.md).

## Architecture

```mermaid
flowchart LR
    User[Topic and lesson settings] --> Plan[LangGraph script and storyboard]
    Plan --> Scene[Scene specifications and visual routing]
    Scene --> Audio[Edge TTS scene audio]
    Scene --> Local[Pillow slides and native diagrams]
    Scene --> Search[Eligible image retrieval]
    Search --> Rank[Candidate checks, CLIP ranking, and cache]
    Audio --> Video[Scene video assembly]
    Local --> Video
    Rank --> Video
    Video --> Presenter[Static presenter or optional Wav2Lip]
    Presenter --> FFmpeg[FFmpeg composition and concat]
    FFmpeg --> Cache[Run artifact and topic cache]
    Cache --> Output[Final tutorial MP4]
```

Planning and scene preparation use existing pipeline workers. External image retrieval is conditional on both the feature setting and the restricted route chosen for the scene. Semantic animation is not enabled in the release profile.

## Topic-to-video workflow

1. The API validates lesson settings and checks the topic cache when appropriate.
2. The LangGraph workflow creates the script, storyboard, slide specifications, and visual strategy.
3. Audio synthesis and visual preparation run through the existing scene pipeline. Visuals use Pillow, eligible image retrieval, or a deterministic Pillow fallback.
4. The presenter path produces scene video using the selected mode. The release setting is static.
5. FFmpeg composes and concatenates the ordered scene clips and audio.
6. The pipeline publishes or returns the final artifact and updates checkpoint state.

More detailed module responsibilities and fallback behavior are in [ARCHITECTURE.md](ARCHITECTURE.md). Historical acceptance evidence is kept in the phase reports listed from [PROJECT_STATE.md](PROJECT_STATE.md).

## Technology stack

| Area | Technologies |
| --- | --- |
| Backend API | Python, FastAPI, Pydantic |
| Lesson workflow | LangGraph, LangChain, configured Cerebras/Gemini/Cohere integrations |
| Slide and diagram rendering | Pillow |
| Image ranking | PyTorch and Transformers CLIP, with deterministic fallback |
| Narration | Microsoft Edge TTS |
| Video | FFmpeg, OpenCV; optional Wav2Lip/PyTorch presenter mode |
| Frontend | Next.js 14, React 18 |
| Optional queued deployment | FastAPI job API, MongoDB-backed job state, local or approved OCI artifact storage |

## Repository map

```text
backend/
  main.py, jobs_api.py                 FastAPI and queued-job endpoints
  functions/
    script/                            Script, storyboard, schema, provider workflow
    image/                             Slide specs, image adapters, CLIP ranking
    visual/                            Visual routing, artifacts, Pillow integration
    audio/                             Edge TTS generation
    video/                             Scene rendering and FFmpeg composition
    pipeline/                          Run orchestration, cache and checkpoints
  tools/                               Focused tests and deterministic fixtures
  requirements.txt
frontend/topic2explanation/            Next.js application
Readme.md                               Setup and project overview
ARCHITECTURE.md                        Technical pipeline and recovery details
PROJECT_STATE.md                       Phase status and acceptance summary
```

Model weights, run outputs, local caches, and environment files are local artifacts and are not required in a source release.

## Local setup

### Prerequisites

- Python 3.10 or newer.
- Node.js 18 or newer and npm.
- FFmpeg available on `PATH`.
- API credentials for an LLM provider. Image provider credentials are optional.
- Wav2Lip model weights and a compatible runtime only when selecting the Wav2Lip presenter mode.

### Install

From the repository root:

```powershell
git clone https://github.com/rushiBhatt01/Ai_tutor.git
cd Ai_tutor
git submodule update --init --recursive

cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Create a local, untracked `backend/.env` file with the settings required by your chosen providers and runtime. Do not commit credentials. The project does not require image-provider keys for offline slide rendering.

In a second terminal:

```powershell
cd frontend/topic2explanation
npm install
```

### Environment reference

Use deployment secret storage for production credentials. The following names are configuration keys, not values:

| Variable | Purpose |
| --- | --- |
| `CEREBRAS_API_KEY`, `CEREBRAS_MODEL` | Primary configured LLM integration and model |
| `GROQ_FALLBACK_ENABLED=false`, `GROQ_API_KEY` | Optional Groq availability fallback for eligible synchronous plain-text calls |
| `GEMINI_API_KEY` / `GOOGLE_API_KEY`, `COHERE_API_KEY` | Optional provider integrations/fallbacks |
| `PIXABAY_API_KEY`, `UNSPLASH_ACCESS_KEY` | Optional image-provider credentials |
| `IMAGE_PROVIDERS` | Enabled provider adapters; default is Pixabay, Wikimedia Commons, and Unsplash |
| `IMAGE_SEARCH_ENABLED=true` | Enables external retrieval behind restricted visual routing |
| `SEMANTIC_ANIMATION_ENABLED=false` | Keeps semantic animation off in the release profile |
| `SEMANTIC_SLIDES_ENABLED=false` | Keeps experimental semantic slide planning and panels off |
| `CPU_ONLY=true`, `CUDA_VISIBLE_DEVICES=-1` | CPU-compatible execution |
| `AVATAR_MODE=static` | Presenter mode used for the validated local release profile |
| `JOB_QUEUE_ENABLED=true` | Enables the queued job API in production |
| `PIPELINE_JOB_MODE=true` | Worker-side artifact-return behavior used by the Oracle worker |
| `API_USERNAME`, `API_PASSWORD` | API Basic Auth credentials; production requires non-default values |
| `MONGO_URI` | Production job-state/database connection |
| `ARTIFACT_BACKEND`, `ARTIFACT_DIR`, `STATE_DIR` | Local or explicitly approved OCI artifact storage and local state paths |
| `CORS_ORIGINS` | Allowed browser origins |

For OCI storage, follow the deployment eligibility controls in `backend/deployment_settings.py`; setting an artifact backend alone is not sufficient.

Example local values, with placeholders only:

```dotenv
CEREBRAS_API_KEY=<your-cerebras-key>
GEMINI_API_KEY=<your-gemini-key>
GROQ_API_KEY=<your-groq-key>
GROQ_FALLBACK_ENABLED=false
SEMANTIC_SLIDES_ENABLED=false
SEMANTIC_ANIMATION_ENABLED=false
CPU_ONLY=true
AVATAR_MODE=static
IMAGE_SEARCH_ENABLED=true
```

### Run locally

Terminal 1, from `backend/` with the virtual environment active:

```powershell
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Terminal 2, from `frontend/topic2explanation/`:

```powershell
npm run dev
```

Open `http://localhost:3000`. The FastAPI OpenAPI UI is at `http://127.0.0.1:8000/docs`.

## API endpoints

| Method and path | Purpose |
| --- | --- |
| `GET /healthz` | Process health |
| `GET /readyz` | Readiness, including queued-worker readiness when enabled |
| `POST /videoCreate` | Create/stream a tutorial; uses Basic Auth |
| `GET /checkVideoCache/{topic_name}` | Check topic cache |
| `GET /prevVideos`, `GET /api/videos/list` | List cached videos |
| `GET /api/pipeline/runs/{run_id}/status` | Read checkpoint and recovery state |
| `POST /api/pipeline/runs/{run_id}/resume` | Resume an interrupted pipeline run |
| `GET /api/pipeline/runs/{run_id}/events` | Stream run events as server-sent events |
| `POST /api/jobs` | Queue a lesson request when job mode is enabled |
| `GET /api/jobs/{job_id}` | Read queued-job status |
| `POST /api/jobs/{job_id}/retry` | Retry a failed queued job within its attempt limit |
| `GET /api/jobs/{job_id}/video` | Download a completed queued-job artifact |

The request schema and interactive endpoint details are available from `/docs`. Configure Basic Auth and production settings before exposing the API.

## Verified results

| Evidence | Result | Scope |
| --- | --- | --- |
| Live Power BI / Power Query generation | 72.19 seconds; 78.72-second 1280x720 H.264/AAC video; quality acceptance 8.55/10 | One live local run, six scenes, static presenter; five Cerebras HTTP inference requests and six TTS calls. Image search was enabled but all scenes routed to Pillow, so no external retrieval was exercised. |
| Local CPU replay | 10 successful offline replays, 6.87 to 56.43 seconds; 561.6 MiB peak working set | Windows, static presenter, saved or synthetic inputs; not a live-provider timing comparison. |
| Cache publication V2 | 38/38 focused cache tests; 232 passed plus the same three historical suite issues | Independent acceptance found zero new regressions; existing Power BI artifact hash and cache-hit bypass verified. |
| Adaptive renderer | Independent Phase 5.34D acceptance: 13/13 focused, 17/17 deterministic and 7/7 unseen fixtures; 67.78 ms matched aggregate mean | Renderer and fixture scope, not end-to-end tutorial performance. |

The reports do not establish historical end-to-end performance parity: a comparable pre-adaptive source baseline was unavailable.

## Testing

Use the project Python environment with backend requirements installed. The verified test runner was pytest 9.2.0, which includes subtests. In a fresh development environment install pytest as a test tool alongside the backend requirements. Have FFmpeg and FFprobe on PATH for the local assembly check. Run from the repository root in PowerShell.

```powershell
$env:PYTHONUTF8 = "1"
$env:CPU_ONLY = "true"
$env:CUDA_VISIBLE_DEVICES = "-1"
$env:AVATAR_MODE = "static"
$env:IMAGE_SEARCH_ENABLED = "false"
backend/.venv/Scripts/python.exe backend/tools/offline_pytest.py backend/tests backend/tools --continue-on-collection-errors -q -rs
```

For focused verification use the same environment and select the relevant modules.

```powershell
backend/.venv/Scripts/python.exe backend/tools/offline_pytest.py backend/tests/test_chunk_id_alignment.py backend/tests/test_cache_lookup_refactor.py backend/tests/test_pipeline_storyboard_integration.py -q
backend/.venv/Scripts/python.exe backend/tools/offline_pytest.py backend/tools/test_phase8_3a_groq_fallback.py -q
backend/.venv/Scripts/python.exe backend/tools/offline_pytest.py backend/tools/test_phase7_5_semantic_slides.py backend/tools/test_phase7_6a_1_planner.py backend/tools/test_phase7_6a_2_planner.py -q
backend/.venv/Scripts/python.exe backend/tools/offline_pytest.py backend/tools/test_cache_publication_hotfix.py backend/tests/test_prev_videos_cache.py backend/tests/test_cache_lookup_refactor.py backend/tests/test_pipeline_storyboard_integration.py -q
```

The maintained runner adds backend to the Python import path, substitutes dummy provider settings, disables dotenv loading and starts with Groq and both semantic flags off. Pytest fixtures can exercise enabled branches locally. The Python audit hook blocks external DNS resolution and socket connections and returns failure on a blocked event. The live Edge TTS CLI test is explicitly skipped because subprocess networking is outside the Python hook. Its failure handling and subtitle tests run offline. Use a network-isolated environment for stronger process-level enforcement.

Keep both test directories, the two semantic prototype fixture modules, the 19 animation fixture/regression JSON files, the Benjamin presenter image and both semantic icon sets with their source manifests and licenses. The cache tests create temporary files. Model weights, provider keys, old tutorials and saved benchmark runs are unnecessary. Phase 7.5 optionally checks old JPEGs when available and uses a tracked image for reference coverage on a fresh checkout.

The [Phase 9.2 handover](project_reports/handovers/phase9_2_test_maintenance_and_hygiene.md) records the migration results and proposed file list. The checkout must contain those proposed files to reproduce this run. The historical [Groq acceptance](project_reports/validation/phase8_4_groq_independent_acceptance.md) covers local opt-in use. Advanced semantic slides and semantic animation remain experimental and default-off.

## Repository navigation

The existing Graphify index supports targeted code discovery. Check freshness with `backend/.venv/Scripts/graphify.exe check-update .` and query an area with `backend/.venv/Scripts/graphify.exe query "invoke_with_fallback" --budget 300`. Refresh stale source using the installed `update . --no-cluster` workflow. Check graph findings against source. The local graph and agent instructions are ignored artifacts and may need separate setup in a fresh checkout.

## Known limitations

- Overall Phase 5.6 acceptance is conditional. Matched end-to-end parity against a pre-adaptive release is unverified.
- The real Oracle Linux/ARM64 host, its font metrics, FFmpeg throughput, and OCI storage permissions were not directly validated.
- Live external-image retrieval quality and latency were not exercised by the accepted Power BI video because restricted routing selected local slides for every scene.
- Semantic animation remains opt-in and disabled by default.
- Advanced semantic slides remain experimental and default-off. Planner factual grounding and maximum-batch reliability are unresolved.
- Groq acceptance is conditional and applies to local opt-in synchronous plain-text fallback. Clean-environment dependency resolution, live Gemini recovery, broader quality sampling and matched tutorial timing remain unverified.
- The live speech integration case requires network access and is skipped by the offline runner. Clean dependency installation and cross-platform rendering still require separate verification.
- A cross-process first-publication race on a shared Linux cache directory remains a limitation.

## Future improvements (not implemented)

- Semantic icon-based rendering using Lucide, Tabler, or compatible SVG assets.
- Topic-aware icon selection through the existing slide planner.
- Richer educational illustrations using the current visual architecture.
- Consider semantic-animation default-on only after independent acceptance.
- Matched FFmpeg performance investigation without reducing output quality.
- Controlled live external-image retrieval validation.

## Documentation

- [Technical architecture](ARCHITECTURE.md)
- [Project status and deferred work](PROJECT_STATE.md)
- [Phase 5.6 independent acceptance](project_reports/validation/phase5_6_final_acceptance_report.md)
- [Cache publication V2 independent acceptance](project_reports/validation/cache_publication_v2_acceptance_report.md)
- [Live video quality acceptance](project_reports/validation/live_video_quality_acceptance_report.md)
