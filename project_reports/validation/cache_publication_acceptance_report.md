# Final Cache Publication Hotfix — Independent Acceptance Report

**Date:** 21 Dec 2026\
**Repository:** `rushiBhatt01/Ai_tutor`\
**Branch:** `wave2lip-integration`\
**Role:** Independent QA Reviewer (no production code modified, no dependencies added, no live API requests)

---

## 1. Executive Verdict

**Verdict:** **FAIL** — *Targeted hotfix corrections required before release.*

**Release Readiness Decision:** **HOLD RELEASE.** Although the hotfix successfully resolves the Power BI `[WinError 87]` colon-filename failure (`SHA-256` verified byte-for-byte identical, cache-hit bypass verified, `21/21` focused tests passing, atomic temp-file replacement verified, and `execution_lock` cleanly released), independent broad regression testing and edge-case probing uncovered **two new regression failures** in `backend/tests/test_prev_videos_cache.py` relative to the Phase 5.6 baseline (`203 passed, 1 historical failure, 2 historical collection errors`), along with a case-insensitive hash lookup defect that causes cache misses on Linux for hashed topics, an unrelated-topic fuzzy collision (`"C++"` matching `"C#"`), and an unsanitized `Content-Disposition` filename header in `backend/main.py`.

---

## 2. Verification Matrix

| # | Verification Requirement | Result | Key Evidence |
|---|---|---|---|
| 1 | Independent source & Graphify audit | **VERIFIED** | Audited `cache_utils.py`, `combine_videos_function.py`, `main.py`, `db.py`, `checkpoint_manager.py`, `video_main_function.py`, `media_store.py`, `test_cache_publication_hotfix.py`; `graphify-out/graph.json` (`5015` nodes) current vs all hotfix timestamps (`check-update` exit `0`); `0` new deps in `backend/requirements.txt`. |
| 2 | 21 focused cache tests rerun | **PASS** | `21 passed in 48.93s` (`backend/tools/test_cache_publication_hotfix.py`). |
| 3 | Filename safety, Unicode, Windows reserved, case collisions, traversal, length limits | **PARTIAL** | Safe sanitization, NFC, reserved names (`CON`..`LPT⁹`, `CONIN$`/`CONOUT$`, `PRN.txt`), traversal blocking, UTF-16 length cap (`98` units for 55 astral chars), and collision hashing verified; **however**, fast-path `os.path.isfile(safe_path)` returns caller casing rather than actual on-disk casing on Windows, and hashed slugs preserve uppercase/lowercase causing case-sensitive misses on Linux. |
| 4 | Consistency across publication, lookup, listing, serving & object storage | **PARTIAL** | Local Power BI publish, `/checkVideoCache/{topic_name:path}`, `/prevVideos`, and `/videoCreate` (`1,317,289` bytes) align for exact casing; **gaps**: `POST /videoCreate` `Content-Disposition` uses raw unsanitized `message`, and GridFS/Mongo (`db.video_cache`) write path has no corresponding DB lookup in `find_cached_video()` while `media_store.upload_file()` still catches exceptions silently. |
| 5 | Legacy fuzzy lookup rejects unrelated tutorials | **FAIL** | `alphanumeric_key()` strips `+`/`#` so caching `"C++"` causes `find_cached_video("C#")` to return `"C++.mp4"` (`exists: True`). Non-ASCII topics (`"数据"` vs `"形状"`) did not collide because empty `alphanumeric_key` is skipped and `normalize_topic_name` preserves characters. |
| 6 | Atomic publish, DB failure propagation, checkpoint recovery & lock release | **PASS** | `publish_cached_video()` uses `mkstemp` + `shutil.copyfile` + `os.replace` with `.tmp` cleanup; `db.set_cached_video()` raises DB errors; `checkpoint_manager.update_stage_status()` sets `overall_status="COMPLETED"`, `resumability_status="COMPLETED"`, `execution_lock=False`, `error_summary=None`. |
| 7 | Recovered Power BI MP4 SHA-256 parity | **PASS** | Source `backend/runs/power_bi_data_transformation_using_power_query_20261216_200021/final_video.mp4` and published `frontend/topic2explanation/public/prev_videos/Power BI_ Data Transformation using Power Query--4d97a5f205b0.mp4` both hash to `75ADE06D48A0411B2C3546EAC69B7F072D53BE85066F369611464F155A96E611`. |
| 8 | Cache-hit bypasses LLM, TTS & FFmpeg | **PASS** | `video_main("Power BI: Data Transformation using Power Query", ...)` returned `local:...\Power BI_ Data Transformation using Power Query--4d97a5f205b0.mp4` with `0` calls to `run_script_pipeline`, `create_audio_image`, `create_video_from_audio`, `run_visual_pipeline`, and `combine_videos`. |
| 9 | Broad offline regression vs Phase 5.6 baseline | **FAIL (2 new regressions)** | `222 passed, 3 failed, 2 errors, 30 subtests passed, 1 deselected` (`Blocked external socket audit events: []`). Baseline was `203 passed, 1 failed, 2 errors, 30 subtests, 1 deselected`. Delta: `+21` new tests, `-2` newly broken tests in `test_prev_videos_cache.py`. |

---

## 3. Detailed Test & Regression Comparison

### 3.1 Focused Cache Hotfix Suite
Command:
```powershell
$env:PYTHONPATH = "backend"
backend\.venv\Scripts\python.exe -m pytest backend/tools/test_cache_publication_hotfix.py -v
```
Result: **`21 passed in 48.93s`**.

### 3.2 Broad Offline Regression Suite Comparison
Command:
```powershell
$env:PYTHONPATH = "backend"
$env:CUDA_VISIBLE_DEVICES = "-1"
$env:CPU_ONLY = "true"
$env:AVATAR_MODE = "static"
$env:SEMANTIC_ANIMATION_ENABLED = "false"
$env:IMAGE_SEARCH_ENABLED = "false"
backend\.venv\Scripts\python.exe temp/phase5_5/offline_pytest.py backend/tests backend/tools --continue-on-collection-errors -q -k "not test_successful_llm_generation"
```

| Metric | Phase 5.6 Baseline | Current Hotfix Run | Delta / Attribution |
|---|---:|---:|---|
| Passed | 203 | **222** | `+19` (`+21` new `test_cache_publication_hotfix.py`, `-2` new `test_prev_videos_cache.py` regressions) |
| Failed | 1 | **3** | `+2` new failures (`test_find_cached_video_exact_and_case_insensitive`, `test_find_cached_video_fuzzy_punctuation`); `1` historical (`test_chunk_id_alignment.py`) unchanged |
| Collection Errors | 2 | **2** | Unchanged (`test_cache_lookup_refactor.py` looking for `backend/functions/cache_utils.py`; `test_pipeline_storyboard_integration.py` importing removed `split_script_into_smart_chunks`) |
| Subtests Passed | 30 | **30** | Unchanged |
| Deselected | 1 | **1** | `test_successful_llm_generation` |
| Blocked External Sockets | `[]` | **`[]`** | Zero live network attempts |

---

## 4. Confirmed Defects

### P1 — `find_cached_video()` fast-path breaks on-disk filename casing (causes 2 regression failures and Linux hashed-topic misses)
- **Location:** `backend/functions/pipeline/cache_utils.py` (`find_cached_video`, lines `81-88`, and `topic_cache_filename`, lines `45-49`)
- **Observed Behaviour:**
  1. `find_cached_video()` checks `os.path.isfile(os.path.join(cdir, safe_name))` and immediately returns `filename: safe_name` and `url: f"/prev_videos/{safe_name}"`. On case-insensitive Windows NTFS, querying `"bfs"` returns `"bfs.mp4"` instead of the actual file `"BFS.mp4"` on disk, and querying `"retrieval augmented generation (rag)"` returns lowercase instead of `"Retrieval Augmented Generation (RAG).mp4"`. This broke `backend/tests/test_prev_videos_cache.py::test_find_cached_video_exact_and_case_insensitive` and `test_find_cached_video_fuzzy_punctuation`.
  2. Querying `"power bi: data transformation using power query"` (lowercase) returned `filename: "power bi_ data transformation using power query--4d97a5f205b0.mp4"` instead of the actual file `"Power BI_ Data Transformation using Power Query--4d97a5f205b0.mp4"`.
  3. On case-sensitive Linux (Oracle target), `topic_cache_filename()` computes the digest on `value.casefold()` while keeping mixed case in `slug`, so `topic_cache_filename("Power BI: Query") != topic_cache_filename("power bi: query")`. A case-varied request misses `os.path.isfile`, and then also misses the fallback loop (`lines 91-109`) because `normalize_topic_name(stem)` and `alphanumeric_key(stem)` do not strip the `--[0-9a-f]{12}$` suffix.

### P2 — Legacy fuzzy `alphanumeric_key()` lookup returns unrelated tutorials on symbol-differentiated topics
- **Location:** `backend/functions/pipeline/cache_utils.py` (`alphanumeric_key` line `28-32` & `find_cached_video` lines `91-109`)
- **Observed Behaviour:** Stripping all non-alphanumeric ASCII characters maps `"C++"` and `"C#"` to the identical key `"c"`. In an isolated temp-directory probe, publishing `"C++"` caused `find_cached_video("C#")` to return `{"exists": True, "topic": "C++", "filename": "C++.mp4", ...}`. Note: non-ASCII CJK topics (`"数据"` vs `"形状"`) did not collide because empty `alphanumeric_key` is skipped at line `92` and `normalize_topic_name` retains characters.

### P2 — `POST /videoCreate` emits unsanitized raw `message` in `Content-Disposition`
- **Location:** `backend/main.py` (`create_insights`, line `110`: `headers = {"Content-Disposition": f"inline; filename={message}.mp4"}`)
- **Observed Behaviour:** Calling `POST /videoCreate` with `"Power BI: Data Transformation using Power Query"` returned header `Content-Disposition: inline; filename=Power BI: Data Transformation using Power Query.mp4` (unsanitized `:`, spaces, and vulnerable to non-ASCII encoding errors or header quoting issues on topics like `"Café — 数据转换"` or `"a/b\"c"`). Should use `topic_cache_filename(message)` (or safe ASCII fallback).

### P3 — Non-blocking observations
- **Historical stage error string retained on recovered checkpoint:** `backend/runs/power_bi_data_transformation_using_power_query_20261216_200021/checkpoint.json` correctly reports `overall_status: "COMPLETED"`, `resumability_status: "COMPLETED"`, `execution_lock: false`, and `error_summary: null`, but `stages.stitching.error` still retains the prior `[WinError 87]` message from before recovery because `checkpoint_manager.update_stage_status()` does not clear `stage_info["error"]` on subsequent `COMPLETED`.
- **Non-local MongoDB/GridFS path asymmetry:** `combine_videos()` (`ENVIRONMENT != "local"`) calls `upload_file(..., filename=topic_cache_filename(topic_name))` and `set_cached_video(topic_name, file_id)` (which now propagates DB errors), whereas `media_store.upload_file()` still swallows exceptions returning `None` and `find_cached_video()` checks local `prev_videos` directories only (`ENVIRONMENT=local` path). `PIPELINE_JOB_MODE=true` returns `local:<run_dir>/final_video.mp4` cleanly for the worker `ArtifactStorage` flow.

---

## 5. Independent Verification Evidence (Power BI Recovery & Endpoints)

- **SHA-256 Parity:** Both files match identically:
  - `backend/runs/power_bi_data_transformation_using_power_query_20261216_200021/final_video.mp4`: `75ADE06D48A0411B2C3546EAC69B7F072D53BE85066F369611464F155A96E611`
  - `frontend/topic2explanation/public/prev_videos/Power BI_ Data Transformation using Power Query--4d97a5f205b0.mp4`: `75ADE06D48A0411B2C3546EAC69B7F072D53BE85066F369611464F155A96E611`
- **API Consistency (`FastAPI TestClient`):**
  - `GET /checkVideoCache/Power%20BI%3A%20Data%20Transformation%20using%20Power%20Query` -> `200`, `exists: True`, `filename: "Power BI_ Data Transformation using Power Query--4d97a5f205b0.mp4"`, `url: "/prev_videos/Power BI_ Data Transformation using Power Query--4d97a5f205b0.mp4"`.
  - `GET /prevVideos` -> includes `topic: "Power BI_ Data Transformation using Power Query"`, `size_bytes: 1317289`.
  - `POST /videoCreate` (Power BI payload) -> `200`, `video/mp4`, `1,317,289` bytes streamed directly.
- **Cache-Hit Bypass:** Verified `video_main()` returns `local:...` with `0` invocations of `run_script_pipeline`, `create_audio_image`, `create_video_from_audio`, `run_visual_pipeline`, and `combine_videos`.

---

## 6. Recommended Fixes Before Release Approval

1. **Resolve actual on-disk filename & hashed lookup matching in `find_cached_video()` (`cache_utils.py`):**
   - Scan `os.listdir(cdir)` (or resolve exact casing) instead of returning unverified `safe_name` from `os.path.isfile(safe_path)`, so `BFS.mp4` and `Power BI_ ...--4d97a5f205b0.mp4` always preserve disk casing on Windows AND match hashed `--<12-hex>` files case-insensitively on Linux (e.g., matching by extracted `--<digest>` against `topic_cache_filename(topic_name)`'s digest, or case-insensitive exact stem match before falling back).
2. **Tighten legacy fuzzy matching (`cache_utils.py`):**
   - Avoid matching distinct technical symbols like `C++` vs `C#` via bare `alphanumeric_key` (e.g., restrict fuzzy matching to whitespace/trivial punctuation normalization that preserves semantic operators `+`/`#`, or require exact hash/normalized match for topics containing such characters).
3. **Sanitize `Content-Disposition` filename (`backend/main.py:110`):**
   - Replace `f"inline; filename={message}.mp4"` with `topic_cache_filename(message)` (or RFC 6266 safe ASCII quoting).
