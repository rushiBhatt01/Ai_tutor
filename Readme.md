# AI Tutor

AI Tutor turns a lesson topic into a narrated, scene-based tutorial video. It combines script and storyboard planning, readable educational slides, restricted image retrieval, speech synthesis, presenter composition, and resumable video assembly.

The project addresses a practical authoring problem: producing a coherent video requires several separate steps such as lesson planning, visual selection, narration, timing, and media composition. AI Tutor connects those steps through one backend pipeline while preserving a static, CPU-compatible production mode.

## Highlights

- **Structured lesson planning:** LangGraph coordinates script, storyboard, visual specifications, and scene ordering through the configured LLM provider.
- **Educational slides:** Pillow renders adaptive layouts, comparison tables, equations, code panels, process diagrams, cycles, and concept maps at 1280x720.
- **Restricted image retrieval:** eligible physical subjects can use the configured Pixabay, Wikimedia Commons, or Unsplash adapters. The visual router sends unsuitable scientific processes, mathematical plots, code, analogies, and abstract concepts to local slides.
- **Candidate ranking and safety:** CLIP ranks downloaded candidates when available; provider pacing, request deadlines, host checks, cache reuse, and deterministic slide fallback bound retrieval behavior.
- **Scene narration:** Edge TTS creates audio for each scene. The configured voice is selected through the existing character/voice mapping.
- **Presenter modes:** the release profile uses a static presenter and works without a GPU. Wav2Lip remains available as an optional presenter path when its weights and runtime are configured.
- **Video assembly and recovery:** FFmpeg builds scene clips and the final H.264/AAC video. Checkpoints record stage state for recovery; cache filenames are safe across operating systems.
- **Opt-in semantic animation:** a validated semantic timeline renderer exists, but production routing remains disabled by default.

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
| `GEMINI_API_KEY` / `GOOGLE_API_KEY`, `COHERE_API_KEY` | Optional provider integrations/fallbacks |
| `PIXABAY_API_KEY`, `UNSPLASH_ACCESS_KEY` | Optional image-provider credentials |
| `IMAGE_PROVIDERS` | Enabled provider adapters; default is Pixabay, Wikimedia Commons, and Unsplash |
| `IMAGE_SEARCH_ENABLED=true` | Enables external retrieval behind restricted visual routing |
| `SEMANTIC_ANIMATION_ENABLED=false` | Keeps semantic animation off in the release profile |
| `CPU_ONLY=true`, `CUDA_VISIBLE_DEVICES=-1` | CPU-compatible execution |
| `AVATAR_MODE=static` | Presenter mode used for the validated local release profile |
| `JOB_QUEUE_ENABLED=true` | Enables the queued job API in production |
| `PIPELINE_JOB_MODE=true` | Worker-side artifact-return behavior used by the Oracle worker |
| `API_USERNAME`, `API_PASSWORD` | API Basic Auth credentials; production requires non-default values |
| `MONGO_URI` | Production job-state/database connection |
| `ARTIFACT_BACKEND`, `ARTIFACT_DIR`, `STATE_DIR` | Local or explicitly approved OCI artifact storage and local state paths |
| `CORS_ORIGINS` | Allowed browser origins |

For OCI storage, follow the deployment eligibility controls in `backend/deployment_settings.py`; setting an artifact backend alone is not sufficient.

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

Run the focused cache and cross-platform filename tests from the repository root:

```powershell
$env:PYTHONPATH = "backend"
$env:CPU_ONLY = "true"
$env:CUDA_VISIBLE_DEVICES = "-1"
$env:AVATAR_MODE = "static"
$env:SEMANTIC_ANIMATION_ENABLED = "false"
backend/.venv/Scripts/python.exe -m pytest backend/tools/test_cache_publication_hotfix.py backend/tests/test_prev_videos_cache.py -q
```

The accepted result was 38 passed. The broad offline acceptance run reported one historical failure and two historical collection errors; see [cache_publication_v2_acceptance_report.md](project_reports/validation/cache_publication_v2_acceptance_report.md). Do not treat those existing issues as passing tests.

## Known limitations

- Overall Phase 5.6 acceptance is conditional. Matched end-to-end parity against a pre-adaptive release is unverified.
- The real Oracle Linux/ARM64 host, its font metrics, FFmpeg throughput, and OCI storage permissions were not directly validated.
- Live external-image retrieval quality and latency were not exercised by the accepted Power BI video because restricted routing selected local slides for every scene.
- Semantic animation remains opt-in and disabled by default.
- Three historical backend test issues remain documented in the V2 acceptance report.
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
