# Phase 4.1 image retrieval audit

**Branch** `wave2lip-integration` · **Date** 2026-12-08

Keep the existing API adapters and Pillow fallback. Phase 4.2 should first share CLIP image features across prompts, then improve subject matching and reduce candidate fetches. The audit ran with `SEMANTIC_ANIMATION_ENABLED=false`. Production code, dependencies and caches were untouched.

Three eligible image lookups took **14.16–21.28 s cold** and **20–30 ms warm**. All returned technically accepted images, and all missed the required subject or visible feature. A separate routing diagnostic took **52.21 s** to select a mechanics drawing for Gradient Descent. On an offline 12-image replay, sharing CLIP image features reduced median scoring from **3.575 s to 1.141 s**, with a maximum score difference of **1.2 × 10⁻⁷**. This measures CPU scoring on the same assets.

## Architecture

Graphify’s report and `graph.json` identify the edges `video_main → create_audio_image → get_image → ImageSearchService`, `get_image → SlideCanvasRenderer`, and `rank_images → _load_model`. The source confirms the following runtime paths.

| Step | Implementation |
| --- | --- |
| Query planning | `backend/functions/script/langgraph_pipeline.py::generate_storyboard` and `backend/functions/script/create_storyboard_function.py::create_storyboard` generate `Scene.visual_query` in the existing storyboard. `backend/functions/image/generate_queries_function.py::generate_storyboard_slide_specs` consumes visual intent in its existing slide-metadata call, with a deterministic fallback. `create_audio_image` passes the storyboard query to retrieval. |
| Visual routing | `backend/functions/visual/visual_routing.py::route_scene` uses requested type and real-world, physical technology, motion and architecture cues. Pillow is the fallback. An explicit semantic animation becomes Pillow when the flag is off. Broad cue words such as “graph” can select an image for a mathematical plot. |
| Concurrency | `backend/functions/pipeline/create_audio_image_function.py::create_audio_image` runs one image worker alongside serial Edge TTS. `backend/functions/image/get_image_function.py::get_image` loops through scenes on that worker. Searches and image downloads within a scene are sequential. |
| Search | `backend/functions/image/image_providers.py::ImageSearchService.find` uses `build_query`, `refine_query` and the existing adapters. Default order is Pixabay, Wikimedia Commons, Unsplash. Pexels is configurable. The default bounds are two attempts per provider and 12 candidates per search. |
| Filter and download | `find` checks declared dimensions, license, creator, attribution and page host. `_download` checks HTTPS, image host, same-provider redirects, content type, byte cap, decoded dimensions and contrast. Pillow verifies the image, normalizes EXIF orientation and stores a resized JPEG. |
| Rank | `backend/functions/image/semantic_visual_matcher.py::rank_images` runs once for the query and again for the topic prompt. `score_visual_features` evaluates required and excluded features in a third call. Each call already batches candidates. All three can decode and encode the same images. `_load_model` lazily loads shared CPU CLIP weights, while package and legacy exports import the Python dependencies eagerly. |
| Reuse and fallback | `_cached` validates accepted assets against provider order, query, feature constraints, policy thresholds, dimensions and SHA-256. A hit skips the network and CLIP. Candidate files written during misses use query-dependent keys. Failed retrieval falls through to a complete Pillow slide. |
| Clip composition | `get_image` records source provenance, scene fingerprint, slide hash and timings in the run manifest. `backend/functions/visual/visual_pipeline_graph.py` passes the prepared output to `backend/functions/visual/visual_renderer.py::render_all_visual_scenes`, which verifies provenance and can reuse a matching rendered clip. |

## Baseline

| Topic | Local scene evidence and decision |
| --- | --- |
| Binary Search | Saved Phase 3.7 live storyboard. Sorted array and pointer scenes stayed Pillow. |
| Power BI | Saved Phase 3.7 live storyboard. Source table and column rename scenes stayed Pillow. |
| Cloud Computing | Labeled fixture for physical data-center server racks. Current route was web image. Abstract cloud service models are beyond this fixture. |
| Photosynthesis | Labeled fixture for a chloroplast microscope image based on the saved chloroplast narration in `backend/runs/phase322/topics.json`. Current route was web image. |
| Database Transactions | Saved lifecycle narration and timeline in `backend/runs/phase322/topics.json` and `08_db_transactions.json`. Begin, update, commit and rollback are process states suited to a diagram. Excluded from network measurement. Original storyboard routing was unavailable locally. |
| Gradient Descent | Saved Phase 3.7 live storyboard. A loss-function plot was routed to hybrid image. The requested graph can be drawn from the lesson content. Measured once as a routing diagnostic and excluded from eligible retrieval totals. |
| Four-Stroke Engine | Labeled fixture for a piston and cylinder cutaway. Current route was hybrid image. |
| Supply and Demand | Saved Phase 3.7 live storyboard. Numerical relationship scenes stayed Pillow. |

The smoke harness called production `ImageSearchService.find` with the same scene fields and constraints used at image preparation. Two fresh Windows/Python 3.10 processes used separate temporary caches and the configured live providers. Each lookup had an empty accepted cache entry followed by an immediate repeat. CLIP weights were already available on disk. Phase 3.5’s timing separates retrieval and rendering in the manifest, but its combined TTS and image measurements do not isolate candidate work. This audit measured retrieval only.

| Topic | Cold / warm wall | Provider search time | Download calls / distinct candidate JPEGs | CLIP scoring | HTTP sends cold / warm | Peak Python working set |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| Cloud Computing | 21.283 s / 20 ms | Pixabay 0.387 s | 12 / 12 | 3.489 s plus 6.234 s initialization | 13 / 0 | 1,232.9 MiB |
| Photosynthesis | 14.160 s / 30 ms | Pixabay 0.305 s | 12 / 12 | 2.642 s, model warm | 13 / 0 | 1,253.3 MiB |
| Four-Stroke Engine | 15.137 s / 29 ms | Pixabay 0.328 s | 12 / 12 | 3.555 s, model warm | 13 / 0 | 1,252.8 MiB |
| Gradient Descent diagnostic | 52.208 s / 23 ms | Pixabay 0.683 s over 2; Commons 1.181 s over 2; Unsplash 0.807 s | 36 / 25 | 15.461 s including unseparated initialization | 42 / 0 | 1,253.3 MiB |

The eligible median was **15.137 s cold and 29 ms warm**, with **39 HTTP sends cold and zero warm**. Accepted-cache hits were 0/3 cold and 3/3 warm. The service failure rate was 0/3 and exact educational success was 0/3. Search times include adapter work and rate limiting. HTTP sends count search, asset, tracking and redirects. Download calls include rejected candidates and may exceed the number of distinct stored JPEGs. The eligible candidate work took **11.16–11.24 s per 12 candidates**. HTTP sends alone consumed **0.549–0.681 s** through response headers. Timings nest and include different fractions of pacing and I/O. Working set is the peak for the whole Python process. Only the diagnostic exercised provider fallback. Single lookups per scene establish defects and approximate costs, without supporting population-wide latency or failure estimates.

## Sample images and relevance

![Four samples returned by the current pipeline](../../temp/phase4_1_audit/retrieval_samples.jpg)

| Topic | Review of accepted asset | Provenance and query score |
| --- | --- | --- |
| Cloud Computing | A cloud above three monitors. The required physical server rack is absent. | 0.2830. [geralt on Pixabay](https://pixabay.com/photos/cloud-monitor-cloud-computing-2570253/) |
| Photosynthesis | A sharp leaf-vein macro. Useful context for a leaf scene. Chloroplasts are absent at this scale. | 0.3039. [makamuki0 on Pixabay](https://pixabay.com/photos/leaf-plant-vein-environment-3322452/) |
| Four-Stroke Engine | Exterior of a moped engine. The source tags identify a two-stroke machine, and the piston and cutaway are absent. | 0.2818. [2427999 on Pixabay](https://pixabay.com/photos/zundapp-moped-engine-2-stroke-2788205/) |
| Gradient Descent | Inclined-plane force vectors. The requested loss curve and optimization trajectory are absent. | 0.2636. [Bozhin Karaivanov on Unsplash](https://unsplash.com/photos/diagram-of-forces-on-an-inclined-plane-FRtbTWtHz0g) |

Educational acceptance requires the exact subject, correct variant and any requested feature visible at slide scale. The leaf still scored 0.2964 for “chloroplast,” and the force diagram scored 0.2442 for the loss feature. Both exceed the existing 0.20 feature gate. The cache faithfully replays those decisions. This sample does not support a universal replacement threshold.

## Bottlenecks

- **Scene terms lose to topic terms.** `build_query` fills up to three of five slots with topic words before considering the scene goal. The engine query dropped “cutaway,” and the Cloud query dropped “rack.” `refine_query` passes focus as narration, which `build_query` usually ignores when goal or topic terms exist. A generic photo suffix then becomes the main change. Preserve terms such as “cutaway” or “micrograph” when those terms carry educational intent.
- **Serial candidate pacing dominates cold work.** `HttpProvider.get` holds one global lock through pacing sleep and response headers even for independent quota buckets. Each download on the same CDN host is also paced. Current timeouts are 3.05 s connect and 12 s per read, with cooldown and bounded retries. There is no wall-clock budget for the full scene. A smaller qualified candidate batch can reduce work under the existing policy.
- **Candidate files have limited reuse.** The historical image cache held 1,046 metadata records covering 717 exact asset URLs. Ninety-nine URLs appeared under multiple queries. Accepted and candidate records both contribute to those counts, so they do not represent confirmed duplicate requests. `_download` starts the GET before computing the candidate cache path. Retries and other scenes can download a URL again. Retain per-scene feature checks when reusing bytes.
- **CLIP runs the same image tower repeatedly.** On the same 12 cached Cloud images and the exact query, topic and feature prompts, the existing CPU path took 4.853, 3.073 and 3.575 s. With one image feature pass the times were 1.210, 1.141 and 1.118 s. Three alternating pairs produced a maximum score delta of 1.2 × 10⁻⁷. Model initialization from the local checkpoint was 6.016 s in this fresh replay process. Torch and Transformers import savings from further deferral remain unmeasured.
- **Metadata and technical checks cover different failure modes.** Keep the existing host, license, byte, size and provenance gates. Improve candidate ordering using subject, variant, requested form and meaningful provider dimensions. Decoder validation and contrast guard technical quality. Human inspection is needed to calibrate exact educational match. Remove the duplicate `refine_next = True` assignment when editing the loop.

## Provider comparison

| Option | Result and recommendation |
| --- | --- |
| Pixabay | Returned all three eligible selections. Its existing adapter forces photos, which limits cutaways and diagrams. Retain for concrete photo queries and evaluate supported type and size filters. Pixabay requires 24-hour request caching and bars systematic mass downloads. Accepted image caching alone does not cache misses or refinements. Preserve source credit and local storage for used assets. [Pixabay API](https://pixabay.com/api/docs/) |
| Wikimedia Commons | The current adapter requests bitmap and license metadata. The diagnostic reached Commons and selected none of its results. Commons remains a candidate for clearly diagram-like scenes after matched testing. Check each file’s attribution and license version, including share-alike where applicable. [Commons reuse guidance](https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia) |
| Pexels | Existing configurable photo fallback. Outside the tested default sequence. Requires a configured key and applicable attribution, quota and content checks. [Pexels API](https://www.pexels.com/api/documentation/) · [Pexels license](https://www.pexels.com/license/) |
| Unsplash | The diagnostic accepted an unsuitable result after the earlier providers. Keep as a conditional photo fallback subject to confirming the API usage requirements for local video composites. The adapter tracks downloads on acceptance. Review attribution and hotlink handling for any change to result display. [Unsplash API guidelines](https://help.unsplash.com/en/articles/2511245-unsplash-api-guidelines) |
| DDGS | PyPI listed **9.16.1**, MIT, Python **≥3.10**, released October 23, 2026. A temporary install imported on Windows/Python 3.10. The project environment has older `duckduckgo_search` 8.1.1 and no current `ddgs`. One bounded DuckDuckGo image request with the public-license filter failed with `DDGSException` in **0.53 s**. Relevance benefit remains unmeasured. Search filters are discovery hints and need verification at each source. Adoption would add direct source and usage-policy checks to the current allowlists. [DDGS on PyPI](https://pypi.org/project/ddgs/) · [DDGS documentation](https://github.com/deedy5/ddgs) · [DuckDuckGo acceptable use](https://duckduckgo.com/acceptable-use) |
| Scrapling | Local **0.4.15** imported. PyPI listed **0.5.3**, BSD 3-Clause, Python **≥3.10**, released December 6, 2026. It can extract from static HTML. A known Commons file-page probe returned **403 in 0.478 s**, so extraction and relevance benefits remain unmeasured. The APIs already return structured metadata and direct links. Page extraction would add a fetch and source-specific parsing. The checkpoint identifier `scrapling_images` is historical. Keep the API path. [Scrapling on PyPI](https://pypi.org/project/scrapling/) · [Scrapling documentation](https://github.com/D4Vinci/Scrapling) |

## Phase 4.2 implementation plan

Implement CLIP parity first, then test subject-first queries and a smaller deduplicated batch. Preserve scene routing, accepted-cache validation, the bounded image worker and the static fallback contract. Keep provider order until matched evidence justifies changing it. LOC estimates exclude tests.

| Complexity and change | Exact files and reuse | LOC, dependencies and expected effect | Risks, requirements and model |
| --- | --- | --- | --- |
| **Easy · Subject-first query and refinement** | `backend/functions/image/image_providers.py`. Update `build_query` and `refine_query` with `_clean_keywords` and `_normalize_features`. Keep the object, essential qualifier and useful media form before adding topic terms. Consolidate duplicated token handling where behavior permits. Remove the duplicate retry assignment in `find`. | +5–20 net lines, no dependencies. Better first results and fewer retries are estimates. | Test scene-to-query binding, empty goals, localized terms, short queries, distinct retries and qualified object forms. GPT-6.2 Sol, medium. |
| **Easy · Deduplicate and prefilter** | `backend/functions/image/image_providers.py` and new `backend/tests/test_image_providers.py`. Reuse `Candidate`, `find` and `_download`. Deduplicate within a lookup across refinements by stable provider/asset identity before fetching. Prefer adequate dimensions and specific metadata, with a bounded path for sparse tags. Keep existing decoder validation. | +15–35 lines, no dependencies. Each avoided serial fetch in the measured CDN bucket could save roughly one second. Actual savings and recall are unmeasured. | Test repeated URLs, distinct renditions, low-resolution assets, sparse metadata, explicit wrong variants and transient retries. GPT-6.2 Sol, medium. |
| **Medium · Consolidate CLIP scoring** | `backend/functions/image/semantic_visual_matcher.py`, `backend/functions/image/image_providers.py`, `backend/tests/test_semantic_visual_matcher.py`. Share decode, image encoding and cosine scoring between `rank_images` and `score_visual_features`. Use the shared matrix in `find`. Preserve caller signatures and injected test evaluators. | +0–25 net lines, no dependencies. Measured isolated median **3.575 → 1.141 s**. | Test score and ordering parity, prompt padding, near-threshold decisions, corrupt paths and CPU-only inference. GPT-6.2 Sol, high. |
| **Medium · Candidate and provider-response reuse** | `backend/functions/image/image_providers.py` and `backend/tests/test_image_providers.py`. Reuse `_cache_paths`, `_cached` verification patterns and `atomic_output`. Look up provider-scoped asset bytes before GET, maintain query-aware accepted records and cache Pixabay responses by request parameters for the documented window. Version policy-sensitive keys where semantics change. | +25–60 lines, no dependencies. Avoidable repeats are visible in the cache inventory. Cross-query hit rate remains unmeasured. | Test backwards-compatible reads, independent constraints on one asset, cache corruption, file races, result TTL, empty responses and attribution. GPT-6.2 Sol, high. |
| **Medium · Time-bounded recovery** | `backend/functions/image/image_providers.py`, `backend/tests/test_image_providers.py` and `backend/functions/image/get_image_function.py` if failure reporting needs a field. Reuse `RetryableProviderError`, quota state and existing static fallback. Narrow lock scope to the specific bucket where safe, bound remaining scene work and close streamed responses on all return paths. | +15–45 lines, no dependencies. Estimated lower long-tail latency. The 52.208 s diagnostic indicates the scale of one long lookup. | A tight budget can hurt recall. Test quota isolation, retry-after, 403/429/5xx, delayed body reads, cancellations, tracking and deterministic fallback under a fake clock and transport. GPT-6.2 Astra, high. |
| **Medium, conditional · Defer imports** | `backend/functions/image/__init__.py`, `backend/functions/__init__.py`, `backend/tests/test_semantic_visual_matcher.py`. Profile first. Defer image ranking exports only if they drive startup. Keep compatibility exports and shared CPU weights. | +5–20 lines, no dependencies. Startup and memory benefits are unmeasured. | Verify fresh static, warm-hit and cold-miss paths and legacy import routes. GPT-6.2 Sol, high. |
| **High, defer · New discovery adapter** | If a permitted pilot demonstrates a gain, use `backend/functions/image/image_providers.py` and `backend/tests/test_image_providers.py` with `ImageProvider`, `Candidate` and existing provenance checks. A dependency change would go in `backend/requirements.txt` after validation. | Current recommendation is +0 lines and zero dependencies. A pilot adapter would likely be +50–100 lines plus source verification. No measured relevance or latency gain. | Verify upstream permission, individual asset license and attribution, bounded requests and safe redirects before an integration decision. GPT-6.2 Astra, high. |

Easy cleanup candidate after deployment and extras checks. Remove the legacy Scrapling declaration in `backend/requirements.txt` and stale `duckduckgo_search` freeze entry in `backend/requirements_current.txt` only after confirming no supported caller. Estimated −2 requirement lines and a smaller dependency footprint. Test a clean Windows install, the cloud CPU build and a static tutorial smoke. GPT-6.2 Sol, medium. Preserve the legacy stage key for checkpoint compatibility.

## Gemini acceptance criteria

1. Replay identical storyboard and narration inputs on all eight topics. Recover the missing production inputs if available and retain the labeled fixtures for defect regression. Score exact subject, correct variant, required feature visibility, readability and provenance in blinded review. Track false-positive routes separately.
2. On a larger matched control set require at least 90% exact-subject relevance among accepted eligible assets, no incorrect substitution on the four demonstrated misses, and no reduction in appropriate-image coverage. Record fallback in coverage and report successful delivery separately.
3. Run at least three alternating repeats for cold retrieval, warm accepted cache and warm model with local assets. Compare retrieval p50 and p95, per-stage timings, HTTP sends, candidate yield and peak memory. Target lower cold p50 and no p95 or memory regression. Warm accepted hits should make zero network calls and skip inference.
4. Run matched end-to-end tutorials and verify no material wall-time increase and zero additional production LLM calls. Exercise CPU-only deployment, Indian Edge TTS, Wav2Lip, static presenters, scene identity and final media. Keep `SEMANTIC_ANIMATION_ENABLED=false`.
5. Inject 403, 429, timeout, 5xx, repeated URL, bad license/metadata, corrupt cache and redirects. Verify bounded completion, provenance preservation and complete Pillow fallback. Respect provider limits when repeating live checks.

## Reproduction and limitations

The following development scripts use the existing virtual environment. The first two make bounded live provider requests with an isolated cache. The third uses the Cloud candidates from the cache printed by the second.

```powershell
$phasePython = "backend/.venv/Scripts/python.exe"
& $phasePython temp/phase4_1_audit/phase41audit.py
& $phasePython temp/phase4_1_audit/phase41physical.py
& $phasePython temp/phase4_1_audit/phase41clip.py "<OUT>/cache"
```

[Raw retrieval rows and source metadata](../../temp/phase4_1_audit/baseline_measurements.json). Four topics have saved production-format storyboard queries. Cloud Computing, Photosynthesis and Four-Stroke Engine use labeled physical fixtures. Database Transactions uses saved educational narration and timeline for eligibility review. Alternative providers yielded no matched relevance comparison. This audit has no matched end-to-end, empty-model-disk or failure-distribution benchmark. Phase 4.2 is a plan.
