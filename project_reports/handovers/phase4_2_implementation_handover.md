# Phase 4.2 image retrieval implementation handover

**Branch** `wave2lip-integration` · **Scope** Image retrieval and static routing

Phase 4.2 follows the Phase 4.1 audit and the supplied approval and implementation guardrails. Graphify located the retrieval, scoring and visual routing paths. Source and tests confirmed the active callers. The review guardrails were supplied in the conversation. A standalone copy of the review was unavailable locally.

## Changes and root causes

| File and functions | Before | Phase 4.2 |
| --- | --- | --- |
| `backend/functions/image/semantic_visual_matcher.py` · `_score_prompts`, `score_image_candidates`, `_feature_prompt`, `rank_images`, `score_visual_features` | Each query, topic and required/excluded feature pass decoded and encoded the same images. | One decoded, preprocessed and normalized image batch feeds the existing cosine score calculations for all prompts. Injected evaluators still use the legacy score interfaces. Production CLIP remains on CPU. |
| `backend/functions/image/image_providers.py` · `HttpProvider.get`, `ImageSearchService._download` | The global quota lock covered interval waits and network calls. Streamed responses could remain open after rejection or failure. | A start timestamp is reserved atomically when its bucket becomes eligible. Waiting and HTTP run outside the lock. Cooldown state and Retry-After remain shared per bucket. Every streamed response is closed, including redirects, error status, rejected content, oversized bodies and body failures. |
| `backend/functions/image/image_providers.py` · `build_query`, `refine_query`, `WikimediaCommonsProvider.search`, `PixabayProvider.search` | Topic terms displaced the concrete subject. The generic retry suffix often reinforced photos, and Commons limited diagram discovery to bitmaps. | Scene subject and media form get first use of the five-word budget. A short query can include disambiguating topic terms. Refinement adds missing constraints or topic context and avoids reissuing an identical search. Commons diagram queries include drawing files and use server-provided raster thumbnails. Pixabay can discover illustrations on diagram-form queries. |
| `backend/functions/image/image_providers.py` · `find`, `_score_candidates` | A search downloaded every eligible candidate before evaluating scores, and refinements could fetch repeated URLs. | Existing page, license, host and size checks run before download. Subject and query terms in candidate metadata determine download order. The initial batch scores at most six candidates. A miss expands through the remaining candidates within the existing configured ceiling. Refined searches skip previously completed URL fetches. Acceptance thresholds, prompt forms and in-batch score ordering are preserved. The duplicate retry assignment is gone. |
| `backend/functions/visual/visual_routing.py` · `route_scene` | A broad graph cue could send a loss-function plot to external image search. | Formula/curve/plot intent routes to Pillow. External reference cues retain access to the existing image strategies. The static renderer uses its existing equations, text and diagrams. A faithful coordinate-plot renderer remains Phase 5 work. |

The accepted-cache schema, hash and validation policy still apply. Some new subject-first queries have new keys and will fill new entries. The provider list, current model, Pillow fallback, Indian voice selection, Wav2Lip path and feature defaults remain in the existing pipeline. Phase 4.2 adds zero production dependencies, LLM requests or content generation stages. It keeps `SEMANTIC_ANIMATION_ENABLED=false`.

### Flow

Before, each provider search fetched the full eligible list, then performed query, topic and feature scoring independently. After, each search ranks eligible metadata, fetches a bounded batch, runs one shared scoring pass and advances to the remaining candidates or next provider only if needed. Accepted-cache hits still precede network work. Image preparation and TTS still share the established pipeline timing boundary.

## Regression results

The same command ran before and after with all test modules visible.

```powershell
$env:SEMANTIC_ANIMATION_ENABLED = "false"
$phasePython = "backend/.venv/Scripts/python.exe"
& $phasePython -m pytest backend/tests backend/tools/test_phase3_7.py backend/tools/test_semantic_animation_stabilization.py --continue-on-collection-errors -q
```

| Run | Pass | Fail | Collection errors | Subtests |
| --- | ---: | ---: | ---: | ---: |
| Phase 3.6 independent report | 110 | 2 | 2 | 30 |
| Phase 3.7 broader collectable run | 119 | 1 | 2 reported separately | 30 |
| Phase 4.2 matched before | 123 | 2 | 2 | 30 |
| Phase 4.2 after | 145 | 2 | 2 | 30 |

Phase 3.6 had one deselection and predates the Phase 3.7 regression file. Phase 3.7’s 119 count used the broader collectable command with five deselections and two explicit collection exclusions documented in its handover. Its separate focused run passed 42 tests and 30 subtests. Phase 4.2’s like-for-like baseline restores previously deselected tests and uses collection continuation to surface both legacy collection errors. The 22 added cases exercise response ownership, quota spacing and bucket independence, subject-first queries, Commons thumbnails, candidate expansion and fallback, accepted-cache reads, CPU encoding parity, static plot routing and deterministic Pillow output.

- `backend/tests/test_chunk_id_alignment.py` still references the removed `generate_image_queries`.
- `backend/tests/test_storyboard_planner.py` mocks Gemini while the configured Cerebras path takes precedence. Exact response titles and scene counts fluctuate.
- `backend/tests/test_cache_lookup_refactor.py` still references missing `backend/functions/cache_utils.py`.
- `backend/tests/test_pipeline_storyboard_integration.py` imports the removed `split_script_into_smart_chunks`.

No new backend failures were observed under the same command. The existing repository ignore rule covers `backend/tests/`. The new and updated tests are available in this workspace at `backend/tests/test_image_providers.py` and `backend/tests/test_semantic_visual_matcher.py`.

## Benchmark evidence

### Live retrieval smoke

The Phase 4.1 figures and Phase 4.2 smoke used the same physical scene inputs, provider order, thresholds and cache mode. Live result sets and background load can vary. The Phase 4.2 smoke used the same model weights assembled as a local safetensors snapshot for offline model loading, so startup and peak memory are descriptive rather than matched model-load improvements. The initial same-day baseline repeat hit the existing offline model resolution failure. It was excluded from the matched comparison. The matched offline experiment below uses the same cached candidate files for both implementations.

| Scene | Cold s, 4.1 → 4.2 | Warm ms, 4.1 → 4.2 | Download calls / cold HTTP sends, 4.1 → 4.2 | Phase 4.2 CLIP image passes / images | Phase 4.2 quota wait |
| --- | ---: | ---: | --- | ---: | ---: |
| Cloud Computing | 21.283 → 8.988 | 20 → 60 | 12 / 13 → 6 / 7 | 1 / 6 | 4.413 s |
| Photosynthesis | 14.160 → 12.948 | 30 → 16 | 12 / 13 → 12 / 13 | 2 / 12 | 8.729 s |
| Four-Stroke Engine | 15.137 → 6.417 | 29 → 16 | 12 / 13 → 6 / 7 | 1 / 6 | 4.395 s |
| Unseen oscilloscope | — → 21.800 | — → 23 | — → 18 / 24 | 3 / 18 | 13.151 s |
| Unseen ammonite fossil | — → 12.144 | — → 40 | — → 6 / 7 | 1 / 6 | 1.864 s |

On the three shared cases, the median cold lookup was **15.137 → 8.988 s**, 36 → 24 candidate calls and 39 → 27 HTTP sends. Retrieval returned 3/3 images before and after, plus 2/2 for the unseen scenes. Warm accepted-cache hits were 3/3 before and 5/5 after, with zero network calls and zero encoding. Phase 4.2 CLIP scoring wall time excluding initialization was 1.733, 1.383, and 0.796 s for the comparable topics. Image encoder time was 1.011, 0.902 and 0.516 s. CLIP initialized in 1.625 s in this live run. Peak Python working set was 864.8 MiB, compared with 1,253.3 MiB in the earlier audit. Phase 4.1 download time combined provider pacing and body work, so an isolated before/after wait measurement is unavailable.

All three saved Gradient Descent scenes now route to Pillow. The earlier 52.208 s lookup is a routing diagnostic and is excluded from successful image counts. Binary Search, Power BI and Supply and Demand stayed static in the saved storyboard inputs. Database Transactions was assessed for eligibility in Phase 4.1 from its saved process timeline. It lacks the original production retrieval storyboard locally.

![Phase 4.1 and 4.2 retrieved images](../../temp/phase4_2/retrieval_comparison.jpg)

| Scene | Phase 4.2 review |
| --- | --- |
| Cloud Computing | Actual data-center racks replace a stock illustration of monitors and a cloud. Correct subject and suitable physical context. [Source image](https://pixabay.com/photos/server-room-datacenter-network-90389/) |
| Photosynthesis | Microscopic plant cells replace a leaf-vein macro. The requested chloroplasts are unlabelled and cannot be confirmed from the frame alone. [Source image](https://pixabay.com/photos/bazzania-trilobata-microscopic-cells-903627/) |
| Four-Stroke Engine | Internal cylinder and piston hardware replace the two-stroke engine exterior. The image is useful for mechanical anatomy. The exact cycle is unconfirmed from the source metadata and still image. [Source image](https://pixabay.com/photos/germany-hermekeil-aviation-museum-1349329/) |
| Unseen oscilloscope | The faceplate visibly identifies an oscillograph, although the source’s alt title says “audio mixer.” Front panel is visible. The requested probes are absent. [Source image](https://unsplash.com/photos/white-and-green-audio-mixer-5tuU44e_2e0) |
| Unseen ammonite fossil | A visible fossil with a spiral ammonite shell. Suitable for the requested comparison. [Source image](https://pixabay.com/photos/ammonite-fossil-petrification-2810722/) |

The strict review confirms one of three shared scenes completely, with meaningful improvements on the other two. The two unseen selections show their intended core subjects, with the missing oscilloscope probes limiting full educational suitability. Metadata can mislabel an otherwise correct image, and CLIP acceptance does not prove a fine-grained required feature.

### Matched offline candidate experiment

Both variants used the same Phase 4.1 12-image provider lists, the same checkpoint, CPU and thresholds. The optimized variant applied its query and metadata ordering to the same candidate pool. Times measure the full local find and scoring call with pre-existing candidate bytes, a warm model, and an empty accepted-cache entry. There was one run per combination.

| Topic | Original 12 | Optimized initial 4 | Optimized initial 6 | Optimized initial 12 | Downloaded candidates, original → chosen |
| --- | ---: | ---: | ---: | ---: | ---: |
| Cloud Computing | 5.160 s | 0.550 s | 0.560 s | 1.396 s | 12 → 6 |
| Photosynthesis | 5.367 s | 0.466 s | 0.882 s | 1.498 s | 12 → 6 |
| Four-Stroke Engine | 3.846 s | 1.226 s | 1.071 s | 1.023 s | 12 → 12 |

CLIP ran 3 image batches of 12 candidates per topic on the original path. The six-candidate policy ran 1×6 for Cloud and Photosynthesis and 2×6 for the engine after expansion. That is **108 → 24 image encodings** and **9 → 4 image-tower invocations** across these three replays. Model initialization was 0.710 and 0.458 s from the same local snapshot in separate processes. The original engine photo was irrelevant and the optimized replay exhausted its archived candidates without an acceptable image. That outcome is a retrieval miss. The fresh live query found an internal cutaway.

**Initial budget selected — six.** In the captured live list, four selected a photo of microscope equipment for Photosynthesis. Six and twelve selected the micrograph after reaching the second batch. Six matched the twelve-way choice on all three captured pools and fetched six fewer images in Cloud and engine cases. The full configured tail remains available. The capture stops when the six-way policy accepts, so the twelve comparison for Cloud and engine is limited to the captured assets. General recall and the smallest suitable budget beyond this sample remain open.

### Pipeline replay and LOC

Both measured CPU replays used the production `video_main()` media pipeline, the same saved storyboard, the same 12 candidate byte files and the same recorded audio. The harness supplied local candidate bytes, fixed slide metadata and a fixture WAV. It exercised normal image selection, Pillow, the CPU static presenter path, visual clip generation, and assembly. Scene rendering used the image each implementation selected. The fixture WAV was reused for timing, and the replay did not assess live narration, live provider latency or content planning.

| Run | Before | After |
| --- | ---: | ---: |
| Sequential CPU-only full media replay | 15.038 s | 12.099 s |
| TTS fixture copy plus image preparation in that replay | 6.251 s | 2.590 s |
| Earlier pair while other development and CUDA work overlapped | 18.936 s | 20.964 s |

The first pair had a slower visual stage during the optimized run despite faster image preparation. The sequential pair completed 2.939 s faster. These single-scene developer checks do not establish a production end-to-end performance gate. A separate optimized replay used CUDA Wav2Lip on the GTX 1650 while CLIP stayed on CPU. It produced a playable MP4 in 86.905 s with no CUDA error. FFprobe confirmed H.264, 1280×720, 30 FPS and AAC in the inspected outputs.

Samples and local logs are available for [sequential CPU baseline](../../temp/phase4_2/image42_replay_cqzte86j/controlled_tutorial/final_video.mp4), [sequential CPU optimized](../../temp/phase4_2/image42_replay_n7vpo1jc/controlled_tutorial/final_video.mp4), and [CUDA presenter optimized](../../temp/phase4_2/image42_replay_u583hemg/controlled_tutorial/final_video.mp4). The matching receipts are [CPU baseline timing](../../temp/phase4_2/e2e_sequential_before.log), [CPU optimized timing](../../temp/phase4_2/e2e_sequential_after.log) and [CUDA timing](../../temp/phase4_2/e2e_cuda.log).

| Phase 4.2 production file | Before → after LOC | Added / removed lines |
| --- | ---: | ---: |
| `image_providers.py` | 770 → 774 | 180 / 176 |
| `semantic_visual_matcher.py` | 109 → 105 | 41 / 45 |
| `visual_routing.py` | 120 → 133 | 13 / 0 |
| **Total** | **999 → 1,012** | **234 / 221** |

Line accounting compares the start-of-task copies. Much of the diff reindents the existing selection code inside bounded batches. Tests and local benchmark artifacts are excluded. Dependency additions and removals are both zero.

### Local receipts and reproduction

- [Live timing rows](../../temp/phase4_2/optimized_verified.jsonl) and [before/after image samples](../../temp/phase4_2/retrieval_comparison.jpg).
- [Candidate replay before](../../temp/phase4_2/replay_before_verified.log), [candidate replay after](../../temp/phase4_2/replay_after_verified.log), [captured candidate budget results](../../temp/phase4_2/live_budget_candidates.log), and [full backend test log](../../temp/phase4_2/backend_tests.log).
- The local baseline snapshot holding the three pre-change modules and local CLIP files is under `%TEMP%/aitutor_phase42_before`. The Phase 4.1 asset archives are `%TEMP%/phase41_tsaywei6/cache` and `%TEMP%/phase41_k1n6unp9/cache` on this workstation.

```powershell
$phasePython = "backend/.venv/Scripts/python.exe"
$before = Join-Path $env:TEMP "aitutor_phase42_before"
$env:AUDIT_CLIP_DIR = Join-Path $before "clip"
$archiveA = Join-Path $env:TEMP "phase41_tsaywei6/cache"
$archiveB = Join-Path $env:TEMP "phase41_k1n6unp9/cache"
& $phasePython temp/phase4_2/replay.py $archiveA $archiveB --before $before
& $phasePython temp/phase4_2/replay.py $archiveA $archiveB
& $phasePython temp/phase4_2/replay.py $archiveA $archiveB --before $before --e2e
& $phasePython temp/phase4_2/replay.py $archiveA $archiveB --e2e
& $phasePython temp/phase4_2/replay.py $archiveA $archiveB --e2e --avatar wav2lip
& $phasePython temp/phase4_2/retrieval_benchmark.py repeat_optimized
# Use the candidate cache directory printed by the previous command.
& $phasePython temp/phase4_2/live_budget.py "<candidate cache directory>"
```

The live script creates its output directory once per name. It reuses configured keys and provider limits. The offline script uses archived assets and fixed audio. The Commons diagram query uses its established bitmap/drawing filter with the existing raster thumbnail parameters. [Commons search filter](https://phabricator.wikimedia.org/T307736) · [MediaWiki imageinfo API](https://www.mediawiki.org/wiki/API:Imageinfo)

## Reproduction and independent validation

1. Use the same Python and existing FFmpeg binaries. Replay the original and optimized retrieval with the same credentials, CLIP checkpoint, storyboard fields, provider order and cold/warm conditions. Keep model and image cache warmth distinct. The audit fixtures are in [Phase 4.1](../validation/phase4_1_image_retrieval_audit.md), and the [retrieval harness](../../temp/phase4_2/retrieval_benchmark.py) has the exact inputs.
2. Compare each selected image against the requested subject, variant and required component. Grade static rerouting and fallback independently of successful image retrieval. For images with insufficient metadata, check what the asset visibly depicts.
3. Verify candidate counts, accepted-cache reuse, bounded service fallback and provider rules. Test 429 Retry-After, independent provider buckets, redirect handling, invalid MIME/size responses, unavailable provider and a slow network. Compare 4/6/12 initial sizes using the same candidate order and score thresholds.
4. Repeat a production tutorial with matched scene inputs, caches and network settings. Record total wall time, licensed source provenance, CPU/VRAM, static and Wav2Lip presenter paths, LLM/TTS requests, audio completeness and final media. Keep semantic animation off.
5. Use the Phase 4.1 gates for exact-subject relevance, appropriate-image coverage, median and tail retrieval latency, and no end-to-end regression. The independent verdict belongs to Gemini.
