# Cache Publication Hotfix Report

**Branch:** `wave2lip-integration`\
**Verification:** focused tests and recovery using the already generated Power BI MP4\
**Independent Gemini acceptance:** pending

## Root Cause

`combine_videos()` used the raw topic as both its temporary and final cache filename. The Power BI title contained `:`, which Windows does not allow in a filename. FFmpeg had already produced a valid run-directory MP4, but the cache rename failed. Local cache lookup only searched raw normalized names and had no deterministic key for a sanitized publication name. The cache-check route also accepted only one path segment, so slash-containing topics could not reach lookup.

## Changes

- `backend/functions/pipeline/cache_utils.py`
  - Added `topic_cache_filename()` for a stable, cross-platform cache basename. Existing safe topic names retain their current filenames. Unsafe names replace invalid characters and receive a short SHA-256 suffix to distinguish sanitized-name collisions. Names are Unicode-normalized, whitespace-canonicalized, bounded, path-separator-free, and protected against Windows device names, trailing spaces/dots and traversal.
  - Added `publish_cached_video()` which copies through a unique same-directory temporary file and atomically publishes with `os.replace()`. Failed copies/replacements remove the temporary file and propagate the error.
  - `find_cached_video()` now checks the deterministic published filename first, then retains legacy normalized/fuzzy lookup for existing cache files.
  - Cached-video listings return the readable sanitized title without the internal hash suffix while retaining the actual filename and URL.
- `backend/functions/video/combine_videos_function.py`
  - Uses the shared filename and atomic publisher in local publication and local fallback paths. Object storage uses the same safe filename. Raw topic metadata and DB topic keys remain unchanged.
- `backend/main.py`
  - Cache-check route accepts encoded topic paths containing `/`; lookup still converts topic text to a safe filename and does not join raw topic input to a filesystem path.
- `backend/db.py`
  - Cache-index write failures now propagate instead of being silently reported as successful publication.
- `backend/functions/pipeline/checkpoint_manager.py`
  - Marks the run `COMPLETED`, clears an earlier error and releases the execution lock only when validation completes and all stages are completed. Failed publication remains a failed/resumable run.
- `backend/tools/test_cache_publication_hotfix.py`
  - Focused cross-platform naming, collision, publication/lookup, legacy-cache compatibility, failure cleanup, DB error propagation, HTTP route and checkpoint tests.

No dependencies were added. No tutorial was regenerated and no renderer, LLM or TTS code was invoked for the recovery.

## Verification

The focused suite passed **21 tests** (`backend/.venv/Scripts/python.exe -m pytest backend/tools/test_cache_publication_hotfix.py -q`). Coverage includes ordinary names, colon and other Windows-invalid characters, device names including `COM¹` and `CONIN$`, Unicode, trailing punctuation, very long names, path traversal, collisions, stable naming, legacy cache files, atomic failure cleanup, safe HTTP lookup and checkpoint completion.

The previously completed artifact was published directly:

- Source MP4: `backend/runs/power_bi_data_transformation_using_power_query_20261216_200021/final_video.mp4`
- Published cache MP4: `frontend/topic2explanation/public/prev_videos/Power BI_ Data Transformation using Power Query--4d97a5f205b0.mp4`
- `find_cached_video()` returned this exact filename and its contents matched the source by SHA-256.
- `check_video_cache()` resolved the published filename.
- A cache-hit-only call to `video_main()` returned `local:<published path>` and referenced the same file. It returned before generation; no LLM, TTS or FFmpeg work occurred.
- The recovered run checkpoint now has stitching and validation `COMPLETED`, overall status `COMPLETED`, no error summary and no execution lock.

The live run itself was not rerun. The original 72.19-second timing remains unchanged and is not a matched benchmark.

## Graphify

Graphify was refreshed after the source edits. The final `check-update .` reported no pending extraction. Targeted explanations verified the publication helper, cache filename helper, cache lookup, route and `combine_videos()` call edges.

The refresh reports 68 syntax-warning files in the existing vendored `temp/phase4_6/vendor/lxml` tree; these are unrelated to changed production modules. Graphify also reports the installed package at 0.9.53 while its skill metadata is 0.17.1. Neither Graphify nor dependencies were upgraded.

## Remaining Limitations

- No broad regression suite was run; this was a focused cache hotfix.
- Case-insensitive legacy fuzzy lookup remains for backwards compatibility. Newly sanitized names use a digest to avoid collisions introduced by replacing invalid characters.
- The original live invocation raised after video creation. Its already-created artifact was safely published and its checkpoint recovered; the original call was not replayed.
- Independent Gemini acceptance remains pending.
