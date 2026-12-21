# Cache Hotfix V2 — Final Independent Acceptance Report

**Date:** 21 Dec 2026\
**Repository:** `rushiBhatt01/Ai_tutor`\
**Branch:** `wave2lip-integration`\
**Role:** Independent QA Reviewer (no production code modified, no new dependencies, no live API calls, no tutorial regeneration)

---

## 1. Executive Verdict & Release Decision

**Verdict:** **PASS**

**Release Readiness Decision:** **APPROVED FOR RELEASE** (for the configured CPU-only local and `PIPELINE_JOB_MODE=true` Oracle worker deployment profiles, retaining `SEMANTIC_ANIMATION_ENABLED=false` and restricted image retrieval). All V1 cache defects (P1 case-preserving lookup & Linux hashed-topic misses, P2 `C++`/`C#` fuzzy collision, P2 unsanitized `Content-Disposition`, and P3 stale stage error retention) are verified closed. Broad offline regression (`232 passed, 1 historical failure, 2 historical collection errors, 30 subtests passed, 1 deselected`) matches the target baseline exactly with zero new regressions.

---

## 2. Source & Graphify Verification

- **Graphify freshness:** `graphify-out/graph.json` (`5,824,675` bytes, `5,052` nodes, `LastWriteTime = 21-12-2026 18:40:21`) postdates all V2 code edits (`18:39:08`–`18:39:32`). `graphify check-update .` exited `0` (no pending extraction; existing package `0.9.53` vs skill `0.17.1` warning only). Targeted Graphify queries (`publish_cached_video find_cached_video create_insights` and `JobStore PIPELINE_JOB_MODE combine_videos`) confirmed call/artifact graph consistency and were cross-checked directly against source.
- **Dependencies (`git diff backend/requirements.txt`):** `0` new dependencies added.
- **Production changes verified:** `backend/functions/pipeline/cache_utils.py`, `backend/main.py`, and `backend/functions/pipeline/checkpoint_manager.py`.

---

## 3. Acceptance Checklist Verification

| # | Acceptance Task | Result | Verified Evidence |
|---|---|---|---|
| 1 | Closure of all V1 cache defects (P1, both P2s, P3) | **PASS** | `find_cached_video()` scans sorted `os.listdir` entries and matches by `_filename_key()` (`--<12-hex>`) or normalized stem, returning on-disk casing; `publish_cached_video()` preserves existing matching filename under `_PUBLICATION_LOCK`; `_legacy_punctuation_key()` preserves operators and rejects multi-target ambiguity; `POST /videoCreate` uses `topic_cache_filename()` + RFC 6266 `filename*=UTF-8''`; `checkpoint_manager.update_stage_status()` clears stage/chunk `"error"` on `"COMPLETED"`. |
| 2 | Rerun all 38 focused and legacy cache tests | **PASS** | `38 passed in 24.65s` (`backend/tools/test_cache_publication_hotfix.py` + `backend/tests/test_prev_videos_cache.py`, `Blocked external socket audit events: []`). |
| 3 | Windows & simulated case-sensitive lookup, hashed filenames & republication | **PASS** | Verified `"BFS"`, `"Power BI: Query"`, `"Café — 数据转换"`, and hash-spoofing `"foo--0123456789ab"` under both Windows NTFS and patched case-sensitive `os.path.isfile`: `.lower()` lookup returned exact on-disk basename and `.upper()` republication overwrote the single existing file (`1` file on disk). *(Native Ubuntu host execution from `cache_publication_hotfix_v2_report.md` was not separately re-run on Linux from this Windows host.)* |
| 4 | `C++`, `C#`, and `C` remain distinct | **PASS** | With only `C++.mp4` present, `find_cached_video("C#")` and `find_cached_video("C")` returned `exists: False`; with all three cached, `" c++. "`, `" c#. "`, and `" c. "` each resolved strictly to `C++.mp4`, `C#.mp4`, and `C.mp4`. |
| 5 | Safe ASCII and Unicode HTTP filename headers | **PASS** | FastAPI `TestClient` `POST /videoCreate` verified ASCII-safe `Content-Disposition` headers with `filename="..."` and `filename*=UTF-8''...` across `"Power BI: Data Transformation using Power Query"`, `"Café — 数据转换"` (`filename="tutorial.mp4"` fallback + UTF-8 parameter), `'Title\r\nX-Test: injected/"'` (controls/quotes sanitized, no `\r`/`\n`), and `"100% Pure"` (`filename="tutorial.mp4"` fallback). |
| 6 | Checkpoint error clearance & historical failure preservation | **PASS** | `backend/runs/power_bi_data_transformation_using_power_query_20261216_200021/checkpoint.json` has `overall_status: "COMPLETED"`, `execution_lock: false`, `error_summary: null`, and no `"error"` key in `stages.stitching`; `logs/events.jsonl` line 10 retains the original `[WinError 87]` `ERROR` event. |
| 7 | Power BI SHA-256 parity & cache-hit bypass | **PASS** | Both `final_video.mp4` and `Power BI_ Data Transformation using Power Query--4d97a5f205b0.mp4` hash to `75ade06d48a0411b2c3546eac69b7f072d53be85066f369611464f155a96e611`. `video_main("power bi: data transformation using power query", ...)` (lowercase) returned the mixed-case cached file with `(0, 0, 0, 0, 0)` calls to `run_script_pipeline`, `create_audio_image`, `create_video_from_audio`, `run_visual_pipeline`, and `combine_videos`. Real `POST /videoCreate` streamed `1,317,289` bytes with identical SHA-256. |
| 8 | Broad offline regression suite vs expected baseline | **PASS** | `232 passed, 1 failed, 2 errors, 30 subtests passed, 1 deselected in 24.15s` (`Blocked external socket audit events: []`). Matches expected baseline cleanly; zero new regressions. |

---

## 4. Regression Evidence

### 4.1 Focused + Legacy Cache Suites (38 tests)
```powershell
$env:PYTHONPATH = "backend"
$env:CUDA_VISIBLE_DEVICES = "-1"
$env:CPU_ONLY = "true"
$env:AVATAR_MODE = "static"
$env:SEMANTIC_ANIMATION_ENABLED = "false"
$env:IMAGE_SEARCH_ENABLED = "false"
backend\.venv\Scripts\python.exe temp/phase5_5/offline_pytest.py backend/tools/test_cache_publication_hotfix.py backend/tests/test_prev_videos_cache.py -q
```
- **Observed:** `38 passed in 24.65s`, `Blocked external socket audit events: []`.

### 4.2 Broad Offline Regression Suite
```powershell
backend\.venv\Scripts\python.exe temp/phase5_5/offline_pytest.py backend/tests backend/tools --continue-on-collection-errors -q -k "not test_successful_llm_generation"
```
- **Observed:** `232 passed, 1 failed, 2 errors, 30 subtests passed, 1 deselected in 24.15s`, `Blocked external socket audit events: []`.
- **Attribution vs Baseline (`232 passed, 1 failed, 2 errors, 30 subtests, 1 deselected`):**
  - Exact match across all counters.
  - `1` historical failure (unchanged): `backend/tests/test_chunk_id_alignment.py::test_generated_visual_specs_keep_query_text_and_chunk_id_bound`.
  - `2` historical collection errors (unchanged): `backend/tests/test_cache_lookup_refactor.py` (old `backend/functions/cache_utils.py` path) and `backend/tests/test_pipeline_storyboard_integration.py` (removed `split_script_into_smart_chunks`).

---

## 5. Deployment Assessment (`PIPELINE_JOB_MODE=true` Oracle Worker vs Local Mode)

- **Multiprocess cache-publication race does NOT affect Oracle worker (`PIPELINE_JOB_MODE=true`):**
  1. `backend/functions/video/combine_videos_function.py` (`lines 141-144`) returns `local:{os.path.abspath(final_video_path)}` immediately when `PIPELINE_JOB_MODE=true`, bypassing `publish_cached_video()`, `prev_videos`, GridFS `upload_file()`, and `set_cached_video()`.
  2. Completed queued jobs are retrieved by `job_id` via `GET /api/jobs/{job_id}/video` (`backend/jobs_api.py:71-90`) through `ArtifactStorage` (`LocalArtifactStorage` / `OCIArtifactStorage`), and `JobStore` (`backend/job_store.py:3-4, 69-78`) enforces single-worker OS locking and at most one `RUNNING` job (`claim()`).
- **Release blockers:** None.
- **Deferred non-blocking limitations (do not block release):**
  - *Multiprocess local-cache race (`PIPELINE_JOB_MODE=false`):* `_PUBLICATION_LOCK` (`cache_utils.py:10`) serializes threads within one process only; two separate processes on Linux publishing the same un-cached topic for the first time with different casing could race before `os.replace()` cleanly replaces atomically, potentially leaving a casing variant rather than corrupting MP4 bytes.
  - *Non-queued MongoDB/GridFS path (`ENVIRONMENT != local`, `PIPELINE_JOB_MODE=false`):* Legacy GridFS upload/index path lacks a `db.video_cache` read lookup in `find_cached_video()` and `media_store.upload_file()` catches upload exceptions; explicitly out of scope for `PIPELINE_JOB_MODE=true`.
  - *Host scope:* Live Oracle Cloud Linux host, live MongoDB/GridFS, and native Linux container execution were not directly run during this Windows validation pass.
