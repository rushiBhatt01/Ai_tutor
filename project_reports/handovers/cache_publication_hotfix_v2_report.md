# Cache Publication Hotfix V2

Developer verification completed on `wave2lip-integration` on 21 Dec 2026. The two cache regressions reported by Gemini now pass with their original assertions. Independent acceptance remains pending.

## Changes and evidence

| File | Correction | Evidence |
| --- | --- | --- |
| `backend/functions/pipeline/cache_utils.py` | Resolve directory entries by case-insensitive filename or existing digest and return the actual filename. Republication reuses the existing spelling. Atomic replacement still uses a unique temporary file. Legacy matching retains technical symbols and rejects ambiguous punctuation matches. | Windows tests retained the filename checks for BFS and RAG. Ubuntu tests ran against native `/tmp` and verified lookup and republication of normal, hashed and Unicode names with one file per topic. Tests distinguish C++, C# and C. |
| `backend/main.py` | Use a sanitized quoted ASCII filename and an RFC 6266 UTF-8 `filename*` parameter for the video response. | TestClient verified the streamed MP4 body and headers for ASCII, Unicode and a topic containing controls and quotes. |
| `backend/functions/pipeline/checkpoint_manager.py` | Clear active stage or chunk errors on completion, including a matching run error summary. Retain the original failure event in the existing log. | The recovered checkpoint has no active stitching error. Its original `WinError 87` event remains. |
| `backend/tools/test_cache_publication_hotfix.py` | Added eight focused cases for these regressions. | All 29 cache hotfix cases and all nine legacy cache cases passed. |

Production LOC versus Hotfix V1 is net +23 across the three production files. Dependencies added: zero.

## Power BI recovery

The lowercase topic request resolved the original mixed-case file `Power BI_ Data Transformation using Power Query--4d97a5f205b0.mp4`. The original run MP4, cached MP4 and 1,317,289 streamed bytes all matched SHA-256 `75ade06d48a0411b2c3546eac69b7f072d53be85066f369611464f155a96e611`.

The real `POST /videoCreate` cache hit completed with zero calls to the guarded script, audio, visual or assembly functions. The artifact stayed in its existing cache location.

## Regression results

| Check | Result |
| --- | --- |
| Focused and legacy cache suites | 38 passed in 55.03 s |
| Broad offline suite | 232 passed, 1 failed, 2 collection errors, 30 subtests passed, 1 deselected in 26.80 s |
| External socket audit | Empty in both runs |

The broad run matches Phase 5.6's failure and error set. The failure is the historical `test_chunk_id_alignment.py::test_generated_visual_specs_keep_query_text_and_chunk_id_bound` call to removed `generate_image_queries`. The historical collection errors are the old cache-utils path in `test_cache_lookup_refactor.py` and the removed `split_script_into_smart_chunks` import in `test_pipeline_storyboard_integration.py`. The live provider case was deselected as in independent acceptance. The broad transcript is in `temp/cache_publication_hotfix_v2_offline.txt`.

```powershell
$env:PYTHONPATH="backend"
$env:CUDA_VISIBLE_DEVICES="-1"
$env:CPU_ONLY="true"
$env:AVATAR_MODE="static"
$env:SEMANTIC_ANIMATION_ENABLED="false"
$env:IMAGE_SEARCH_ENABLED="false"
backend/.venv/Scripts/python.exe temp/phase5_5/offline_pytest.py backend/tools/test_cache_publication_hotfix.py backend/tests/test_prev_videos_cache.py -q
backend/.venv/Scripts/python.exe temp/phase5_5/offline_pytest.py backend/tests backend/tools --continue-on-collection-errors -q -k "not test_successful_llm_generation"
```

## Deployment scope and remaining limits

The intended Oracle worker path sets `PIPELINE_JOB_MODE=true` for rendering. In that mode `combine_videos()` returns the completed run artifact before its GridFS upload and topic-index branch. The queued video endpoint reads a completed job by ID and serves its `ArtifactStorage` object. The legacy topic-index read/write asymmetry therefore does not gate delivery on that configured worker path. This was checked against repository source. The actual Oracle deployment and live MongoDB/GridFS were outside this run.

Local publication serializes filename selection and atomic replacement within one process. Independently launched publishers sharing a Linux cache directory can still race when creating the first file for a topic with different casing. The current implementation preserves existing filenames and artifacts.

Graphify was refreshed with the installed AST workflow and reports no pending extraction. Targeted explanations confirmed lookup, publication and serving edges. Existing package/skill version and vendored extraction warnings persist.
