# Phase 7.5 | Bounded semantic slide integration

Core implementation and offline developer checks complete on `wave2lip-integration`. The local and origin tracking refs were both `ec9d448c1fb961bbc175b1f7d9d8e2bd801ca4a9`. No commit, push or rollout. Keep **SEMANTIC_SLIDES_ENABLED=false** and **SEMANTIC_ANIMATION_ENABLED=false**. Independent production acceptance and timing remain open.

## Production changes

All paths below are relative to `backend/functions/`.

| File | Functions and responsibility |
|---|---|
| visual/visual_routing.py | `semantic_slides_enabled` uses existing environment parsing. No change to image eligibility or animation routing. |
| image/generate_queries_function.py | `generate_storyboard_slide_specs` and nested `normalize` add conditional guidance, validate the optional field per scene and derive literal card labels for supplied grids with empty nodes. |
| pipeline/create_audio_image_function.py | `create_audio_image` forwards optional data into the existing image worker. Same concurrency and TTS calls. |
| image/semantic_visual.py | `validated_visual`, existing `_valid`, `baseline_labels`, `_structure`, extracted `draw_structure`, `icon_registry`, `icon_mask`. Separate small/large registries, 48 mask entries, reject empty masks. |
| image/advanced_semantic_visual.py | `_content` reads large registry. `compose_panel` builds a transparent rounded tile with theme outline, preserving outside corners. |
| image/get_image_function.py | `get_image` validates before writing visual_manifest.json. `SlideCanvasRenderer.render_slide` and `_semantic_panel` select the approved branch in the existing zones. |
| visual/visual_renderer.py | `_slide_render_data`, `_render_scene_concept_slide`, `render_all_visual_scenes` preserve validated input precedence, recheck matching manifest data and carry metadata into the artifact spec and cache identity. |
| visual/visual_artifacts.py | `visual_scene_fingerprint` and `visual_cache_key` separate modes. Enabled video keys also include the validated spec alongside existing audio/image hashes. |
| pipeline/cache_utils.py | `topic_cache_filename` and `find_cached_video` namespace enabled final MP4 hashes and disable legacy fuzzy hits in that mode. Existing publication and serving use the same helper. |

Production delta relative to the incoming workspace **+126 / -16, net +110**. Seven tracked files +83/-5, two previously untracked prototype modules +43/-11 against local snapshots in `temp/phase7_5/before/`. Against the Git checkpoint those two modules are whole files (251 and 196 lines). New `backend/tools/test_phase7_5_semantic_slides.py` adds 197 test lines. Documentation changes are this report and PROJECT_STATE.md. Keep the existing untracked helper modules, prototype fixture tools and `backend/assets/semantic_icons_large/` with MIT license and sources.json when packaging. No new dependencies, model calls, services, runtime SVG, GPU, research stages or media pipeline edits.

## Contract and fallback

The existing single batch prompt is unchanged when disabled. Enabled guidance prioritizes required copy. Both existing provider ceilings remain **2400 completion tokens**. No repair pass. A 1024-byte scene cap does not guarantee a whole batch fits. An invalid optional field is discarded locally. Malformed or incomplete required output retains existing provider fallback and deterministic slide behavior. Live token usage and truncation frequency were not measured.

- `semantic_visual` version 1 under `concept_cards` accepts `array` with 2-8 string items or `matrix` with rectangular 2-4 by 2-4 string rows and optional matching row_labels and column_labels. Labels are 1-32 safe characters. Up to two unique focus indices or [row,column] pairs, integer and zero-based. Use quoted signed/decimal values. The serialized UTF-8 limit is 1024 bytes. Independent nodes must match the lossless fallback labels or the enhancement is declined.
- Version 3 accepts `process` on flowchart or `concept` on concept_map. Exact fields version, kind, roles. One role per supplied node, 2-5 in renderer, 3-5 under existing planner diagram minimum. Five enumerated roles fit well below 1024 bytes by construction. Vocabulary is data_store, compute, client, network, document, table, process, time, measure, experiment, energy, decision. Use decision only for a supplied choice. No inferred branch or outcome. Validation checks structural agreement, not truth of a planner role assignment.
- Both skip INTRO_OVERVIEW, SUMMARY_CONCLUSION and BENEFITS_COMPARISON. Existing comparison and relationship panels remain stable. No graph, decorative overlays, bare box/circle or new animation path is selectable. Historical offline experiment branches remain isolated behind the production allowlist.
- Grid cells are measured before drawing. Competing media, rows or equations keep the stable layout. Process and concept tiles reuse _grid, _connector, fit_label, load_slide_fonts, existing themes and 64/80/96 px Tabler masks. Only a complete tile is pasted, radius 14 and outline (51,65,85). Missing assets, unfit labels, narrow concepts and narrow flows above three nodes retain the stable diagram. No baseline panel is painted underneath success. Supporting content stays in existing zones.
- Disabled mode retains legacy filenames, scene hashes and media keys. Matching prepared slides require the existing path and file hash plus matching metadata. A flag change invalidates prepared provenance. For a full mode comparison use fresh runs rather than resuming a later checkpoint that skips slide planning. No checkpoint format change.

## Offline evidence

**67 passed in 18.23 s**, no external socket audit events. 23 Phase 7.5 checks, 14 renderer checks, 29 existing cache checks and one animation fallback check. [Raw log](../../temp/phase7_5/focused.txt). CPU only, external sockets guarded. Mock provider and speech counters confirmed one batch call per invocation and one synthesis per scene. The artifact test uses real Pillow, manifest writes and cache lookup with stub encoding and probing. It observed a hit on replay and a miss after changing only focus. No actual tutorial or live requests.

All 17 previous cases reproduced the saved stable JPEGs with the flag absent. Four structural JPEGs matched Phase 7.2 exactly. Tests checked stable missing/invalid role fallback, unknown types/keys, oversized Unicode, narrow fallback, conflicting nodes, mixed media, unchanged support and presenter area including margin. Phase 7.4's `test_phase74_unseen_qa.py` was unavailable in the workspace. Report-derived cases cover narrow flow/concept, long labels, excluded comparison, labelled 4x4 and malformed inputs. These are not the original unseen run.

[Contact sheet](../../temp/phase7_5/sheet.jpg) and 1280x720 production-renderer JPEGs under `temp/phase7_5/` (local artifacts). Inspection showed signed values, highlighted zero, readable process direction, complete reference slots and the unchanged presenter reserve. The Power Query fixture first verified missing-role fallback, then supplied both processing roles explicitly. The original irrigation box fell back. A separate fully specified monitoring hub exercised the concept branch.

[02_cloud](../../temp/phase7_5/02_cloud.jpg) · [04_power_query](../../temp/phase7_5/04_power_query.jpg) · [05_binary_search](../../temp/phase7_5/05_binary_search.jpg) · [06_array_operations](../../temp/phase7_5/06_array_operations.jpg) · [07_matrix](../../temp/phase7_5/07_matrix.jpg) · [08_science](../../temp/phase7_5/08_science.jpg) · [09_business](../../temp/phase7_5/09_business.jpg) · [10_dense](../../temp/phase7_5/10_dense.jpg) · [11_reference](../../temp/phase7_5/11_reference.jpg) · [13_reference_photo](../../temp/phase7_5/13_reference_photo.jpg) · [14_rectangular_matrix](../../temp/phase7_5/14_rectangular_matrix.jpg) · [17_unseen_process](../../temp/phase7_5/17_unseen_process.jpg) · [hub](../../temp/phase7_5/hub.jpg) · [u5_matrix](../../temp/phase7_5/u5_matrix.jpg)

## Reproduction and handover

Run from the repository root in PowerShell with the existing environment and offline guard.

```powershell
$env:PYTHONPATH="backend;backend/tools"
$env:CPU_ONLY="true"
$env:CUDA_VISIBLE_DEVICES="-1"
$env:SEMANTIC_ANIMATION_ENABLED="false"
$env:IMAGE_SEARCH_ENABLED="false"
$env:SEMANTIC_SLIDES_ENABLED="false"
$env:PYTHONUTF8="1"
$env:PHASE75_SAMPLES="temp/phase7_5"
backend/.venv/Scripts/python.exe temp/phase5_5/offline_pytest.py backend/tools/test_phase7_5_semantic_slides.py backend/tools/test_phase5_2_slides.py backend/tools/test_cache_publication_hotfix.py backend/tools/test_semantic_animation_stabilization.py::SemanticAnimationStabilizationTests::test_visual_pipeline_falls_back_to_static_when_animation_fails -q --tb=short
```

Graphify matched all nine incoming production mtimes. Targeted planner, compose, cache and renderer queries were checked against source. After changes `backend/.venv/Scripts/graphify.exe update . --no-cluster` rebuilt 1,867 nodes and 4,258 edges. `check-update .` returned 0, all ten changed Python files matched manifest mtimes and `explain validated_visual` identified planning, primary rendering, fallback and tests. Existing skill 0.17.1 versus package 0.9.53 warning remains. No upgrades or LLM labeling. Git diff whitespace check passed.

1. **Sol** should replay the original Gemini challenge inputs when available and exercise both modes through the full worker. Compare identical storyboards, audio, references, presenter, CPU, FFmpeg and cache state. Separate planner tokens and latency, renderer, retrieval, composition, memory and end-to-end wall time. Check long batches against 2400 tokens and count actual fallback requests. Do not infer parity from offline fixtures.
2. **Luna** should run the broad guarded suite against the historical baseline, test toggles and checkpoint resumes including missing assets and changed focus, then inspect dense 4x4 labels, mixed media, presenter composites, role fidelity and unsupported layouts. Distinguish educational correctness from syntactic validity and fallback from successful enhancement.
3. Keep the feature off until independent review. No broad regression, matched end-to-end timing or default-on acceptance was performed here.
