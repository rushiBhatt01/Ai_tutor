# Phase 9.1 repository consolidation audit

The accepted local baseline and Groq opt-in can be prepared for a consolidated release after the existing uncommitted files and evidence are reviewed. Semantic slides and animation remain experimental and default-off. No files were deleted or staged in this audit.

## Evidence and scope

Branch wave2lip-integration is at ec9d448 with pre-existing modified and untracked work. [Phase 6.3](../release/phase6_3_release_report.md) records the earlier stable release. [Phase 7.6C](phase7_6c_experimental_feature_closure.md) defers semantic slide acceptance. [Phase 8.4](../validation/phase8_4_groq_independent_acceptance.md) conditionally approves Groq for local opt-in use in the synchronous plain-text helper. The tested flags remain false. It does not approve default-on use or establish end-to-end timing parity.

Graphify check-update and a targeted query located the video entry, slide planner, visual renderer and provider helper. The manifest timestamps exactly matched five relevant production files. No refresh was necessary. The installed CLI continues to warn about its skill version mismatch. Graph results were cross-checked against source.

## Inventory and proposed actions

The [path-level inventory](phase9_1_path_inventory.md) lists all 204 tracked paths, 575 untracked paths and 1,396 ignored path entries observed by Git. Ignored entries include directories as well as files, so the count is not a file count. The list is a review aid, not an approved staging list. The inventory script itself is local temporary audit evidence.

| Category | Disposition and reason |
|---|---|
| Existing tracked application, configuration and release documents | Retain. Review the current ten tracked modifications against accepted scope before an eventual selective stage. |
| Modified provider helper | Include after review. Groq is default-off and Phase 8.4 accepted the tested synchronous opt-in path. |
| Semantic planner, routing, cache and renderer changes | Retain as experimental, include together only with the matching tests, icon assets and licenses. Acceptance is deferred. |
| backend/functions/image/semantic_visual.py and advanced_semantic_visual.py | Retain and include with their callers. Source imports them when semantic slides are enabled. |
| backend/assets/semantic_icons/ and semantic_icons_large/ | Retain icons, sources.json and LICENSE files. These are required for the experimental visual mode and its provenance. |
| backend/tools/test_phase7_5_semantic_slides.py, test_phase7_6a_1_planner.py, test_phase7_6a_2_planner.py and test_phase8_3a_groq_fallback.py | Retain and include as maintained offline regressions. Existing tracked test tools and fixtures remain included. |
| backend/tests/ | Preserve locally and review for explicit inclusion. The entire directory is ignored and has zero tracked paths, so a clean checkout does not currently receive these historical or regression tests. Do not force-add without an approved selection. |
| Phase 7 and 8 handovers and acceptance reports | Retain and include after reviewing contents and local-path references. The inventory lists every untracked report. |
| backend/tools/phase7_2_semantic_visual_prototype.py, phase7_3_advanced_visual_prototype.py and prepare_semantic_icon_masks.py | Retain as reproducible prototype/asset preparation evidence. Archive or include deliberately after review rather than treating them as active runtime entry points. |
| backend/tools/phase3_7_samples/ and semantic_animation_samples/ | Preserve local fixtures and generated evidence. Review individual JSON fixtures before release; generated media is ignored. |
| temp/ | Preserve local benchmark scripts, replay fixtures, raw responses, logs and acceptance media. Many non-media files are **not ignored** and appear in Git's untracked list. Exclude from staging and inspect for sensitive material before sharing or archiving. |
| img.py and slide.jpg | Local scratch candidates for removal only after explicit approval. img.py is a standalone live Groq experiment; slide.jpg is generated media. Measured sizes are 563 and 66,032 bytes, respectively, for a total of 66,595 bytes. No deletion performed. |
| Models, environments, caches, checkpoints, runs and generated media | Preserve locally and exclude from any new staging selection. Validate ignore rules and tracked status separately. |

There are **26 MP4 files already tracked** under frontend/topic2explanation/public/prev_videos/. Ignore rules do not untrack existing files. Their exact names are in the inventory under tracked generated media. Preserve them for now; any removal from Git history or the index requires an explicit decision. Their presence means the existing repository is not a media-free release. No storage savings are claimed for them.

## Security and ignore findings

The audit checked tracked and untracked candidate text files below 2 MB using bounded credential-shaped patterns, without printing matches or secrets. No matches were found in the scanned subset. This is not a complete secret audit. Binary files, larger files, ignored files and temp evidence were not content-scanned. Untracked generated outputs and historical reports can contain prompts, provider responses or absolute local paths. Inspect each proposed artifact before publication.

git check-ignore confirms backend/.env and backend/apikeys.json are ignored. The same check shows backend/tests/ is ignored. It did not match temp/phase8_3b/control.txt or slide.jpg. The tracked MP4 files remain tracked despite media ignore patterns. No credential or local environment file was modified. The local default for GROQ_FALLBACK_ENABLED, SEMANTIC_SLIDES_ENABLED and SEMANTIC_ANIMATION_ENABLED remains false.

## Documentation updates

README now describes the Neerja voice mapping, default-off semantic experiments, accepted Groq scope, placeholders for API configuration, Graphify commands and the local provider-test guard. ARCHITECTURE now describes actual shared-helper routing and its boundary against direct and structured paths. The guard script is under temp and is not guaranteed in a clean checkout. Existing setup, API, caching and checkpoint details remain in those documents.

## Historical tests and Phase 9.2

These are stale tests, but their underlying guarantees still matter. Preserve their assertions and migrate them in a separately approved test-only change.

1. backend/tests/test_chunk_id_alignment.py calls removed generate_image_queries. Replace only that setup with current storyboard scene and generate_storyboard_slide_specs or visual-spec pipeline fixtures, then retain scene identity and query binding checks and existing video-pairing tests.
2. backend/tests/test_cache_lookup_refactor.py dynamically loads the old functions/cache_utils.py path. Import functions.pipeline.cache_utils through the backend package and review expected results against current filename and ambiguity behavior. Preserve coverage for legacy and new names.
3. backend/tests/test_pipeline_storyboard_integration.py imports removed split_script_into_smart_chunks. Trace the actual create_audio_image storyboard and legacy fallback contract, replace obsolete helper-specific checks with current public behavior, and retain scene alignment and resume coverage. Determine whether old chunking behavior was intentionally removed before changing its expectations.

Phase 9.2 should implement these small test migrations, decide how maintained backend/tests are versioned, and run the guarded focused and broad suites. Do not add compatibility shims to production solely to make obsolete tests green. Review the Git staging proposal, test evidence and secret scan separately before any deletion or release action.

## Remaining limitations

- The latest independent guarded broad run recorded 345 passed, one failure, two collection errors, 30 subtests and one deselected. These are not green results.
- Phase 8.3B used one matched short prompt. Live Gemini recovery, multiple-topic quality, clean-environment dependency resolution and matched tutorial time remain unverified.
- The accepted video run did not exercise live external image retrieval. Target Oracle Linux/ARM64 and shared-cache publication races remain limitations.
- Raw evidence is local and may not be available in a fresh clone. Preserve acceptance and reproducibility artifacts before any cleanup.
- The inventory is an observed snapshot and does not confer approval to delete, stage, commit or push.
