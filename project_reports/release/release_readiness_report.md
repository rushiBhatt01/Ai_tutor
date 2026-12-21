# Release Readiness — AI Tutor

**Repository:** `rushiBhatt01/Ai_tutor`\
**Branch:** `wave2lip-integration`\
**Review date:** 21 Dec 2026\
**Disposition:** Prepare a selective release commit after owner approval. Nothing is staged, committed, pushed, or deleted.

**Phase 6.2 cleanup update:** `temp/phase4_6/vendor/` and the named intermediate `temp/result_18468_7701.avi` were removed after source/test dependency checks. Together they recovered 27,350,334 bytes. Other local media remains. See `project_reports/release/phase6_2_cleanup_verification_report.md` for the refreshed Graphify and regression results; ignore the earlier removal-candidate status for those two paths below.

## Acceptance status and deployment scope

- `project_reports/validation/cache_publication_v2_acceptance_report.md`: **PASS — APPROVED FOR RELEASE** for the tested local CPU-only profile and Oracle worker path configured with `PIPELINE_JOB_MODE=true`.
- `project_reports/validation/phase5_6_final_acceptance_report.md`: **CONDITIONAL PASS**. Renderer, restricted routing and local CPU-only replay passed. Historical matched end-to-end performance parity and direct Oracle Linux/ARM64 host validation remain unverified. The live video quality report is a separate **PASS**.
- Keep production settings at `CPU_ONLY=true`, `AVATAR_MODE=static`, `SEMANTIC_ANIMATION_ENABLED=false`, `IMAGE_SEARCH_ENABLED=true` with restricted visual routing, and `PIPELINE_JOB_MODE=true` only in the Oracle worker environment.

This is release preparation, not a new test run. The latest accepted offline suite evidence remains `232 passed, 1 historical failure, 2 historical collection errors, 30 subtests passed, 1 deselected`; no tests were run for this documentation/inventory pass.

## Graphify

The installed Graphify CLI checked the current workspace successfully (`graphify check-update .`, exit 0, no stale-source output). The indexed graph reports 5,052 nodes. Targeted Graphify traversal was used for the production pipeline/cache path. The prior V2 acceptance report records that the graph was refreshed after the cache changes and had no pending extraction.

Tooling warning: installed package `0.9.53` and skill metadata `0.17.1` differ. The graph also contains unrelated vendored `temp/` and lxml nodes. No Graphify installation or upgrade was attempted.

## Files proposed for the release commit

Stage only after approval; do not use `git add .`.

### Production and dependency changes already present

- `backend/db.py`
- `backend/functions/__init__.py`
- `backend/functions/audio/create_speech_function.py`
- `backend/functions/image/generate_queries_function.py`
- `backend/functions/image/get_image_function.py`
- `backend/functions/image/image_providers.py`
- `backend/functions/image/semantic_visual_matcher.py`
- `backend/functions/pipeline/cache_utils.py`
- `backend/functions/pipeline/checkpoint_manager.py`
- `backend/functions/pipeline/create_audio_image_function.py`
- `backend/functions/pipeline/video_main_function.py`
- `backend/functions/script/cerebras_client.py`
- `backend/functions/script/create_script_function.py`
- `backend/functions/script/create_storyboard_function.py`
- `backend/functions/script/langgraph_pipeline.py`
- `backend/functions/script/llm_providers.py`
- `backend/functions/script/storyboard_schema.py`
- `backend/functions/video/__init__.py`
- `backend/functions/video/combine_videos_function.py`
- `backend/functions/video/create_image_videos_function.py`
- `backend/functions/visual/__init__.py`
- `backend/functions/visual/semantic_animation.py`
- `backend/functions/visual/visual_artifacts.py`
- `backend/functions/visual/visual_pipeline_graph.py`
- `backend/functions/visual/visual_renderer.py`
- `backend/functions/visual/visual_routing.py`
- `backend/functions/visual/visual_spec.py`
- `backend/main.py`
- `backend/slide_utils.py`
- `backend/requirements.txt`
- Deletions: `backend/functions/video/manim_renderer.py`, `backend/functions/video/manim_worker.py`.

These are the cumulative accepted branch changes, including Phase 1/2, static/adaptive rendering, restricted retrieval and the V2 cache fixes. Review them as a single release diff. The requirements diff removes the legacy Manim dependency and adds no production dependency.

### Tests, fixtures, state and reports to retain

- `backend/tools/test_cache_publication_hotfix.py`
- `backend/tools/test_phase3_7.py`
- `backend/tools/test_phase4_4_retrieval.py`
- `backend/tools/test_phase5_2_slides.py`
- `backend/tools/test_semantic_animation_stabilization.py`
- Small JSON fixtures under `backend/tools/semantic_animation_fixtures/` and `backend/tools/semantic_animation_regressions/`.
- `Readme.md`, `PROJECT_STATE.md`, and `MODEL_WORKFLOW.md`.
- Preserve the root reports and handovers present in this checkout: `project_reports/validation/cache_publication_acceptance_report.md`, `project_reports/handovers/cache_publication_hotfix_report.md`, `project_reports/handovers/cache_publication_hotfix_v2_report.md`, `project_reports/validation/cache_publication_v2_acceptance_report.md`, `project_reports/validation/live_production_smoke_report.md`, `project_reports/validation/live_video_quality_acceptance_report.md`, `project_reports/handovers/phase3_2_implementation_handover.md`, `project_reports/handovers/phase3_2_1_implementation_handover.md`, `project_reports/handovers/phase3_2_2_implementation_handover.md`, `project_reports/handovers/phase3_2_3_implementation_handover.md`, `project_reports/handovers/phase3_3_implementation_handover.md`, `project_reports/handovers/phase3_3_1_implementation_handover.md`, `project_reports/handovers/phase3_4_implementation_handover.md`, `project_reports/handovers/phase3_5_implementation_handover.md`, `project_reports/handovers/phase3_7_implementation_handover.md`, `project_reports/validation/phase4_1_image_retrieval_audit.md`, `project_reports/handovers/phase4_2_implementation_handover.md`, `project_reports/handovers/phase4_4_implementation_handover.md`, `project_reports/validation/phase4_6_provider_evaluation_report.md`, `project_reports/handovers/phase4_7_implementation_handover.md`, `project_reports/handovers/phase5_0_restricted_routing_handover.md`, `project_reports/handovers/phase5_2_renderer_correctness_handover.md`, `project_reports/handovers/phase5_3A_implementation_handover.md`, `project_reports/handovers/phase5_4A_diagram_implementation_handover.md`, `project_reports/handovers/phase5_34C1_layout_fix_handover.md`, `project_reports/validation/phase5_34C2_focused_verification_report.md`, `project_reports/validation/phase5_34C3_dense_layout_verification_report.md`, `project_reports/validation/phase5_34C4_visual_improvement_report.md`, `project_reports/validation/phase5_34C5_performance_regression_report.md`, `project_reports/validation/phase5_34C6_performance_closure_report.md`, `project_reports/validation/phase5_34D_independent_acceptance_report.md`, `project_reports/handovers/phase5_5_production_integration_report.md`, and `project_reports/validation/phase5_6_final_acceptance_report.md`. Keep the V1 failure report labelled superseded; retain its historical finding.
- `project_reports/release/release_readiness_report.md`.

### Files proposed for exclusion from Git (keep local; do not delete)

- Generated MP4/AVI/WAV/JPG/PNG outputs under `backend/tools/` and `temp/`. The updated `.gitignore` excludes these media while keeping scripts and JSON fixtures eligible for review.
- The entire `temp/` tree should not be staged wholesale: inventory found 1,298 files totaling about 143.5 MB, including vendored experiment sources, transient logs, benchmark outputs and generated media. Curate compact benchmark scripts/results individually when they are required for reproduction; preserve them locally.
- One-off live-generation scripts/logs and temporary FFmpeg outputs under `temp/`; they can contain environment-specific paths and are not runtime requirements.
- Local run artifacts, model weights, caches and environment files, already covered by existing ignore rules.
- `AGENTS.md` is intentionally ignored as local agent instructions. Keep it in the workspace, not in this application release diff.

The current working tree has broad historical changes plus about 1,265 untracked paths before ignore rules; the media ignore rules reduce accidental staging but do not replace a selective staging review. No user or evidence files were deleted.

## Documentation updates

- `Readme.md` now describes the current LangGraph storyboard, parallel scene preparation, restricted Pillow/image routing, Edge TTS, static default presenter, optional Wav2Lip, FFmpeg assembly and cache publication. It removes Giphy/Manim-era claims and documents release environment settings.
- `PROJECT_STATE.md` now records V2 acceptance, the broader conditional limitations, the three unchanged historical test issues and the release-prep state.
- `.gitignore` now excludes generated verification media in the tools/temp areas but leaves tests, JSON fixtures and scripts reviewable.

## Security and configuration review

- Root `.env` exists locally and is ignored by `.gitignore`; it was not opened or copied into the report. The repository’s `backend/apikeys.json` path is also ignored. Neither credential path is tracked.
- A pattern scan across tracked and non-ignored untracked text/code files found no likely embedded API-key or credential assignments. This scan is a check for common patterns, not a secret-scanning guarantee.
- Keep provider keys in local ignored environment files or the deployment secret store. Do not paste credentials into README, reports, fixtures, logs, or commit messages.
- The accepted production profile is CPU-only/static presenter. Image search is enabled only behind the existing restricted routing policy. Semantic animation remains off. Oracle worker mode uses job artifact storage.
- No deployment Docker/OCI manifest was found in the reviewed tracked file list. The real Oracle host, ARM64 font/rendering behavior and host storage permissions were not independently exercised.

## Historical test issues (unchanged)

These are recorded in the accepted baseline and were not modified, hidden, or counted as new regressions:

1. Failure: `backend/tests/test_chunk_id_alignment.py::test_generated_visual_specs_keep_query_text_and_chunk_id_bound` still calls the removed `generate_image_queries` symbol.
2. Collection error: `backend/tests/test_cache_lookup_refactor.py` expects the obsolete `backend/functions/cache_utils.py` module path; current implementation is under `backend/functions/pipeline/cache_utils.py`.
3. Collection error: `backend/tests/test_pipeline_storyboard_integration.py` imports removed `split_script_into_smart_chunks`.

V2 independent acceptance observed these same three issues and zero new regressions. They remain deferred maintenance work and must not be silently omitted from future suite reporting.

## Suggested commit and release limitations

Suggested commit message:

```text
release: ship accepted static visual pipeline and cache fixes
```

Before committing, review a path-limited staged diff and confirm generated media, `temp/`, local credentials and ignored model files are absent. No commit or push was made in this task.

`git diff --check` found one whitespace issue in the already-modified `backend/functions/video/combine_videos_function.py:183` (extra blank line at EOF), plus routine LF-to-CRLF warnings for four Python/README files. It was left untouched to avoid an unrelated production-file edit; remove the extra blank during approved cleanup if desired. There are no staged changes.

Remaining limitations: no matched pre-Gamma end-to-end baseline exists; live provider latency and direct Oracle host behavior are not fully verified; semantic animation is intentionally opt-in and off in production; cross-process first-publication races on a shared Linux cache directory remain a documented limitation in the V2 handover.

**Approval gate:** Wait for the repository owner’s approval before staging or committing.
