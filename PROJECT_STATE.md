# Project State

Branch: `wave2lip-integration`

## Phase Status
- Phase 5.0: Conditional PASS
- Phase 5.1: Complete
- Phase 5.2: Independent PASS
- Phase 5.3A: Adaptive layouts implemented; combined 5.3/5.4 verification completed
- Phase 5.3B/5.4B: Developer verification completed; independently reviewed in Phase 5.34D
- Phase 5.3C/5.4C: Targeted stabilization completed through Phase 5.34C.6
- Phase 5.34D: Independent QA CONDITIONAL PASS
- Phase 5.5: Production integration complete locally (code/timeline fixes, 15/15 focused, 17/17 fixtures, 10 CPU replays)
- Phase 5.6: Independent final acceptance **CONDITIONAL PASS** (see `project_reports/validation/phase5_6_final_acceptance_report.md`)
- Live Power BI video quality acceptance: **PASS** (`8.55 / 10`; see `project_reports/validation/live_video_quality_acceptance_report.md`)
- Cache publication hotfix acceptance (V1): **FAIL** (superseded by V2; see `project_reports/validation/cache_publication_acceptance_report.md`)
- Cache publication hotfix V2 acceptance: **PASS** (`38/38` cache tests, `232 passed` broad baseline with zero new regressions, Power BI SHA-256 & bypass verified, release approved; see `project_reports/validation/cache_publication_v2_acceptance_report.md`)

## Persistent Constraints
Follow `AGENTS.md` for development constraints and Graphify workflow. Keep semantic animation disabled until independent approval. Preserve restricted image retrieval and CPU-only deployment compatibility.

## Phase History

The notes below are chronological. Any earlier “pending” text is superseded by the later Phase 5.34D, Phase 5.6, live-video, and Cache V2 entries below.

Phase 5.3A changed `backend/slide_utils.py`, `backend/functions/image/generate_queries_function.py`, `backend/functions/image/get_image_function.py` and `backend/functions/visual/visual_renderer.py`. See `project_reports/handovers/phase5_3A_implementation_handover.md` for selection rules and commands. Extreme labels may ellipsize and existing diagram connector crossings remain deferred to 5.4.

Phase 5.4A implemented native diagram geometry and mixed-media placement in the same four production files listed above. One eight-stage cycle smoke passed. See `project_reports/handovers/phase5_4A_diagram_implementation_handover.md` for the relationship contract, limits and verification commands.

Phase 5.34C.1 updated `backend/functions/image/get_image_function.py` to measure and group supporting content. The single mixed render preserved all 20 entries. See `project_reports/handovers/phase5_34C1_layout_fix_handover.md`.

Phase 5.34C.2 closed focused regression verification. All 13 focused tests passed, including the four original diagram label assertions. The semantic animation fallback passed separately. The reference geometry assertion was updated in `backend/tools/test_phase5_2_slides.py`. See `project_reports/validation/phase5_34C2_focused_verification_report.md`. Dense media coverage, combined testing and independent acceptance remain pending.

Phase 5.34C.3 verified 12 dense and mixed-media fixtures. The stacked layout executed, both reference slots contained wide and portrait images, and every presenter margin check passed. The report records a missing formula in standalone tables, duplicate bullets, small wide-reference labels and conditional animated overlay collisions. See `project_reports/validation/phase5_34C3_dense_layout_verification_report.md`. Production code was unchanged.

Phase 5.34C.4 preserved formulas beside comparisons, deduplicated bullets, enlarged references where the left zone is available and logged overflow only at draw time. The current production manifest does not activate the legacy FFmpeg overlay. The 13 focused tests and all 17 render fixtures passed, and Graphify was refreshed. See `project_reports/validation/phase5_34C4_visual_improvement_report.md` for evidence and remaining limits.

## Phase 5.34C.5 developer verification (16 Dec 2026)

Verification completed with no production source changes. Graphify was current. The Phase 5.2 matched six-slide mean is 67.05 ms against 44.61 ms baseline and remains below the 85 ms aggregate target. However, the six-bullet long-text case measured 186.40 ms mean versus 52.73 ms baseline, and the dense mixed cases averaged 116.47 ms. This leaves an unexplained performance concern, so C.5 is PARTIAL pending targeted profiling. The 17 visual fixtures, 13 focused tests and broad suite result are recorded in `project_reports/validation/phase5_34C5_performance_regression_report.md`. The broad suite yielded 201 passed, 2 failed, 2 collection errors and 30 subtests, matching the prior baseline categories. Next action: investigate the matched long-text render timing without modifying production behavior, then continue to Phase 5.5 only after the performance issue is addressed or explained.

## Phase 5.34C.6 targeted performance closure (16 Dec 2026)

Completed profiling with no production changes. The long-text cost is attributable to the accepted adaptive card layout: cold `_fit_label()` performed 489 width and 164 ink-bound measurements across 11 labels, while warm renders reused the LRU fit cache (66 hits across six renders). Warm cost is mostly Pillow text rasterization for the more numerous lines. JPEG encoding is about 4 ms warm and `tracemalloc` adds roughly 3%. No duplicated warm measurement was found, so no new cache or typography tradeoff was added.

The repeat six-case mean was 69.70 ms, below 85 ms but 56.24% above the older Phase 5.2 mean due to changed layouts and the long-text case. Both dense slow fixtures repeated close to C.5 values. The 17 visual fixtures and 13 focused tests passed. C.6 report: `project_reports/validation/phase5_34C6_performance_closure_report.md`; raw data is under `temp/phase5_34C6/` and `temp/phase5_2/c6_repeat/`. Graphify remained current and no refresh was required. Recommended next step is independent Gemini review with the measured layout cost disclosed; matched E2E performance remains a Phase 5.5 check.

## Phase 5.34D independent acceptance (16 Dec 2026)

Verdict: **CONDITIONAL PASS** — approved for Phase 5.5 integration with zero production code edits. Independent checks passed **13/13** focused tests, **17/17** existing fixtures, and **7/7** unseen educational slides plus deterministic fallback (`8.56/10` visual score; `67.78 ms` matched six-case aggregate mean; `68.87 ms` unique-text cold / `39.00 ms` warm mean). Non-blocking caveats documented in `project_reports/validation/phase5_34D_independent_acceptance_report.md`: `P1` multi-line `code_snippet` newline flattening/42-char clip (unreached when `code_snippet=None`), `P2` timeline step-number line overlap (`y += 22`), `P2` small `RIGHT_BOT_SAFE` reference text under combined media, and matched E2E tutorial timing deferred to Phase 5.5.

## Phase 5.5 production integration (16 Dec 2026)

Developer verification complete for renderer corrections and local CPU replay. Updated `get_image_function.py` and `visual_renderer.py` for multiline code, visible overflow, manifest/fallback parity and measured timeline badge clearance. Net +21 production LOC, zero dependency or pipeline changes. Graphify refreshed. Tests passed 15/15 focused and 17/17 visual fixtures. The guarded broad run had 203 passes, one historical failure, two historical collection errors, 30 passed subtests and one provider-dependent test deselected. Ten CPU-only tutorial videos completed across Binary Search, Photosynthesis, Cloud Computing and Power BI. The native flowchart, attributed image and scene cache paths passed direct replay checks. See `project_reports/handovers/phase5_5_production_integration_report.md` for commands, outputs and timings.

Phase 5.6 can review correctness and CPU compatibility. End-to-end parity remains open because the verified pre-Gamma source snapshot was unavailable. Live provider timing, the Oracle host and the unavailable Gemini unseen fixtures remain unverified. Semantic animation stays opt-in.

## Phase 5.6 final acceptance (16 Dec 2026)

Verdict: **CONDITIONAL PASS** — Renderer (`PASS`), Production pipeline integration (`PASS`), Educational video quality (`CONDITIONAL PASS`, `8.6/10`), Restricted image retrieval (`PASS`), Local CPU-only compatibility (`PASS`: `6.87–56.43 s` replays, `561.6 MiB` peak WS), Historical E2E parity (`UNVERIFIED`: no pre-Gamma baseline snapshot in Git), Full live generation & Oracle host (`CONDITIONAL PASS`: live APIs/TTS & Oracle host unverified). Independent reruns: **15/15** focused tests, **17/17** deterministic fixtures, and **7/7** unseen + fallback fixtures (`0` external sockets). Broad transcript verified at **203 passed, 1 historical failure, 2 historical collection errors, 30 subtests, 1 deselected**. Full report: `project_reports/validation/phase5_6_final_acceptance_report.md`.

## Post-acceptance live production smoke (16 Dec 2026)

One live Power BI / Power Query generation used the normal `video_main()` pipeline, Cerebras, six Edge TTS calls, CPU-only static presenter settings and animation disabled. A valid 78.72-second 1280x720 H.264/AAC MP4 and six live-planned Pillow slides were generated in 72.19 seconds. Cerebras made five inference HTTP requests (3.894 seconds aggregate measured network time); slide planning selected four concept-card scenes, one relationship diagram and one six-step process diagram. All scenes routed to Pillow, so image search was enabled but had zero retrieval attempts; reference-image relevance was not exercised. The final Windows cache publication failed because the topic colon was used in a filename (`WinError 87`), after FFmpeg had successfully produced the run-directory MP4. No retry or production code change was made. See `project_reports/validation/live_production_smoke_report.md`; video, slide contact sheet and captured logs are under the run directory and `temp/` paths listed there. Next action: Gemini independently review the MP4 and decide whether the cache-publication error blocks acceptance; fix filename sanitization in a separate approved change if needed.

## Post-acceptance cache publication hotfix (17 Dec 2026)

Added a shared deterministic safe topic filename, atomic local cache publication, exact safe-name lookup before legacy fuzzy matching, safe object-store filenames, path-capable cache-check route, propagation of cache-index write errors, and completed checkpoint status after all stages succeed. The existing completed Power BI MP4 was atomically published without tutorial regeneration; cache lookup, API cache check and a `video_main()` cache-hit call all resolved the same file. The run checkpoint now reports COMPLETED with no lock or error summary. Focused tests: 21 passed. Graphify refreshed and reports no pending extraction; unrelated 68 vendored lxml extraction warnings and the package/skill version warning remain. See `project_reports/handovers/cache_publication_hotfix_report.md`. Next action: Gemini independently validate; no broad regression suite or live generation was run.

## Live Power BI video quality acceptance (17 Dec 2026)

Verdict: **PASS** (`8.55 / 10` weighted visual/instructional score). Independent full playback of `backend/runs/power_bi_data_transformation_using_power_query_20261216_200021/final_video.mp4` (`78.720 s`), storyboard, specs, manifest, and slide contact sheet confirms accurate intermediate Power Query instruction, clean native `architecture_diagram` and `process_steps` scenes, natural `en-IN-NeerjaNeural` (Sophia) voice (`1` minor `"Power BI's"` -> *"by's"* TTS pronunciation note), clean presenter framing `(968, 438)`, zero audio truncation, and zero empty content card rectangles (`[965, 435, 1220, 660]` is Sophia's reserved slot; only `seg_4` leaves bottom-left background open due to `3` planner bullets placed in `TOP_HERO`). Evaluated separately from the cache-publication `WinError 87` bug. Full report: `project_reports/validation/live_video_quality_acceptance_report.md`.

## Cache publication hotfix acceptance (21 Dec 2026)

Verdict: **FAIL** — **HOLD RELEASE** pending targeted fixes (`project_reports/validation/cache_publication_acceptance_report.md`).
- **Verified passing:** `21/21` focused hotfix tests (`backend/tools/test_cache_publication_hotfix.py`), byte-for-byte SHA-256 parity (`75ADE06D48A0411B2C3546EAC69B7F072D53BE85066F369611464F155A96E611`) between `final_video.mp4` and `Power BI_ Data Transformation using Power Query--4d97a5f205b0.mp4`, atomic publish temp cleanup, DB `set_cached_video` error propagation, checkpoint `COMPLETED` + `execution_lock: false`, zero-call LLM/TTS/FFmpeg cache-hit bypass (`1,317,289` bytes via `/videoCreate`), and zero new dependencies.
- **Blocking / confirmed defects:** Broad offline regression run (`222 passed, 3 failed, 2 errors, 30 subtests, 1 deselected`) revealed **2 new regression failures** in `backend/tests/test_prev_videos_cache.py` (`test_find_cached_video_exact_and_case_insensitive`, `test_find_cached_video_fuzzy_punctuation`) caused by `find_cached_video()` returning unverified caller casing on `os.path.isfile(safe_path)` instead of disk casing (also causing case-varied hashed-topic misses on Linux); `alphanumeric_key` fuzzy lookup collides on unrelated symbol-differentiated topics (`"C++"` vs `"C#"`); and `POST /videoCreate` `Content-Disposition` uses unsanitized `message`.

## Cache publication hotfix V2 acceptance (21 Dec 2026)

Verdict: **PASS** — **APPROVED FOR RELEASE** (`project_reports/validation/cache_publication_v2_acceptance_report.md`).
- **Closed V1 defects:** Case-insensitive disk-basename lookup & republication (`cache_utils.py`), symbol-preserving `_legacy_punctuation_key` + ambiguity rejection (`C++`/`C#`/`C` isolated), RFC 6266 `Content-Disposition` ASCII/UTF-8 headers (`main.py`), and checkpoint stage/chunk error clearance on `COMPLETED` while preserving `events.jsonl` history (`checkpoint_manager.py`).
- **Independent verification:** `38/38` focused + legacy cache tests (`test_cache_publication_hotfix.py` + `test_prev_videos_cache.py`) and broad offline regression **232 passed, 1 historical failure, 2 historical collection errors, 30 subtests passed, 1 deselected** (`Blocked external socket audit events: []`) — zero new regressions. Lowercase Power BI `video_main()` + `POST /videoCreate` (`1,317,289` bytes) bypassed generation with `SHA-256` `75ade06d48a0411b2c3546eac69b7f072d53be85066f369611464f155a96e611`. Verified `PIPELINE_JOB_MODE=true` Oracle worker path bypasses `prev_videos` publication via `ArtifactStorage`.

## Cache publication hotfix V2 (21 Dec 2026)

Corrected actual filename casing, legacy fuzzy ambiguity, video response filenames and stale checkpoint errors in cache_utils.py, main.py and checkpoint_manager.py. Both original cache regressions now pass. Windows focused and legacy checks passed 38 tests. Ubuntu native filesystem checks confirmed case-insensitive lookup and no duplicates on case-varied republication. The existing Power BI MP4 streamed with matching SHA-256 and zero generation calls. The recovered checkpoint kept its failure event and cleared the active stitching error. Broad offline run recorded 232 passes, the Phase 5.6 historical failure and two historical collection errors, 30 passed subtests and one deselection. No external sockets were attempted. Graphify is current. See cache_publication_hotfix_v2_report.md for evidence and deployment limits. Independent Gemini acceptance remains pending.

## Final release preparation (21 Dec 2026)

Documentation updated in `Readme.md` for the current LangGraph → scene preparation → restricted visual routing/Pillow → Edge TTS → static presenter/optional Wav2Lip → FFmpeg/cache architecture and the release environment values. `.gitignore` now excludes generated verification media while leaving Python tests and JSON fixtures eligible for review. No code, dependencies, API calls, or generated tutorial outputs were changed.

Final release evidence is scoped: Cache Publication V2 is independently **PASS / APPROVED FOR RELEASE** for the configured local CPU-only and `PIPELINE_JOB_MODE=true` worker profiles. The broader Phase 5.6 result remains **CONDITIONAL PASS**: historical matched E2E parity and direct Oracle Linux/ARM64 host validation are unverified. Keep `CPU_ONLY=true`, `AVATAR_MODE=static`, `SEMANTIC_ANIMATION_ENABLED=false`, restricted `IMAGE_SEARCH_ENABLED=true`, and `PIPELINE_JOB_MODE=true` only in the Oracle worker environment.

The broad offline suite still records the same three historical issues: failure `backend/tests/test_chunk_id_alignment.py::test_generated_visual_specs_keep_query_text_and_chunk_id_bound` (stale `generate_image_queries` symbol); collection error `backend/tests/test_cache_lookup_refactor.py` (obsolete `backend/functions/cache_utils.py` import/path); and collection error `backend/tests/test_pipeline_storyboard_integration.py` (removed `split_script_into_smart_chunks` import). They were not changed or hidden. V2 broad evidence is `232 passed, 1 failed, 2 collection errors, 30 subtests passed, 1 deselected`, matching the accepted historical baseline with zero new regressions.

The release inventory and staging exclusions are in `project_reports/release/release_readiness_report.md`. No files have been staged, committed, pushed, or deleted; wait for owner approval before committing.

## Phase 6.2 conservative cleanup verification (21 Dec 2026)

Removed only the rejected `temp/phase4_6/vendor/` experiment (328 files, 26,256,600 bytes) and `temp/result_18468_7701.avi` (1,093,734 bytes), recovering 27,350,334 bytes (~26.1 MiB). Generated media, final videos, checkpoints, model weights, benchmarks, fixtures, reports, `backend/tools/semantic_animation_poc.py`, accepted Manim deletions, and active requirements were preserved. `scrapling>=0.2.0` remains unchanged. The trailing blank-line issue in `backend/functions/video/combine_videos_function.py` was fixed without changing code behavior.

Broad offline suite: **232 passed, 1 historical failure, 2 historical collection errors, 30 subtests passed, 1 deselected**; it matches the accepted baseline with zero new regressions and no external socket events. The historical issues remain the stale `generate_image_queries` test reference and two obsolete imports (`backend/functions/cache_utils.py`, `split_script_into_smart_chunks`). README and architecture documentation links/setup/API inventory were checked; README Mermaid block is structurally fenced. Graphify was refreshed from the installed project executable after cleanup; package `0.9.53` versus skill `0.17.1` warning remains. See `project_reports/release/phase6_2_cleanup_verification_report.md`.

No staging, commit, push, video regeneration, or live service request was performed. Recommended next action: owner review the exact selective staging proposal in the Phase 6.2 report, then approve a release commit separately. Overall deployment limitations from Phase 5.6 remain: target Oracle Linux/ARM64 validation and matched historical end-to-end parity are unverified; semantic animation remains disabled.

## Phase 6.3 stable local release preparation (21 Dec 2026)

All root development reports were organized into `project_reports/handovers`, `project_reports/validation`, and `project_reports/release`; the root README, architecture, project state, and model workflow files remain at root. Local report-asset links and root documentation references were updated. A relative-link check across 40 project Markdown documents passed, README Mermaid fencing was verified, and Graphify `check-update` exited successfully (the installed package/skill version warning remains).

The release changes were staged selectively from the Phase 6.2 approved inventory, adjusted for relocated report paths. The index contained 100 paths: 31 tracked changes/deletions, 3 new production modules, 26 test/fixture files, 3 additional root documents, and 37 reports. Generated media, weights, checkpoints, temporary files, secrets, and local environments were excluded. `git diff --cached --check` passed. Approved release commit `df5417f8a40b983509458ca1362d4f7190ded121` (`feat: finalize AI Tutor visual pipeline and stable local release`) was pushed to `origin/wave2lip-integration`; the remote hash matched immediately after push. The report/state bookkeeping update is a documentation-only follow-up commit. See `project_reports/release/phase6_3_release_report.md`.

## Phase 6.1 repository cleanup and documentation (21 Dec 2026)

Updated the professional project overview in `Readme.md` and added the source-based technical reference `ARCHITECTURE.md`. The README now covers workflow, API routes, local setup, technology, verified results, known limitations, and the requested future backlog. Release environment variables distinguish queued API mode (`JOB_QUEUE_ENABLED=true`) from Oracle worker artifact mode (`PIPELINE_JOB_MODE=true`). Graphify check-update passed with no stale-source output; the indexed graph contains 5,052 nodes, with the package/skill version warning recorded in `project_reports/release/phase6_1_cleanup_documentation_report.md`.

No production code, dependencies, existing evidence, generated videos, Oracle files, or credentials were changed or deleted. The report contains approval-only removal candidates: temporary vendored evaluation source, generated media/logs, and the unused `scrapling` requirement. Preserve tests, JSON fixtures, acceptance reports, benchmark evidence, the `semantic_animation_poc.py` test shim, and ignored local documentation unless the owner explicitly approves a separate cleanup. The current release profile is still CPU-only/static with restricted image retrieval and semantic animation disabled. Approval is pending; no staging or commit was performed.
