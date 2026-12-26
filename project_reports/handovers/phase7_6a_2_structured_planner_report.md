    # Phase 7.6A.2 | Structured semantic planner

**Verdict — partial.** Cerebras accepted the strict schema and all four eligible slides rendered an enhancement after existing fallbacks. Metadata validity was **4/5 (80%)**, below the 90% gate. Binary Search and Matrix Operations both required fallback, and Power Query used a misleading client icon for CSV import. Hold Phase 7.6B and independent acceptance. Keep both semantic flags default-off.

## Provider capability and implementation

Cerebras Python SDK 1.91.0 exposes `response_format.json_schema.strict` and `reasoning_effort`. Cerebras documents strict decoding for GPT OSS 120B with required properties, enums, null types, nested `anyOf` and an object root closed with `additionalProperties: false`. Conditional keywords (`if`, `then`, `else`), `oneOf`, OpenAPI `nullable` and array length keywords are outside its supported strict subset. The live pilot confirmed acceptance of the exact schema sent. Null unions and other unused keywords were checked against documentation and SDK types only. [Structured output documentation](https://inference-docs.cerebras.ai/capabilities/structured-outputs) · [Model documentation](https://inference-docs.cerebras.ai/models/openai-oss)

Each enabled GPT OSS 120B scene now has a required `visual` object. Nested `anyOf` branches discriminate `none`, `array`, `matrix`, `process` and `concept` via single-value enums. None carries only its kind. Array and matrix carry explicit values and optional labels/highlights. Process and concept use ordered enum-valued icon_roles. The schema closes each object and requires scene ID, title, bullets and layout. It leaves layout as a string and does not constrain it against the visual branch. Existing local validation enforces layout compatibility, counts, rectangularity, focus bounds and field consistency. This is the limit exposed by the observed responses.

Grids keep one authoritative payload and generate stable text labels deterministically. The system never extracts missing cells or values from bullet prose. A declared `process` may convert `process_steps` to `flowchart` only with a valid sequence and one valid role per existing node, and without comparison or equation content. Bullet and node text stay intact. The production adapter emits only the established versioned metadata. Legacy semantic_visual and compact icon_roles still work. The feature-disabled prompt and provider parameters were compared exactly in replay. The opt-in request keeps low reasoning and a 2400-token completion cap. The existing fallback route handled unusable responses. No same-provider schema downgrade, repair request, renderer change or runtime dependency was added.

## Offline verification

**90 tests passed in 16.01 s**, including the existing 80 and ten targeted cases. No external socket audit events. The old manifest test initially asserted the legacy prompt field name. Its assertion now checks the new wire field while retaining the old mock payload and full manifest checks. All 20 saved completions from 7.6A and 7.6A.1 reproduced the same normalization, required content and legacy metadata. Replay also verified exact disabled prompt parity, and the focused suite covered unsupported-schema fallback, explicit none, layout compatibility, grid values, manifest and cache identities. [Final test log](../../temp/phase7_6a_2/focused.txt) · [Replay script](../../temp/phase7_6a_2/replay.py) · [Replay results](../../temp/phase7_6a_2/offline_replay.json)

## Matched live pilot

One Binary Search request verified strict-schema acceptance before the remaining three topics ran. All batches reused the exact storyboards and production categories from 7.6A.1. All six completion responses were HTTP 200 and finished normally. Four Cerebras requests used the strict schema and low effort. Two existing Gemini fallbacks used JSON mode. Four batches generated 12 full-resolution slides, one clearly eligible scene per batch. No video or extra pilot rounds.

| Topic | 7.6A.1 s | 7.6A.2 s | Cerebras prompt / completion / reasoning | Fallback prompt / output | Final visual choices in order | Valid / emitted |
|---|---:|---:|---|---|---|---:|
| Binary Search | 1.174 | 4.025 | 1786 / 552 / 355 | 1016 / 379 | none, array, none | 1/1 |
| Matrix Operations | 1.188 | 4.025 | 1813 / 420 / 228 | 1034 / 425 | none, matrix, matrix | 1/2 |
| Power Query | 1.166 | 1.379 | 1739 / 542 / 360 | — | none, process, none | 1/1 |
| Cloud Computing | 1.173 | 1.304 | 1756 / 599 / 428 | — | none, process, none | 1/1 |

- **Schema acceptance 4/4, primary required normalization 2/4, final normalization 4/4.** Binary Search's primary output used one-node concept maps in two scenes. The Matrix primary output chose `layout_type: matrix` and returned two key-concept bullets. Both failed the existing required checks. Gemini recovered both. Required-content regression and observed provider-call/latency regressions therefore remain open.
- **Final emission 4/4 eligible, validity 4/5 final non-none selections (80%), enhancement 4/4 eligible (100%).** The fifth emission was Matrix Operations' summary, which correctly fell back. Across all six returned responses, including the rejected Matrix primary response, four of six non-none selections reached rendering. Counting first-provider results alone gives 2/4 eligible enhancements and zero first-provider structural grid renders. Final metadata manifested in exactly the four rendered enhanced slides.
- **Observed completion calls grew from four to six** through existing fallback. Total provider HTTP calls grew from 12 to 14 including eight ancillary GETs in each run. Median planner wall time grew from 1.174 s to 2.702 s. All four schema requests used more prompt tokens than their prior paired calls (+706, +706, +706 and +706 by topic). Each completion stayed below 2400 tokens. No truncation, quota failure or added repair path occurred.
- The Binary Search array preserved negatives, zero, order and midpoint highlight. The matrix rendered the exact six values including `-0.5`; the supplied row and column labels remained in supporting bullets but did not appear on the grid axes. The Power Query process preserved the four stated steps. Its client/computer icon for a CSV import implies an entity not specified in the lesson and should be corrected before acceptance. The Cloud flow showed four supplied entities with corresponding roles and no extra branches.

[Raw live responses and telemetry](../../temp/phase7_6a_2/live.json) · [Staged live probe](../../temp/phase7_6a_2/live_probe.py) · [Visual comparison](../../temp/phase7_6a_2/contact.jpg)

Full-resolution evidence: [Binary Search](../../temp/phase7_6a_2/pilot/00/images/seg_1.jpg) · [Matrix Operations](../../temp/phase7_6a_2/pilot/01/images/seg_1.jpg) · [Power Query](../../temp/phase7_6a_2/pilot/02/images/seg_1.jpg) · [Cloud Computing](../../temp/phase7_6a_2/pilot/03/images/seg_1.jpg).

## Files, Graphify and Phase 7.6B decision

- `backend/functions/image/generate_queries_function.py` adds a strict response format and a normalizer for explicit choices. **+67/-13 production lines, net +54**, relative to 7.6A.1.
- `backend/tools/test_phase7_6a_2_planner.py` adds 79 test lines. `backend/tools/test_phase7_5_semantic_slides.py` updates one prompt assertion. Saved local evidence lives under `temp/phase7_6a_2/`. Zero dependency changes.
- Graphify checked `wave2lip-integration` and traced planner, provider configuration and validation before edits. The AST-only refresh rebuilt 1,938 nodes and 4,458 edges. `check-update .` returned 0. CLI 0.9.53 / skill 0.17.1 mismatch remains. No upgrade or LLM labeling.
- The deterministic adapter solves the exact simple-process layout mismatch when role and node data are supplied. It cannot infer missing arrays, correct an unsupported requested role from arbitrary prose or supply missing matrix labels. A schema tying layouts to visual branches can be explored without relaxing validation, but it still cannot decide factual scene eligibility by itself. An upstream structured facts contract would require approval and was outside this phase.
- Stop here. The short pilot missed the metadata validity and primary required-content gates and added observed fallback calls. No unseen or 12-scene extension was run. Keep 7.6B pending until primary normalization, grid labels, role accuracy and request count pass on matched short batches.

## Reproduce offline

From the repository root in PowerShell:

```powershell
$env:PYTHONPATH="backend;backend/tools"
$env:PYTHONUTF8="1"
$env:CPU_ONLY="true"
$env:CUDA_VISIBLE_DEVICES="-1"
$env:IMAGE_SEARCH_ENABLED="false"
$env:SEMANTIC_SLIDES_ENABLED="false"
$env:SEMANTIC_ANIMATION_ENABLED="false"
backend/.venv/Scripts/python.exe temp/phase7_6a_2/replay.py
backend/.venv/Scripts/python.exe temp/phase5_5/offline_pytest.py backend/tools/test_phase7_5_semantic_slides.py backend/tools/test_phase5_2_slides.py backend/tools/test_cache_publication_hotfix.py backend/tools/test_semantic_animation_stabilization.py::SemanticAnimationStabilizationTests::test_visual_pipeline_falls_back_to_static_when_animation_fails backend/tools/test_phase7_6a_1_planner.py backend/tools/test_phase7_6a_2_planner.py -q --tb=short
```
