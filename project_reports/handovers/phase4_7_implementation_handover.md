# Phase 4.7 Implementation Handover

## Final status

**PARTIAL — not ready for production acceptance.** The exact fixture rerun improved the mercury-barometer result, and the selected 12-second deadline returned the same image set as 15 seconds with fewer provider requests/CLIP encodes and a much shorter worst-case latency. However, plant-cell mitosis and oxygen production still have no suitable image; silicon-wafer imagery is only an integrated-circuit close-up. The unseen target and oxygen regression therefore remain open. The current architecture does not expose enough semantic metadata to implement a reliable generic contradiction filter without a taxonomy or another semantic model, both excluded by the task.

## Production changes

No production source changes were made in this final patch. This follows the instruction to stop rather than add a fragile metadata heuristic. The already completed Phase 4.7 changes remain:

- `backend/functions/image/image_providers.py`: shared per-scene retrieval deadline, deadline checks before candidate work, post-download return before CLIP when the deadline has expired, Commons-first diagram selection, compact context-preserving Commons query, and existing response cleanup.
- `backend/functions/visual/visual_routing.py`: generic analogy prefix/suffix handling.

The `find()` post-expiry regression and Commons-query test remain in `backend/tools/test_phase4_4_retrieval.py`. No dependencies were added. `SEMANTIC_ANIMATION_ENABLED=false` remains in effect.

## Metadata filtering and query findings

Candidate titles/tags/descriptions plus `visual_query`, narration, topic, and `must_show` are available. They are useful for ranking, but the current format has no structured subject identity or subtype relation. Incomplete metadata is common. Thus a generic token mismatch would incorrectly reject valid candidates, while a reliable rule for `aneroid` versus `mercury` or `mouse` versus `plant` requires semantic knowledge not represented in these fields. No fragile contradiction detector or global threshold change was added.

The exact query context was already present:

- Mitosis: `plant cell mitosis microscope chromosomes`.
- Oxygen: `oxygen production plant Photosynthesis Chloroplasts` (scene narration also describes green plants and leaves).

The reruns show this is not simply missing context: both cases still fail retrieval within the deadlines. No subject-specific query rewrite was justified.

## Graphify and reviewer reconciliation

The repository Graphify index at `graphify-out/graph.json` maps `get_image()` to `ImageSearchService` and the candidate path through `find()` to ranking/feature scoring. The index was built at commit `e56e60e` and its source line locations are stale; I verified the current functions directly in `image_providers.py` before relying on it.

The latest independent review artifact is `phase4_5_fast_revalidation_report.md`. Its note that the deadline matrix predated the Commons compaction describes the earlier capture. The `final_12/` and `final_15/` runs documented here were made after that compaction against the same exact fixture JSON. The matched Cloud run is also recorded above; it is not a clean performance pass because the CPU Wav2Lip attempt failed and required a GPU continuation. The full backend suite was run in the previous completion pass (176 passed, 3 failed, 2 collection errors, 30 subtests); the latest focused-only reviewer check did not rerun it.

No generic metadata contradiction guard was added. Provider results do not expose consistent structured fields: titles may be filenames, tags, or alt text, while subtype words such as `aneroid` or species words such as `mouse` require relationships to the requested `mercury` or `plant` context. Missing terms cannot establish contradiction. A compact exception list would encode the benchmark cases, and a broad lexical mismatch would reject valid images. This remains the documented blocker rather than introducing a fragile heuristic.

## Final 12s versus 15s benchmark

Both runs used `temp/phase4_7/task3_relevance_report.json`, the same 20 exact inputs, final production source, CPU CLIP, and fresh per-run caches. “Image returned” is not the same as relevant retrieval; all accepted images were visually inspected. Each result and downloaded image is in `temp/phase4_7/final_12/` and `temp/phase4_7/final_15/`.

| Budget | Relevant external images | Returns | Median | Maximum | Attempts | HTTP requests | CLIP image encodes | Max deadline overrun |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 12 s | 17/20 | 18/20 | 6.159 s | 11.116 s | 20 | 142 | 214 | 0 s |
| 15 s | 17/20 | 18/20 | 6.015 s | 21.039 s | 22 | 148 | 238 | 6.039 s |

The relevance breakdown is 13/14 original inputs, 4/5 unseen inputs, and 0/1 oxygen-production reproduction. The integrated-circuit close-up returned for the silicon-wafer fixture is not counted as an appropriate wafer visual. The extra oxygen fixture is outside the 14+5 denominator.

### Important case results

- Human heart: suitable Wikimedia schematic with RA/LA/RV/LV labels.
- Mercury barometer: suitable Torricelli mercury-column diagram (`Proef van Torricelli.jpg`); the earlier aneroid barograph was not returned in these runs.
- Plant-cell mitosis: no result within either budget; existing deterministic slide fallback is used. This is a retrieval failure, not an animation/image success.
- Oxygen production: no result within either budget; fallback is used.
- Cloud data-center racks: relevant server-rack image returned in isolated fixture retrieval.
- Silicon wafer: an integrated-circuit close-up was returned; judged too broad for the requested wafer and counted incorrect.

Contact sheets: `temp/phase4_7/final_12/contact_1.jpg`, `contact_2.jpg`, `temp/phase4_7/final_15/contact_1.jpg`, and `contact_2.jpg`. The exact per-query outcomes, titles, timing, attempts, HTTP requests, CLIP encodes and rejection reasons are recorded in each folder's `results.jsonl`.

### Selected deadline

**12 seconds**, provisionally. It returned the same 18 images and same relevant set as 15 seconds, while using 6 fewer HTTP requests and 24 fewer CLIP image encodes. Its maximum was 11.116s versus 21.039s at 15 seconds. This selects the better measured latency/resource trade-off; it does not satisfy the outstanding relevance gates. A blocking download or CLIP call can still exceed the nominal deadline, as the 15-second oxygen run demonstrated.

## Matched Cloud Data Center run

Fixture: `temp/phase4_7/task5_cloud_151601_matched.json`. I reused the saved script/storyboard, ran the normal audio-and-image stage with the selected 12s budget and five Edge TTS requests, then reused those generated assets for Wav2Lip and assembly. No script/storyboard generation was repeated. The matched run directory is `backend/runs/phase47_cloud_deadline12_20261208/`.

- TTS requests: 5, matching the fixture's 5.
- Audio/image preparation wall: 37.665s (run event interval 39.456s).
- Scene retrieval: 37.361s summed from the visual manifest; compared with Phase 4.2's 31.04s, this is +6.321s / +20.4%.
- External images returned: 2 of 5 scenes. Three scenes used fallback (two retrieval deadline/score failures and one scene with image search disabled). Fallback is not counted as retrieval success.
- CPU Wav2Lip attempt failed before inference with `AssertionError: Invalid device id` after `CUDA_VISIBLE_DEVICES` was emptied. No Wav2Lip code was modified.
- Reused the same audio and visuals with the existing GTX 1650 Wav2Lip path; inference completed. Its duration is approximately 111s, derived from the measured command-session wall less the separately timed assembly (27.757s), not emitted as an exact stage timer.
- FFmpeg overlay/concat assembly: 27.757s.
- Final file: `backend/runs/phase47_cloud_deadline12_20261208/final_video.mp4`, H.264, 1280×720, 30 FPS, AAC, 85.889s; `ffprobe` succeeded.

The time from the initial TTS-stage start to the final file's modification time was 334.271s, but includes the failed CPU Wav2Lip attempt, manual GPU recovery, and time between invocations. It is **not a valid matched E2E benchmark**. Phase 4.2's 160.90s E2E number cannot be compared fairly to that elapsed time. The isolated image-retrieval comparison above is the available performance result. This run did not pass the Cloud visual quality gate because only two scenes retrieved images and one requested switch visual received a generic router image.

## Regression results

Focused image/routing suite:

```powershell
backend/.venv/Scripts/python -m pytest backend/tools/test_phase4_4_retrieval.py backend/tests/test_image_providers.py backend/tests/test_semantic_visual_matcher.py backend/tests/test_hybrid_visual_engine.py -q
```

**75 passed in 13.99s**, including post-deadline CLIP prevention, query compaction, cache/routing, provider pacing and deterministic fallback checks.

Complete backend suite:

```powershell
backend/.venv/Scripts/python -m pytest backend/tests backend/tools --continue-on-collection-errors -q
```

**176 passed, 3 failed, 2 collection errors, 30 subtests passed** (23.56s). The prior baseline was 177 passed, 2 failed, 2 collection errors, 30 subtests passed. The two collection errors and two historical failures remain: missing `backend/functions/cache_utils.py`, missing `split_script_into_smart_chunks`, stale `generate_image_queries`, and a live-provider/storyboard expectation mismatch. One additional failure was observed in `test_malformed_json_triggers_repair_then_succeeds`; it reached the live Cerebras path and returned the incomplete-script fallback. This is newly observed but provider-dependent; since production image code was unchanged in this patch, it is not attributed to image retrieval. Zero new backend regressions is not established.

## Dependencies, calls, and limitations

- New production dependencies: zero.
- No DDGS or Scrapling.
- Five TTS requests in the matched run, equal to the reference fixture.
- No per-image or animation-specific LLM request was introduced. The normal slide-planning path ran as part of the existing audio/image stage; its provider request count was not instrumented.
- The generic metadata contradiction defect remains unresolved. No additional model, taxonomy, subject-specific rule, or threshold inflation was introduced. No tests for a new contradiction helper were added because no reliable helper was implemented; the exact failing cases remain in the live benchmark records for revalidation.
- CPU-only Wav2Lip execution failed in this environment; GPU continuation succeeded. This is reported as an environment/path limitation, not changed in Phase 4.7.

## Phase 4.8 readiness

**PARTIAL.** The 12-second deadline is the best measured option from these two runs, but the 4/5 unseen relevance result, mitosis and oxygen misses, Cloud fallback rate, non-comparable E2E timing, and unresolved generic metadata contradiction prevent acceptance. Gemini should inspect the final contact sheets and JSONL records, reproduce the cases on final source, and keep image returns separate from relevant-image success and fallback. Do not self-approve production acceptance or proceed to Phase 5.
