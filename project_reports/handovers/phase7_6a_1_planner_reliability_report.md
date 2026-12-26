# Phase 7.6A.1 | Semantic planner reliability

**Verdict — partial stabilization.** The production slide planner generated and rendered its first verified live semantic flow in this pilot. Metadata validity and eligible-scene enhancement remained below the developer gates. Keep both feature flags default-off and hold acceptance-facing Phase 7.6B benchmarking until planner reliability improves.

## Confirmed causes

| Failure class | Phase 7.6A evidence | Revised pilot |
|---|---|---|
| Optional field omitted | 26/36 enabled scenes omitted metadata even when required slide copy mentioned the data | Two of four eligible scenes omitted metadata. Binary search and matrix facts remained in bullets |
| Incorrect JSON structure | Ten optional emissions failed validation. Gemini used nested role objects and unrecognized keys | Both emissions used a flat list of role IDs |
| Incompatible layout | Several emissions targeted concept cards, process steps, a comparison or a cycle | Power Query attached roles to process_steps. Its ordered stages stayed visible through the stable path |
| Unsuitable role assignment | Oxygen release labelled data_store and a queue labelled table in rejected historical proposals | Power Query proposed data_store for importing a CSV. This panel was rejected for its layout. The four Cloud Computing roles corresponded to the depicted objects |
| Missing structural values | The model supplied a comparison-shaped matrix with items instead of rows. Other samples put the exact values into bullets only | No array or matrix payload. Signed values, zero, decimals and supplied column labels were visible in stable cards |
| Required content failure | Three original batches failed required normalization despite parseable JSON. The saved replay identifies a short bullet list for Cloud and required equation-slide failures for Gradient Descent | All five short batches passed required normalization, including the disabled control |
| Truncation | One short Cerebras response hit 2400 completion tokens, including 2140 reasoning tokens | All five completed with stop within the same cap |
| Provider availability | Cerebras returned one HTTP 429 in the original paired run | All five completion POSTs returned HTTP 200. No provider fallback |

The prior examples described optional metadata inside a separate versioned object. The model could satisfy the primary slide contract and omit that object entirely. It also adopted the base prompt's `process_steps` choice for short sequences while attaching semantic roles. Adding examples fixed neither behavior reliably. The revised pilot confirms both defects are still possible independently of token exhaustion.

## Selected contract and provider capabilities

- The existing planner accepts `"icon_roles":["client","network","compute"]` on flowchart or concept_map output, with three to five named diagram nodes and one role per node in the same order. The adapter converts it into the existing version 3 process or concept metadata. The existing closed vocabulary and layout/category validation apply. A wrapped role is accepted only when it has exactly `role` and `label`, with the label exactly matching the corresponding node. Extra keys, unknown roles, ambiguous id/type objects, missing or filtered nodes and incompatible layouts are rejected.
- Arrays and matrices keep the existing version 1 payload under `semantic_visual`. Arrays use string items and optional zero-based focus. Rectangular matrices use string rows and may include matching row/column labels and focus coordinates. The planner copies supplied values and labels. It derives stable fallback labels only from a valid payload. It never reconstructs numeric values from arbitrary bullet text. Invalid optional fields are dropped independently and valid required content survives.
- Enabled Cerebras calls use low reasoning effort for the configured GPT OSS 120B model via the existing client. The installed SDK types support reasoning effort and JSON Schema response formats. Cerebras documents low, medium and high effort for this model, with medium as default, and supports strict JSON Schema. The live probe verified HTTP acceptance and token usage for low effort. It did not send a strict-schema request. [Reasoning documentation](https://inference-docs.cerebras.ai/capabilities/reasoning) · [Structured output documentation](https://inference-docs.cerebras.ai/capabilities/structured-outputs) · [GPT OSS model documentation](https://inference-docs.cerebras.ai/models/openai-oss)
- A full strict schema was considered. It can constrain field types and permitted values, but optional fields can still be omitted, and a schema cannot verify educational role choice or narrated values. Forcing metadata on every scene would increase bad enhancements. This implementation retains JSON mode and one production completion invocation with the existing provider fallback. Low effort is limited to opt-in requests for the compatible model, and there are no repair requests or model migrations. The 2400-token cap, disabled prompt and disabled reasoning options are unchanged. The enabled prompt adds 88 characters compared with 7.6A. The wire format is smaller for a role list because it reuses the selected layout and omits redundant version, kind and node labels.

## Offline verification

**80 passed in 15.31 s** with zero external socket audit events. This includes all 67 existing tests and 13 additions for compact and legacy metadata, exact wrapped labels, malformed and conflicting fields, stable copy, grid values, layout compatibility, fallback and cache-key equality. The 15 saved responses replayed before the live pilot, including the truncated response and the legacy required-content failures. Before and after required slide data matched for every saved response. Disabled prompts and results matched exactly. Alias repair did not promote any historical payload with ambiguous or incorrect metadata. [Focused test log](../../temp/phase7_6a_1/focused.txt) · [Replay results](../../temp/phase7_6a_1/offline_replay.json) · [Replay script](../../temp/phase7_6a_1/replay.py)

## Live pilot

Four enabled 3-scene batches used production intro, key-concept and summary categories, with scene 1 designated eligible in each batch. The disabled Binary Search control used the identical storyboard and categories. The pilot made five Cerebras completion POSTs, with ten ancillary GETs. All finished normally with valid required JSON, zero repairs and zero provider or deterministic batch fallbacks. No unseen or maximum-size extension ran because the pilot missed both gates.

| Topic / mode | Planner s | Prompt / completion / reasoning tokens | Eligible | Emitted | Valid / rendered |
|---|---:|---:|---:|---:|---:|
| Binary Search on | 1.174 | 1080 / 348 / 127 | 1 | 0 | 0 |
| Matrix Operations on | 1.188 | 1107 / 508 / 288 | 1 | 0 | 0 |
| Power Query on | 1.166 | 1033 / 619 / 360 | 1 | 1 | 0 |
| Cloud Computing on | 1.173 | 1050 / 727 / 466 | 1 | 1 | 1 |
| Binary Search off | 1.222 | 837 / 1045 / 751 | — | 0 | 0 |

- **Emission 2/4 eligible (50%), validation 1/2 emitted (50%), actual enhancement 1/4 eligible (25%) and 1/12 enabled scenes overall.** The other 11 enabled scenes used stable slides, including the three eligible scenes with missing or rejected metadata. Required content normalized in 12/12 enabled and 3/3 control scenes.
- The successful panel rendered Client → Load Balancer → Worker → Storage with client, network, compute and data_store icons. The original role list and caption meanings match the supplied narration. Render success was verified by comparison with a stable render of the same normalized input, then visual inspection. The Power Query ordering and the exact array and matrix values were also inspected in the stable samples.
- Enabled planner median was **1.174 s** for these four calls. The single current matched control measured 1.222 s and used 243 fewer prompt tokens, 697 more completion tokens and 624 more reasoning tokens than its enabled pair. The previous same-category Power Query Cerebras call took 1.288 s and used 1055 completion tokens, including 769 reasoning. The revised enabled call took 1.166 s and used 619 completion tokens, including 360 reasoning. In the corresponding Matrix Operations run the prior Cerebras completion hit 2400 and fell back, while the new call stopped at 508 tokens. These individual calls do not establish E2E parity or long-batch guarantees.

[Raw response, timing and usage records](../../temp/phase7_6a_1/live.json) · [Live probe](../../temp/phase7_6a_1/live_probe.py) · [Contact sheet](../../temp/phase7_6a_1/contact.jpg)

Full-resolution samples from the actual planner output are available for [Cloud Computing semantic](../../temp/phase7_6a_1/pilot/03/images/seg_1.jpg), [Binary Search stable](../../temp/phase7_6a_1/pilot/00/images/seg_1.jpg), [Matrix Operations stable](../../temp/phase7_6a_1/pilot/01/images/seg_1.jpg), [Power Query stable](../../temp/phase7_6a_1/pilot/02/images/seg_1.jpg) and [Binary Search disabled](../../temp/phase7_6a_1/control/04/images/seg_1.jpg). The probe saved 15 full-resolution slides across five batches. It used the production Pillow adapter without any video generation.

## Changes, freshness and next step

- `backend/functions/image/generate_queries_function.py` adds the bounded planner adapter and conditional guidance/effort. **+40/-8 production lines, net +32.** Internal semantic specs, renderers, persistence and cache identities retain their existing format.
- `backend/tools/test_phase7_6a_1_planner.py` adds 92 test lines. This report, PROJECT_STATE.md and local evidence under `temp/phase7_6a_1/` complete the changes. Zero runtime dependencies.
- On `wave2lip-integration`, the existing Graphify index was checked before edits. The planner, provider helper, validator and renderer links were traced and cross-checked with the source. An AST-only refresh with `backend/.venv/Scripts/graphify.exe update . --no-cluster` rebuilt 1,911 nodes and 4,388 edges. `check-update .` exited 0. The installed CLI 0.9.53 and skill 0.17.1 mismatch warning persists. No labeling or upgrade.
- Before acceptance-oriented Phase 7.6B benchmarking, target the demonstrated eligibility ambiguity between flowchart and process_steps and the omission of grid values. A compact provider-native schema is a candidate if it can guide eligible scenes without requiring fabricated metadata. Reuse the same four short paired inputs and continue to unseen/12-scene cases only after the short pilot meets the gates. No data supports enabling the feature by default.

## Reproduction

From the repository root, use the existing venv and offline socket guard. The live probe is separate and consumes provider calls.

```powershell
$env:PYTHONPATH="backend;backend/tools"
$env:PYTHONUTF8="1"
$env:CPU_ONLY="true"
$env:CUDA_VISIBLE_DEVICES="-1"
$env:IMAGE_SEARCH_ENABLED="false"
$env:SEMANTIC_ANIMATION_ENABLED="false"
$env:SEMANTIC_SLIDES_ENABLED="false"
backend/.venv/Scripts/python.exe temp/phase7_6a_1/replay.py
backend/.venv/Scripts/python.exe temp/phase5_5/offline_pytest.py backend/tools/test_phase7_5_semantic_slides.py backend/tools/test_phase5_2_slides.py backend/tools/test_cache_publication_hotfix.py backend/tools/test_semantic_animation_stabilization.py::SemanticAnimationStabilizationTests::test_visual_pipeline_falls_back_to_static_when_animation_fails backend/tools/test_phase7_6a_1_planner.py -q --tb=short
```
