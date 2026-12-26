# Phase 7.6A.5 — Root cause and targeted recovery

**Targeted offline PASS.** On wave2lip-integration the five failing cases reproduced in 30.29 s with instrumentation. After correction, the requested ten passed in 18.94 s, five unrelated cases deselected, zero external socket events. The original A.4 normalization behavior is restored. Broader verification remains with Luna.

## Five tracebacks

[Full pytest tracebacks and locals](../../temp/phase7_6a_5/failures.txt) · [Runtime arguments and returns](../../temp/phase7_6a_5/trace.jsonl) · [Failing test snapshot](../../temp/phase7_6a_5/tests.before.txt). Lines below refer to the reproduction in backend/tools/test_phase7_6a_2_planner.py.

| Case | Exact failing expression and exception | Expected and observed |
|---|---|---|
| test_new_wire_layouts_and_renderer_panel[array-concept_cards-payload0] | L75 `assert result["semantic_visual"]["kind"] == kind` — `KeyError: 'semantic_visual'` | Expected array. Validator retained independent labels and dropped the conflicting array. |
| test_new_wire_layouts_and_renderer_panel[matrix-concept_cards-payload1] | L75 `assert result["semantic_visual"]["kind"] == kind` — `KeyError: 'semantic_visual'` | Expected matrix. Same conflict at grid validation. |
| test_new_wire_layouts_and_renderer_panel[process-flowchart-payload2] | L83 `assert rendered.size == (1280, 720)` — `AttributeError: 'str' object has no attribute 'size'` | Process panel succeeded. Renderer returned `slide.jpg`. |
| test_new_wire_layouts_and_renderer_panel[concept-concept_map-payload3] | L83 `assert rendered.size == (1280, 720)` — `AttributeError: 'str' object has no attribute 'size'` | Concept panel succeeded. Same return contract. |
| test_new_wire_none_hints_exclusions_and_bad_roles_keep_content | L92 `plan(monkeypatch, [make_row(visual={"kind": "process", "icon_roles": ROLES})], category=category)` — `TypeError: plan() got an unexpected keyword argument 'category'` | Stable cycle with A/B/C passed. The first exclusion failed at helper binding before the planner ran. |

## Runtime evidence and correction

The mocked provider returned JSON with a slides list. The four cases removed top-level layout_type. In generate_queries_function.py L199 the new format was recognized correctly. The nested normalize passed the resolved layout separately at L248. The attempted Sol patch copied it into the item too. _explicit_semantic_visual L95–115 already uses the separate argument for both grids and icons. The extra dictionary never addressed any failure. Removed only that copy (+1/−2 production lines against [Sol](../../temp/phase7_6a_5/sol.before.txt), zero net against A.4).

- The make_row helper supplied Client, Network, Worker to every case. Grid conversion produced version 1 and concept_cards correctly. In semantic_visual.py L67 those labels differ from baseline_labels L128, which returned `0: -1`, `1: 0`, `2: 2.5` or `Columns: X | Y`, `A: 0 | -2`, `B: 3.4 | 5`. validated_visual returned None to protect supplied content. Both original conflicts remain negative assertions. Valid grid fixtures omit unrelated nodes, verify exact payloads including focus [1] and [[1,1]], and verify derived labels.
- For process and concept, _planner_semantic_visual returned version 3 roles client/network/compute in node order. validated_visual accepted both at planning and drawing. compose_panel returned a tile each time. get_image_function.py L575–576 writes JPEG and returns save_path. The tests now open that file in an isolated pytest directory.
- The test helper in backend/tools/test_phase7_6a_1_planner.py L12 now passes optional categories through the existing production argument (+3/−2). The cases in backend/tools/test_phase7_6a_2_planner.py (+34/−10) check intro, summary and comparison exclusions with the new format and preserve nodes. Invalid roles retain bullets. No runtime dependency or provider changes.

## Verification and evidence

Real Pillow calls were wrapped for observation. Each grid called draw_structure once and each icon case called compose_panel once with the expected spec. Each decoded JPEG was 1280×720 and differed from the stable render. Pixel differences were zero within (960,430)–(1225,665). Each linked directory also contains stable.jpg.

[Array](../../temp/phase7_6a_5/run1/test_new_wire_layouts_and_rend0/array.jpg) · [Matrix](../../temp/phase7_6a_5/run1/test_new_wire_layouts_and_rend1/matrix.jpg) · [Process](../../temp/phase7_6a_5/run1/test_new_wire_layouts_and_rend2/process.jpg) · [Concept](../../temp/phase7_6a_5/run1/test_new_wire_layouts_and_rend3/concept.jpg) · [Targeted log](../../temp/phase7_6a_5/targeted.txt) · [Smoke](../../temp/phase7_6a_5/smoke.txt)

The guarded smoke confirmed both mocked provider budgets (3000 enabled, 2400 disabled), low effort, disabled parity and five expected rejections including insufficient Matrix bullets in both formats, a one-node concept, missing formula and missing comparison rows. The reproduction profiler ran only via stdin.

```powershell
$env:PYTHONPATH='backend'
$env:PYTHONUTF8='1'
$env:CPU_ONLY='true'
$env:SEMANTIC_SLIDES_ENABLED='false'
$env:SEMANTIC_ANIMATION_ENABLED='false'
backend/.venv/Scripts/python.exe temp/phase5_5/offline_pytest.py backend/tools/test_phase7_6a_2_planner.py -k "new_wire or explicit_grid or visual_mismatch" -v --tb=short
backend/.venv/Scripts/python.exe temp/phase7_6a_4/smoke.py
```

Graphify manifest timestamps exposed stale planner and test entries before review. Refreshed before tracing and after corrections with `graphify update . --no-cluster`. Final rebuild reported 1970 nodes and 4527 edges. check-update completed with the existing CLI/skill version warning. Manifest timestamps matched the planner, both test modules and both semantic helpers.

Luna should run the expanded guarded suite, add durable Gemini budget coverage, replay all 26 historical completions and finish cache/manifest checks. Live reliability and educational quality remain unmeasured here. Both switches remain default-off.
