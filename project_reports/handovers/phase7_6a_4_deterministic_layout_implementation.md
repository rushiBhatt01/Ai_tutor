/# Phase 7.6A.4 — Deterministic semantic layouts

**Core implementation and offline smoke complete.** Hand off to Luna for verification. Keep SEMANTIC_SLIDES_ENABLED and SEMANTIC_ANIMATION_ENABLED false by default. No acceptance or rollout.

## Change boundary

On wave2lip-integration, the only production edit was [generate_queries_function.py](../../backend/functions/image/generate_queries_function.py). **+48 / −26, net +22** against the A.2 working copy saved at `temp/phase7_6a_4/planner_before.py.txt` (SHA-256 BD104A892BDF22E5476E6668BBCC7D61AC034BF0FFE5DE1637E293FD2277C90C). No dependencies, stages, calls, retries or cache changes. Documentation includes this handover and PROJECT_STATE.md. Local smoke inputs and graph log are under `temp/phase7_6a_4/`.

- `_semantic_response_format` removes independent slide layout selection. The closed, required visual union retains five enumerated kinds. Only none accepts an optional layout_type from the existing sorted SLIDE_LAYOUTS.
- `generate_storyboard_slide_specs` separates enabled guidance and the three-bullet example from the unchanged disabled text. Distinguishes document/client, table/data_store and decision/process. Both Cerebras and existing Gemini fallback use the same enabled budget of **3000**, disabled **2400**. GPT OSS 120B retains low effort and strict decoding when enabled. No other stages changed.
- Nested `normalize` resolves the new selection before required layout checks. `_explicit_semantic_visual` checks the resolved card layout for grids. Existing `_planner_semantic_visual`, `validated_visual` and `baseline_labels` remain authoritative for role alignment, dimensions, focus, exclusions and stable labels.

## Wire contract

Previously the scene required both `"layout_type":"concept_cards"` and `"visual":{"kind":"array","items":["-1","0"]}`. Now the same visual alone selects concept_cards. Scene ID, title and bullets stay required. Supporting diagram_nodes, table_rows and equation remain available.

| New visual | Resolved stable layout |
|---|---|
| array or matrix | concept_cards with ordered string values, supplied axes and focus |
| process | flowchart using explicit ordered nodes |
| concept | concept_map using the supplied center first and related nodes next |
| none | concept_cards for prose, or a stable hint such as `{"kind":"none","layout_type":"cycle"}` |

No relationships are inferred from a node list alone. Explicit stable hints take priority. Otherwise conflicting table or formula content selects comparison_table or equation before optional enhancement. Existing ID coverage, bullet minima, diagram minima, table and equation checks remain. Invalid optional metadata cannot manufacture missing required copy. Legacy top-level layouts retain precedence, including existing compatibility checks for compact roles, explicit process_steps and versioned payloads. No cached rows are migrated. Renderer, media handling, routing, manifests and checkpoints are unchanged.

## Smoke evidence

Socket-guarded, mocked provider smoke exited 0. Verified strict schema shape, all four semantic mappings, summary exclusion, bare none and five stable hints, signed/zero/decimal values, both axes and focus, legacy compact roles, and both providers' budgets. Disabled Cerebras arguments including prompt and normalized output matched the snapshot exactly. Gemini received the same prompt as primary and the disabled limit. Five expected deterministic rejections covered the historical Matrix row with two bullets in both formats, a one-node concept, absent equation and absent comparison rows. No live requests or broad runs.

Graphify check-update returned 0 before edits. Targeted planner, Cerebras and semantic validator queries were checked against source. After `backend/.venv/Scripts/graphify.exe update . --no-cluster`, the graph had 1959 nodes and 4501 edges. Final check-update returned 0 and the planner manifest timestamp equaled source. Existing CLI/skill mismatch warning remains.

## Limits and next verification

Removing layout_type saves roughly 6–10 completion tokens per enhanced slide, with little saving for hinted none. The stable enum adds prompt tokens while shorter guidance removes some. The cap increases by 600 (25%) only when enabled. Actual usage, latency and strict-provider acceptance are unmeasured. A correct enum cannot establish factual roles or recover omitted axes. No generation-time claim.

**Luna Medium, offline first.** From the repository root, update the obsolete enabled 2400 assertions only in test_phase7_5_semantic_slides.py (enabled 3000), test_phase7_6a_1_planner.py and test_phase7_6a_2_planner.py (3000 if enabled else 2400). Those existing tests were deliberately left unchanged in this planner-only patch. Keep disabled assertions and add explicit fallback budget coverage. Copy A.2 replay.py to the A.4 temp folder, change OUT to that folder, and append `Path("temp/phase7_6a_2/live.json")` to the input tuple. Preserve the snapshot and all historical outputs. Check all 26 old completions separately from new-wire tests.

```powershell
$env:PYTHONPATH='backend'
$env:PYTHONUTF8='1'
$py='backend/.venv/Scripts/python.exe'
& $py temp/phase7_6a_4/smoke.py
& $py temp/phase7_6a_4/replay.py
& $py temp/phase5_5/offline_pytest.py backend/tools/test_phase7_5_semantic_slides.py backend/tools/test_phase5_2_slides.py backend/tools/test_cache_publication_hotfix.py backend/tools/test_semantic_animation_stabilization.py::SemanticAnimationStabilizationTests::test_visual_pipeline_falls_back_to_static_when_animation_fails backend/tools/test_phase7_6a_1_planner.py backend/tools/test_phase7_6a_2_planner.py -q --tb=short
```

**Luna High, only after offline success and authorization.** Copy A.2 live_probe.py into A.4, redirect OUT there, and replace the hardcoded Gemini budget telemetry with the actual outgoing generationConfig.maxOutputTokens. Retain the existing stage variable and matched A.1 inputs. Run once per stage in the same shell.

```powershell
$env:PHASE76A2_STAGE='first'
& $py temp/phase7_6a_4/live_probe.py
# Only after Binary primary schema acceptance
$env:PHASE76A2_STAGE='rest'
& $py temp/phase7_6a_4/live_probe.py
# Only after every short gate below passes
$env:PHASE76A2_STAGE='extension'
& $py temp/phase7_6a_4/live_probe.py
```

Record requests, prompt/completion/reasoning usage, finish reasons, truncations per completion, fallbacks per batch and latency against A.2. Separate primary and final results. Require 90% valid emissions including excluded-scene errors, 4/4 actual eligible enhancements, accurate roles/values/axes, no new required failures and no guidance-induced extra fallback. Inspect actual slides. Stop on failure. Only then test unseen and 12-scene inputs with matched disabled controls. End-to-end parity and independent acceptance remain pending.
