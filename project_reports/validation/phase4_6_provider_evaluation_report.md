# Phase 4.6 Alternative Image Retrieval Evaluation

**Repository:** `rushiBhatt01/Ai_tutor`\
**Branch:** `wave2lip-integration`\
**Mode:** Isolated spike. No production files modified.

## Decision

**Recommend format-aware retrieval with a shared per-scene deadline and the existing CLIP evaluator. Do not add DDGS or Scrapling.**

The existing adapters provide attribution, licensing, host, download-size, image validation, cache and feature-score checks. DDGS returned useful search titles quickly, but many observed results point to commercial stock providers or other sites without a reusable license contract. DDGS is a metasearch front end and its image records do not provide a normalized, verified reuse license. Integrating it as an image source would require a second source-validation and licensing path, while its results often repeat indexed stock results.

The evaluation script and temporary package live under `temp/phase4_6/`. No production code or dependency manifest was changed. Existing unrelated working-tree changes were preserved.

## Root causes from the Phase 4.5 report

- Exact multi-term `must_show` phrases can make Commons search too restrictive. Ranking helps only after candidates for the subject are returned.
- Ambiguous queries can produce matching words but the wrong domain. “Oxygen production plant” has strong industrial meanings.
- A positive CLIP score cannot prove the requested species, anatomy, instrument mechanism or process state. Heart and mitosis failures require source choice and metadata checks alongside CLIP.
- Sequential provider fallthrough creates 25–42 second tails on failed or weak matches. A shared per-scene budget should cover provider waits, downloads and scoring.
- `visual_routing.py` checks whether the concept starts with “analogy”. The Phase 4.5 suffix form, “Pressure cooker analogy”, misses that check.

## Graphify findings

The generated Graphify index is stale at commit `e56e60e5`, so I used it for navigation and verified the current paths against source. The retrieval path is `create_audio_image → get_image → ImageSearchService.find`, with CLIP scoring in `semantic_visual_matcher.py::_score_prompts`. Current modules are `backend/functions/image/image_providers.py`, `backend/functions/image/semantic_visual_matcher.py`, and `backend/functions/visual/visual_routing.py`.

## Inputs evaluated

The eight Phase 4.5 query strings were retained:

| Case | Visual query | Required features from report |
|---|---|---|
| Human heart anatomy | `human heart anatomy chambers labeled diagram` | heart, chambers |
| Plant cell mitosis | `plant cell mitosis microscope chromosomes` | plant cell, mitosis, chromosomes |
| Oxygen production | `oxygen production plant` | oxygen production in plants |
| Mercury barometer | `mercury barometer glass tube column labeled` | mercury column, tube, labels |
| Data center cooling | `data center cooling aisle servers` | cooling aisle, servers |
| Modular data center | `modular data center architecture diagram` | modular architecture |
| Hot-swap power supply | `hot swap power supply server replacement` | hot-swap power supply |
| Leaf cross-section | `leaf cross section photosynthesis labeled` | leaf cross-section, photosynthesis |

Six unseen queries covered water cycle, mitochondrion structure, transformer induction, volcano cross-section, B-tree indexing and solar-eclipse geometry. The Phase 4.5 report did not expose every structured topic and `must_show` value in a machine-readable artifact, limiting strict matched replay.

## DDGS result

DDGS **9.16.1** was installed to a temporary target only. Package metadata reports MIT licensing, Python >=3.10, and runtime dependencies `click`, `primp`, and `lxml`. The documented image API offers image-type, size, layout, safe-search and license filters. Those result filters do not establish an individual image's copyright or grant reuse rights.

Fourteen calls used the eight queries above and six unseen queries, requesting eight results with safe search on and the “Share” license filter. Ten calls returned eight records. Three calls hit Windows console encoding errors while serializing non-ASCII result metadata, including the heart query. Search calls completed in approximately **0.34–1.31 seconds**. The encoding errors happened after a search result was returned.

The result titles looked relevant for mitosis, mercury barometers, data-center cooling, hot-swap power supplies, leaf cross-sections, mitochondria, transformer diagrams, volcano diagrams and solar eclipses. Returned domains included Alamy, Getty, iStock, Shutterstock, Adobe Stock, Dreamstime, Pinterest and commercial suppliers. The “Share” filter did not verify item-level reuse terms. Oxygen-production results predominantly described industrial PSA oxygen plants, confirming query polysemy.

No DDGS image was downloaded or counted as suitable because item-level licensing and visual content require verification. Consequently, this spike does **not** claim a CLIP-ranked DDGS relevance rate. Full strategies B–D with CLIP-scored licensed downloads remain unmeasured. The fast metadata probe does not establish end-to-end retrieval time after safe downloads, validation, CLIP scoring and license review.

## Current provider examples

The Phase 4.4 samples were visually inspected in `temp/phase4_6/phase44_samples.jpg`:

- Human heart: Wikimedia labeled cross-section diagram, relevant.
- Mitosis: Wikimedia chromosome-condensation micrograph, relevant to chromosome state but without clear plant-cell context.
- Oxygen production: a leaf macro avoids the industrial-facility error but does not depict oxygen release. Exact Phase 4.5 inputs have also failed retrieval.
- Refraction: Wikimedia prism ray-path diagram.
- Data center: Pixabay server-rack aisle.

The Phase 4.5 report remains the source for the failed barometer, modular architecture and hot-swap results. This spike did not rerun every production provider against all fourteen cases with isolated caches and full visual inspection, so its Phase 4.5 relevance rates remain the complete comparable benchmark.

## Deadline trade-off

I did not run full 8-, 12- and 15-second production-style deadline experiments for every strategy. DDGS metadata searches completed under 1.31 seconds in this sample, but its image downloads and verification were not measured. Existing Phase 4.5 observations show unrestricted sequential fallback can reach 24.76–41.77 seconds. A shared scene deadline directly caps that tail, but selecting a budget without measuring successful recall would be speculative.

| Budget | Expected effect | Required evidence |
|---|---|---|
| 8 s | Strong tail reduction, may cut off Commons or asset download | Per-subject relevance and success rate |
| 12 s | Middle trade-off | Same plus median and p95 latency |
| 15 s | More time for slower providers and CLIP | Same plus matched end-to-end comparison |

Check the deadline between blocking operations and pass remaining time to network operations. On expiry, return the existing static fallback and report retrieval failure.

## Alternatives

| Strategy | Evidence | Complexity / risk | Decision |
|---|---|---|---|
| A. Phase 4.4 providers | Existing licensing, validation, cache and CLIP; known relevance and latency defects | Low | Keep as base |
| B. DDGS + existing CLIP | Fast metadata and relevant titles, but non-uniform reuse licenses and unmeasured safe downloads | Adds dependency and source-policy path | Reject |
| C. Format-aware existing provider order | Commons suits labeled diagrams, Pixabay suits photographs. Phase 4.4 already partly implements this, but exact failures remain | Low | Retain and correct |
| D. Metadata filtering + CLIP | Existing tags/titles can prefilter candidates. DDGS results also demonstrate metadata ambiguity and unreliable license labels | Risk of rejecting niche images | Apply narrowly with measured evidence |
| Scrapling | No demonstrated page-extraction gap | Adds site-specific scraping and access-policy work | Reject |

## Minimal Phase 4.7 plan

Recommend **format-aware retrieval with a bounded fallback** using existing providers.

- `backend/functions/image/image_providers.py::ImageSearchService.find`: share a monotonic deadline across attempts, select providers by photo/diagram intent, skip equivalent queries, and stop when the time budget expires.
- `WikimediaCommonsProvider.search` and existing metadata checks: avoid downloading clearly contradictory candidates. Keep existing host and license checks.
- `_download`: apply remaining time to connection and streamed-body operations without changing the global rate limiter.
- `backend/functions/visual/visual_routing.py::route_scene`: match analogy cues anywhere in the concept while retaining mathematical-plot exclusions.
- `backend/tools/test_phase4_4_retrieval.py` and `backend/tests/test_image_providers.py`: test analogy suffixes, 8/12/15-second deadline behavior, equivalent-query suppression, contradiction filtering and deterministic fallback.

No new production dependencies. Estimated **20–45 production LOC**, mostly deadline propagation and a small generic metadata filter. Estimate only.

Phase 4.7 should replay the original 14 cases and six unseen cases, control caches and candidate limits, and report visual correctness, failures, median/max latency, HTTP requests, downloads, CLIP encodes and memory. Benchmark the deadline matrix and a matched end-to-end case before production changes.

## Limitations

- DDGS metadata can aid discovery, but individual license terms, page access and image correctness were not validated. Its image license filter is not a reuse grant.
- Full DDGS-to-CLIP strategy benchmarking and complete current-provider replay were not completed. No 90% acceptance claim is made.
- Oxygen-production imagery remains difficult. A leaf is contextually relevant but does not show oxygen output. Static fallback may be preferable to a misleading image.
- Exact structured topic and required-feature values were missing for some original cases.
- The 8/12/15-second recall trade-off remains unmeasured.
- The Phase 4.5 report's live-provider storyboard discrepancy is outside image retrieval and should stay isolated during revalidation.

## Reproduction artifacts

- `temp/phase4_6/ddgs_probe.py` — isolated DDGS metadata probe.
- `temp/phase4_6/ddgs_results.jsonl` — returned titles, image URLs, reported dimensions and elapsed times. Some entries contain console-encoding errors.
- `temp/phase4_6/vendor/` — temporary DDGS 9.16.1 package and dependencies, not a production environment.
- `temp/phase4_6/phase44_samples.jpg` — contact sheet of inspected Phase 4.4 outputs.

No production changes were made. Phase 4.7 should validate the existing-provider deadline path before reconsidering a new search library.
