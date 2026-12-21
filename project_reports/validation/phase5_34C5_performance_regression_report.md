# Phase 5.34C.5 Performance and Regression Verification

Branch: `wave2lip-integration`\
Verification only. No production source was changed.

## Summary

- Matched six-case renderer mean: **67.05 ms/slide** versus **44.61 ms** in Phase 5.2, a **50.31% increase**. It remains below the 85 ms aggregate target.
- The long-text fixture is a significant regression: **186.40 ms mean**, **114.78 ms median**, **473.99 ms maximum**, versus the 52.73 ms Phase 5.2 mean. This result is not explained by the other five cases, which stayed near baseline. Treat the performance gate as **CONCERN / not ready for independent acceptance** until the long-text behavior is explained.
- Adaptive layouts averaged **19.36 ms** across six families. Dense mixed-media stress cases averaged **116.47 ms** across four fixtures, with two fixture means over 85 ms.
- The 17 deterministic Phase 5.34C.4 fixtures passed, including overflow diagnostics and presenter pixels. Focused pytest passed **13/13**.
- The one broad run matches the Phase 5.2 baseline counts: **201 passed, 2 failed, 2 collection errors, 30 subtests**, in 86.74 s pytest time (90.35 s process wall time). No failure reaches the slide renderer.

## Graphify and source review

Graphify CLI `check-update .` completed without reporting pending extraction. `graphify-out/graph.json` is dated 16 Dec 2026 12:31:55, after `get_image_function.py` (12:31:22) and `slide_utils.py` (12:31:00). No source changed in this verification, so no refresh was needed. Targeted queries identify `get_image()` and `_render_scene_concept_slide()` as production callers of `SlideCanvasRenderer`; focused tests include validated-spec, legacy fallback, normalized round-trip, sparse input and reference safety. Findings were cross-checked against the source and Phase 5.34C.4 report. The Graphify package warns that its installed CLI (0.9.53) is older than the copied skill version (0.17.1); no upgrade was performed for this verification.

The separate MCP CodeGraph index is not initialized in this workspace. The existing repository Graphify graph was used as requested. `phase5_1_gamma_slides_architecture_audit.md` was not found in the repository or Downloads. The Phase 5.2 independent acceptance report was available in Downloads and supplied the original benchmark details.

## Matched Phase 5.2 benchmark

The existing `temp/phase5_2/bench.py` ran five renders per fixture with CPU-only settings, JPEG output, and `tracemalloc`, matching its prior method. The same six fixtures and appended sixth bullet / table row were used. Baseline means are from the Phase 5.2 independent acceptance report. Percent change is in mean render time.

| Fixture | Phase 5.2 mean | Current mean | Current median | Current max | Mean change | Current peak traced Python allocation |
|---|---:|---:|---:|---:|---:|---:|
| Short text | 20.67 ms | 26.07 ms | 14.28 ms | 74.70 ms | +26.12% | 0.51 MB |
| Long text, six bullets | 52.73 ms | 186.40 ms | 114.78 ms | 473.99 ms | +253.50% | 0.57 MB |
| Six-node flowchart | 46.13 ms | 44.56 ms | 37.95 ms | 70.03 ms | −3.40% | 0.59 MB |
| Comparison table | 83.74 ms | 81.10 ms | 66.74 ms | 135.33 ms | −3.15% | 0.61 MB |
| Cycle | 39.85 ms | 38.44 ms | 33.50 ms | 58.85 ms | −3.54% | 0.62 MB |
| Reference image | 24.51 ms | 25.74 ms | 22.66 ms | 39.03 ms | +5.02% | 0.70 MB |
| **Six-case aggregate mean** | **44.61 ms** | **67.05 ms** | — | **473.99 ms max observed** | **+50.31%** | — |

Current summed case means are 402.31 ms across six fixtures. Renderer initialization was 22.07 ms in this run versus 8.16 ms baseline. The separate adaptive/dense process initialized in 7.04 ms, indicating startup timing varied between processes. Treat init timing as a separate, noisy measure.

The memory values are Python allocation peaks from `tracemalloc`, not process RSS. The Phase 5.2 after-run values from the same harness were 0.52, 0.56, 0.58, 0.60, 0.61 and 0.68 MB respectively. Current deltas are between −0.01 and +0.02 MB. They do not indicate a material Python-allocation increase. No RSS comparison is claimed.

Raw benchmark JSON and the six generated slide files are under `temp/phase5_2/c5_matched/`. Per-case means, medians, maxima, dimensions and allocation peaks are in `p51_slide_benchmark.json`.

## Adaptive and dense layout measurements

A temporary CPU-only harness rendered each case five times using the same Pillow renderer, JPEG output, dimensions and `tracemalloc` measurement. These cases extend the matched baseline and are reported separately rather than mixed into its aggregate.

| Case | Mean | Median | Maximum | Peak traced Python allocation | Output |
|---|---:|---:|---:|---:|---|
| `title_visual` | 22.93 ms | 16.06 ms | 50.39 ms | 0.51 MB | 1280×720 |
| `concept_cards` | 14.93 ms | 14.39 ms | 17.28 ms | 0.54 MB | 1280×720 |
| `comparison_cards` | 30.12 ms | 27.90 ms | 39.04 ms | 0.56 MB | 1280×720 |
| `process_steps` | 16.92 ms | 16.42 ms | 19.12 ms | 0.57 MB | 1280×720 |
| `timeline` | 16.03 ms | 15.52 ms | 18.45 ms | 0.57 MB | 1280×720 |
| `summary_cards` | 15.23 ms | 14.48 ms | 16.60 ms | 0.58 MB | 1280×720 |
| Dense: 8 nodes, 6 bullets, 6 rows | 145.62 ms | 95.62 ms | 347.51 ms | 0.62 MB | 1280×720 |
| Dense: 6-row table plus equation | 32.17 ms | 30.75 ms | 38.31 ms | 0.63 MB | 1280×720 |
| Dense: code, reference, 6 bullets | 34.72 ms | 31.30 ms | 48.39 ms | 0.66 MB | 1280×720 |
| Dense: diagram, reference, code, bullets and table | 253.37 ms | 107.56 ms | 837.14 ms | 0.70 MB | 1280×720 |

Six adaptive families averaged 19.36 ms per fixture. The four dense fixtures averaged 116.47 ms. Two dense means and medians exceeded 85 ms. Large first-iteration spikes appear in both high-density fixtures, while their medians remain 95.62 and 107.56 ms. This supports a content-density cost but does not by itself explain the long-text baseline regression.

Raw data and samples: `temp/phase5_34C5/adaptive_dense/benchmark.json` and `temp/phase5_34C5/adaptive_dense/slides/`. Harness: `temp/phase5_34C5/bench_adaptive.py`.

## Focused and visual verification

- `temp/phase5_34C4/verify.py`: all **17/17** fixture assertions completed successfully under `CUDA_VISIBLE_DEVICES=-1` and `SEMANTIC_ANIMATION_ENABLED=false`. This reran the 12 dense/mixed-media cases plus five targeted variants. All were 1280×720. Presenter region plus safety margin pixels matched the blank baseline. Reference contain/corner assertions passed. The six intentionally irreducible labels retained six ellipses and six warnings, without duplicate measurement warnings.
- Focused renderer and semantic-animation fallback pytest command: **13 passed in 11.41 s**.
- Raw fixture evidence: `temp/phase5_34C4/evidence.json`; full-resolution samples: `temp/phase5_34C4/*.jpg`.

## Broad backend regression

Command, run once against the current source with CPU-only and semantic animation disabled:

```powershell
$env:SEMANTIC_ANIMATION_ENABLED='false'
$env:CUDA_VISIBLE_DEVICES='-1'
$env:CPU_ONLY='true'
backend/.venv/Scripts/python.exe -m pytest backend/tests backend/tools --continue-on-collection-errors -q
```

Result: **201 passed, 2 failed, 2 collection errors, 30 subtests passed**. Pytest reported 86.74 s; process wall time was 90.35 s. The Phase 5.2 reference was 201 passed, 2 failed, 2 collection errors, 30 subtests in 81.59 s.

| Failure | Classification and evidence |
|---|---|
| `test_chunk_id_alignment.py::test_generated_visual_specs_keep_query_text_and_chunk_id_bound` | Existing API drift. It calls removed `generate_image_queries`; the error occurs before slide rendering. |
| `test_storyboard_planner.py::TestCreateStoryboard::test_successful_llm_generation` | Existing live-provider/test mock mismatch. The test patches Gemini, but current code takes the Cerebras path. The captured log shows two Cerebras requests (initial response plus one-shot repair) and a returned title different from the Gemini fixture expectation. This is a provider test/mock mismatch, not a renderer regression. This broad test run did make live provider requests; benchmark and rendering fixtures made none. |
| `test_cache_lookup_refactor.py` collection | Existing missing `backend/functions/cache_utils.py` module. |
| `test_pipeline_storyboard_integration.py` collection | Existing import mismatch: `split_script_into_smart_chunks` is not exported from `create_audio_image_function.py`. |

The same failure and collection-error categories and counts appear in the Phase 5.2 baseline. All are outside the modified slide-rendering path. Full transcript: `temp/phase5_34C5/broad_pytest.txt`.

## Final source/configuration check

- No production source or dependency manifest was modified in C.5. No new dependencies, pipeline stages, rendering calls or production LLM/TTS requests were added.
- `SEMANTIC_ANIMATION_ENABLED` was explicitly false in checks; source routing defaults it to false when unset.
- CPU-only rendering was used. The presenter bounds remain `[965, 435, 1220, 660]`; fixture pixel checks confirmed the reserved region remains unchanged.
- Restricted image retrieval source was not modified. Existing local modifications elsewhere in the working tree predate this verification and were preserved.
- This renderer benchmark does not represent end-to-end generation time. Matched tutorial/video benchmarking remains for Phase 5.5.

## Status and next action

Focused correctness and regression counts match their acceptance evidence. Aggregate matched rendering remains under 85 ms, but the long-text case regressed by 253.50% and dense mixed layouts include cases above 85 ms. **C.5 is PARTIAL for performance readiness.** Do not send this as an unqualified performance pass. Before independent acceptance, profile the long-text fit/layout path with the matched fixture and determine whether the slowdown is content-driven or environmental. Do not use this report to infer end-to-end generation performance.

## Reproduction commands

Run from the repository root in PowerShell. The benchmark commands render locally and make no LLM/TTS requests.

```powershell
$env:SEMANTIC_ANIMATION_ENABLED='false'
$env:CUDA_VISIBLE_DEVICES=''
$env:CPU_ONLY='true'
backend/.venv/Scripts/python.exe temp/phase5_2/bench.py c5_matched
backend/.venv/Scripts/python.exe temp/phase5_34C5/bench_adaptive.py
$env:PYTHONPATH='backend'
$env:CUDA_VISIBLE_DEVICES='-1'
backend/.venv/Scripts/python.exe temp/phase5_34C4/verify.py
backend/.venv/Scripts/python.exe -m pytest backend/tools/test_phase5_2_slides.py backend/tools/test_semantic_animation_stabilization.py::SemanticAnimationStabilizationTests::test_visual_pipeline_falls_back_to_static_when_animation_fails -q
```

The broad suite was run once as requested. Its live Cerebras test path made two provider requests (the initial response and one-shot repair); no TTS request was observed. Do not use the broad-suite command as a provider-free check until that test is isolated or mocked against the active provider.
