# Phase 5.34C.4 visual improvement report

Branch `wave2lip-integration`. The four confirmed renderer defects were corrected. The 13 focused tests passed and all 17 deterministic fixtures met their assertions.

## Root causes and corrections

| Issue | Change | Evidence |
| --- | --- | --- |
| A comparison layout consumed the visual branch before the equation could draw | The existing fitted equation drawing now serves both the equation layout and comparison layouts. Formula and comparison share the upper band, with supporting bullets below when present. | [Before](../../temp/phase5_34C3/02_table_equation.jpg) · [After](../../temp/phase5_34C4/02_table_equation.jpg) |
| The bullet list retained exact repeats | Deduplicate display bullets in insertion order before applying the six-bullet cap. The native layout still suppresses exact bullet and table-detail duplicates. | [Before](../../temp/phase5_34C3/04_duplicates.jpg) · [After](../../temp/phase5_34C4/04_duplicates.jpg) |
| Code always left the reference in the narrow lower slot | Use the available left zone when code and reference coexist without diagram nodes, table rows or an equation. Use the upper portion if bullets need the bottom strip. Keep the lower reference slot when structured content occupies the left zone. | [Wide before](../../temp/phase5_34C3/09_code_wide.jpg) · [Wide after](../../temp/phase5_34C4/09_code_wide.jpg) · [Portrait before](../../temp/phase5_34C3/10_code_portrait.jpg) · [Portrait after](../../temp/phase5_34C4/10_code_portrait.jpg) · [Diagram, code and reference](../../temp/phase5_34C4/17_occupied_left_slot.jpg) |
| The text fitter emitted warnings from both the measuring probe and the draw | Cache the pure fit result, including its overflow flag. Measurement requests a silent fit. Actual rendering still logs each overflow. | The six-item overload fixture went from 12 warnings to six, with six visible ellipses. [Fixture](../../temp/phase5_34C4/06_overflow.jpg) |

Production delta measured against the incoming copies is **+39 / −16 lines, net +23**. `backend/functions/image/get_image_function.py` accounts for +29 / −12 and `backend/slide_utils.py` for +10 / −4. The change uses existing Pillow primitives and introduces zero dependencies, production requests or pipeline stages.

## Visual assessment

The Phase 5.34C.3 samples showed useful unused space beside the comparison and code panels. Their dense slides made some data rows look like additional bullets. Reviewing the installed Pillow containment implementation and the existing card and fitter helpers supported three small changes. The left visual now balances its paired right panel, a comparison formula has a clear label and its own fitted text, and mixed diagram/table slides distinguish the table header with the existing category accent. Diagram size and card layouts still follow the existing zones. The wide reference increased from **213×53 to 623×156**, and the portrait from **106×213 to 272×543**. Both retained all four source corner marks.

[Before-and-after sheet](../../temp/phase5_34C4/before_after.jpg) · [Educational examples sheet](../../temp/phase5_34C4/educational_examples.jpg)

I inspected the [water cycle](../../temp/phase5_34C4/13_water_cycle.jpg), [web request architecture](../../temp/phase5_34C4/14_web_architecture.jpg), [binary search](../../temp/phase5_34C4/15_binary_search.jpg) and [speed comparison](../../temp/phase5_34C4/16_motion_comparison.jpg). The samples showed readable labels, complete educational text and clear presenter areas. The cycle order and architecture relationships remain explicit. The binary search slide summarizes the process as a flow. The speed example keeps both cyclists' values beside the formula. The scripted inspection measures actual drawn content and footprint. It does not rate instructional quality across arbitrary topics.

## Animated overlay reachability

`create_audio_image_function.py` calls `get_image()`, which writes the run-level `visual_manifest.json`. The only assignment to `animated_media_path` in production is its initialization to `None`, so that writer emits `media_type="static"`. `route_scene()` resolves legacy `hybrid_gif` requests to `hybrid_image` or Pillow. `render_all_visual_scenes()` consumes static slides for those routes and writes its validated artifact manifest under `artifacts/`. The optional semantic route generates a separate scene MP4 and stays disabled for this phase.

`create_image_videos()` reads the run-level manifest and enters the FFmpeg overlay branch only when the record is animated and names an existing media file. The current producer cannot meet those conditions. The reported geometric intersection is therefore conditional on a legacy or externally supplied manifest. No FFmpeg composition or overlay change was needed for current production. Presenter coordinates and retrieval routing were unchanged.

## Verification and Graphify

- Syntax checks passed for both production modules and the fixture harness.
- The original focused suite passed **13/13** in 11.40 seconds, including the semantic-animation fallback.
- The harness reran the original 12 fixtures and five targeted variants, including the four educational examples. It checked full text except the deliberately irreducible labels, single-copy duplicate handling, equation retention, overflow warning count, the stacked layout, and true contain geometry with corner markers. All **17/17** images were 1280×720 with unchanged presenter-region pixels. Six reference pastes met the containment and corner checks.
- Graphify was current at the start. Targeted renderer and FFmpeg consumer queries were cross-checked with the producer, manifest writer and routing source. The post-edit code refresh succeeded with 4,894 nodes and 8,502 edges. Existing vendored extraction warnings were unrelated to these paths.

[Fixture harness](../../temp/phase5_34C4/verify.py) · [Recorded fixtures and draw evidence](../../temp/phase5_34C4/evidence.json)

```powershell
$env:PYTHONPATH='backend'
$env:SEMANTIC_ANIMATION_ENABLED='false'
$env:CUDA_VISIBLE_DEVICES='-1'
$py='backend/.venv/Scripts/python.exe'
& $py temp/phase5_34C4/verify.py
& $py -m pytest backend/tools/test_phase5_2_slides.py backend/tools/test_semantic_animation_stabilization.py::SemanticAnimationStabilizationTests::test_visual_pipeline_falls_back_to_static_when_animation_fails -q
```

## Remaining limits

When structured content occupies the left zone, small text inside a reference can still be hard to read in the lower slot. Irreducible labels still display a logged ellipsis. The legacy overlay could obscure content if an external manifest activates it. Broad regression, throughput and end-to-end video composition remain outside this verification.
