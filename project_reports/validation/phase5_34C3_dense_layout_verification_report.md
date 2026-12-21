# Phase 5.34C.3 dense layout and mixed media verification

Branch `wave2lip-integration`. Twelve deterministic 1280×720 fixture renders completed. Every render preserved the presenter region and its five-pixel margin. The standalone table dropped its equation, identical bullets were repeated, and the small reference slot reduced the wide fixture's edge labels to near-illegibility. No production code changed.

## Evidence and method

[Fixture script](../../temp/phase5_34C3/verify.py) · [Inputs, draw calls, boxes and warnings](../../temp/phase5_34C3/evidence.json) · [Samples 1–4](../../temp/phase5_34C3/inspection_1.jpg) · [Samples 5–8](../../temp/phase5_34C3/inspection_2.jpg) · [Samples 9–12](../../temp/phase5_34C3/inspection_3.jpg)

Every slide was visually inspected using the contact sheets, with full-size inspection of the stacked and dense mixed-media layouts and both lower-slot references. The fixture harness records actual Pillow draw calls, node boxes and paste rectangles. It asserts 1280×720 output, the stacked diagram zone, explicit irreducible-overflow warnings and ellipses, reference containment and four surviving corner marks. For each slide, it compares JPEG pixels in `(960,430,1226,666)` against an empty renderer baseline. Recorded text confirms presence, and visual inspection checks visibility and geometry.

The Graphify index dated December 16 followed both relevant production files. The targeted `SlideCanvasRenderer` query confirmed the two production callers and focused tests. Source inspection verified the selected layout branches, text fitter and overlay coordinates. The production index needed no refresh.

## Verification matrix

In the table, "clear" means the presenter margin pixel check passed. Warning counts are renderer warnings.

| Fixture and output | Selected layout | Content, readability and geometry | Presenter | Warnings |
| --- | --- | --- | --- | ---: |
| [01 Dense](../../temp/phase5_34C3/01_dense.jpg) · 8 nodes, 6 long bullets, 6 three-column rows | Stacked support at left, flowchart at upper right | All content present. Wrapped bullets fit. Row order and serpentine arrows are intact. | Clear | 0 |
| [02 Table and equation](../../temp/phase5_34C3/02_table_equation.jpg) · 6 three-column rows plus formula | Comparison table at upper right | All 18 cells visible. Formula is absent. Left zone is empty. | Clear | 0 |
| [03 Wrapped labels](../../temp/phase5_34C3/03_wrapped_nodes.jpg) · 8 long numbered labels | Full-width flowchart | All eight labels visible on multiple lines inside their nodes. Arrows remain clear. | Clear | 0 |
| [04 Duplicates](../../temp/phase5_34C3/04_duplicates.jpg) · exact row/bullet duplicate and two equal bullets | Full-width flowchart and paired supporting panels | `North \| 12 \| records` appears once. `Review each total` appears twice. All distinct facts remain. | Clear | 0 |
| [05 Stacked](../../temp/phase5_34C3/05_stacked.jpg) · six further extended bullets, eight nodes and 6 rows | Stacked support and upper-right flowchart | Complete wrapped bullets and rows. The captured inner diagram zone is `(734,145,1206,403)`, confirming the alternative branch. Text is dense but visibly separated. | Clear | 0 |
| [06 Overflow](../../temp/phase5_34C3/06_overflow.jpg) · six unbroken 1,080-character strings and 6 rows | Full-width flowchart and paired supporting panels | The nodes and rows fit. Each irreducible bullet shows an ellipsis. Six fitting-probe warnings and six draw warnings. | Clear | 12 |
| [07 Diagram and wide reference](../../temp/phase5_34C3/07_diagram_wide.jpg) | Upper-left diagram and upper-right reference | All nodes and arrows visible, all four edge marks and labels present. The printed labels are small. | Clear | 0 |
| [08 Diagram and code](../../temp/phase5_34C3/08_diagram_code.jpg) | Upper-left diagram and upper-right code | Eight full node labels and the full code line. No visible static overlap. | Clear | 0 |
| [09 Code and wide reference](../../temp/phase5_34C3/09_code_wide.jpg) | Upper-right code and lower reference | Both items present. Four corner marks survive, while their tiny letter labels are hard to read at 213×53. The left zone is idle. | Clear | 0 |
| [10 Code and portrait reference](../../temp/phase5_34C3/10_code_portrait.jpg) | Upper-right code and lower reference | Code is complete. All four marks survive at 106×213, with small letters. | Clear | 0 |
| [11 Equation and portrait reference](../../temp/phase5_34C3/11_equation_portrait.jpg) | Left formula card and upper-right reference | Formula complete. All four reference labels remain visible. | Clear | 0 |
| [12 Diagram, portrait reference and support](../../temp/phase5_34C3/12_diagram_portrait_bullets.jpg) · 8 nodes, 6 long bullets and 6 rows | Upper-left diagram, upper-right reference and split lower support | All content present. The long bullets are small but readable. No visible clipping or ellipses. | Clear | 0 |

## Reference and video coordinates

All five pastes matched aspect-ratio containment and the expected center. Upper slot `(720,105,1220,415)` produced a 488×122 wide image and a 149×298 portrait. Lower slot `(720,435,945,660)` produced 213×53 and 106×213. All source corner marks remained visible in both slots.

The source-level video check compared the same coordinates with the FFmpeg filters. The presenter in `combine_videos_function.py` occupies `(968,438,1218,658)`, inside the verified clear region. The separate animated-media filter in `create_image_videos_function.py` occupies `(730,105,1220,415)`. Left diagrams in fixtures 07, 08 and 12 end before this filter, and the lower reference is clear of it. An active animated overlay would cover right-side static content in fixtures 01, 02, 05 and 07–12, or the right side of full-width diagrams in 03, 04 and 06. These are geometric intersections conditional on an animated manifest entry. The fixture renders are static and no video was composed in this phase.

## Confirmed issues and minimal corrections

- **Silent formula omission.** Fixture 02 supplies `comparison_table`, the six rows in the recorded input and `total = north + south + east + west + central`. In `SlideCanvasRenderer.render_slide()`, the table and equation branches are mutually exclusive. Use a fitted formula card in the available left zone and add a draw-call assertion for both formula and cells.
- **Repeated exact bullets.** Fixture 04 has two copies of `Review each total`. The current detail check removes a cross-group duplicate but keeps both identical bullets. Deduplicate exact bullets in insertion order within the native support group. Keep case and punctuation distinctions.
- **Wide reference legibility.** Fixture 09 loses practical legibility of small labels with the fixed lower slot. When the left zone is free and both media types are present, consider containing the reference in the larger left zone. Retain the lower slot for occupied left layouts.
- **Conditional animated overlay conflict.** Explicitly reserve the fixed animated rectangle when the manifest requests that overlay, or require each renderer to place static instructional content outside that rectangle. Keep the presenter coordinates intact.
- **Overflow diagnostics.** Fixture 06 shows that the UI signals overflow and the logger records it. Each item logs twice because the measurement pass uses the warning-emitting fitter. Consider a silent fit probe followed by one warning at draw time. An extremely long unbroken item remains irreducible within the tested card dimensions.

## Reproduce

```powershell
$env:PYTHONPATH='backend'
$env:SEMANTIC_ANIMATION_ENABLED='false'
backend/.venv/Scripts/python.exe temp/phase5_34C3/verify.py
```

The fixture script provides repeatable assertions for the confirmed safe cases and a JSON record of known failures. The broad regression and performance results are unchanged from prior phases.
