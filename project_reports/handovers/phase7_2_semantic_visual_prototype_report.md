# Phase 7.2 — Offline Semantic Visual Prototype

## Result

The strongest improvement is structural. An indexed strip makes order and highlighted positions visible at a glance. A matrix shows the association between each value, row, and column. On existing flowcharts and relationship diagrams, role icons make entities quicker to distinguish but add less teaching value. The summary slide remains byte-for-byte identical. These are developer observations for the paired fixtures. Independent educational review is pending.

The comparison uses the released renderer at `ec9d448c1fb961bbc175b1f7d9d8e2bd801ca4a9`. Local HEAD, the local tracking ref, and the remote branch matched at the start of the phase. The renderer, slide utilities, planner, image routing, caches, and configuration are identical to that checkpoint. [Phase 6.3 release](../release/phase6_3_release_report.md) · [Phase 7.1 audit](phase7_1_semantic_visual_architecture_audit.md)

## Implementation and scope

- `backend/functions/image/semantic_visual.py` adds a closed registry, bounded mask cache, metadata validation, and compositing for node icons, indexed arrays, and matrices. It reuses Pillow, the stable slide theme, cached fonts, text fitting, geometry, and layout rectangles. Icon placement checks the original node fill before drawing so that label ink, borders, and connectors are preserved. Arrays and matrices replace only a top zone whose existing labels convey the same values in the same order. Supporting text is kept.
- `backend/tools/phase7_2_semantic_visual_prototype.py` contains the fixtures, validation, image generation and benchmark. It intercepts only its own output sink immediately before the existing JPEG save, then lets the stable encoder finish the slide. The single-threaded interception belongs to this offline tool. The image renderer and its production callers have no hook or import for the prototype.
- `backend/tools/prepare_semantic_icon_masks.py` rebuilds the pack from the pinned local source files using an existing headless Chromium installation and Pillow. Conversion takes place on the preparation machine. Lesson rendering only loads 28×28 PNG masks.
- `backend/assets/semantic_icons/` holds 12 named PNG masks, the upstream `LICENSE`, and `sources.json` with the exact SVG URL and source and mask digests for each role. The manifest pins Tabler Icons v3.34.1 to `e8fcec66034d15fa893d4d3c740e584f8518ed44`. [Asset manifest](../../backend/assets/semantic_icons/sources.json) · [Bundled MIT license](../../backend/assets/semantic_icons/LICENSE) · [Pinned upstream MIT license](https://raw.githubusercontent.com/tabler/tabler-icons/e8fcec66034d15fa893d4d3c740e584f8518ed44/LICENSE) · [Chromium headless documentation](https://developer.chrome.com/docs/automation-and-testing/headless)
- This report and `PROJECT_STATE.md` record the evidence and approval boundary. Generated slides, sheets, raw metrics, and staged upstream source copies are local under `temp/`.

The tested roles are `data_store`, `compute`, `client`, `network`, `document`, `table`, `process`, `time`, `measure`, `experiment`, `energy`, and `decision`. The registry resolves local files only. Missing masks can be omitted independently, and invalid or excessive data, out-of-range references, inconsistent baseline facts, unavailable layouts and unreadable cells can return the baseline.

## Paired slide evidence

Each frame is 1280×720. The sheets place the baseline on the left and prototype on the right at native resolution. Open an individual link for the original JPEG.

| Fixture | Comparison | Educational check |
| --- | --- | --- |
| Web application architecture | [Baseline](../../temp/phase7_2/01_web_baseline.jpg) / [Prototype](../../temp/phase7_2/01_web_prototype.jpg) | Browser, server and storage cues preserve explicit relationship labels and arrows. |
| Cloud request path | [Baseline](../../temp/phase7_2/02_cloud_baseline.jpg) / [Prototype](../../temp/phase7_2/02_cloud_prototype.jpg) | Load balancer, compute and object storage remain in order. |
| Database relationships | [Baseline](../../temp/phase7_2/03_database_baseline.jpg) / [Prototype](../../temp/phase7_2/03_database_prototype.jpg) | Table glyphs support the `customer_id` relationship without obscuring terminology. |
| Power Query | [Baseline](../../temp/phase7_2/04_power_query_baseline.jpg) / [Prototype](../../temp/phase7_2/04_power_query_prototype.jpg) | Import, filter, type conversion and load remain distinct. |
| Binary search | [Baseline](../../temp/phase7_2/05_binary_search_baseline.jpg) / [Prototype](../../temp/phase7_2/05_binary_search_prototype.jpg) | Sorted values retain negatives and zero. Index 2 is highlighted. |
| Array swap | [Baseline](../../temp/phase7_2/06_array_operations_baseline.jpg) / [Prototype](../../temp/phase7_2/06_array_operations_prototype.jpg) | Eight values fit in a single strip. The two operands are identifiable by index. |
| Matrix addition | [Baseline](../../temp/phase7_2/07_matrix_baseline.jpg) / [Prototype](../../temp/phase7_2/07_matrix_prototype.jpg) | Row and column labels align. The highlighted value is −4 at row 2, column 3. Supporting arithmetic is intact. |
| Heating experiment | [Baseline](../../temp/phase7_2/08_science_baseline.jpg) / [Prototype](../../temp/phase7_2/08_science_prototype.jpg) | Preparation, energy transfer and measurement remain ordered. |
| Business workflow | [Baseline](../../temp/phase7_2/09_business_baseline.jpg) / [Prototype](../../temp/phase7_2/09_business_prototype.jpg) | Submission, decision and time roles are distinguishable. |
| Dense technical content | [Baseline](../../temp/phase7_2/10_dense_baseline.jpg) / [Prototype](../../temp/phase7_2/10_dense_prototype.jpg) | Long node text, signed values, equation and indented code stay visible. |
| Existing portrait reference | [Baseline](../../temp/phase7_2/11_reference_baseline.jpg) / [Prototype](../../temp/phase7_2/11_reference_prototype.jpg) | The repository portrait is contained in the original right slot. |
| Undecorated summary | [Baseline](../../temp/phase7_2/12_summary_baseline.jpg) / [Prototype](../../temp/phase7_2/12_summary_prototype.jpg) | Identical JPEG bytes. |
| Existing rack photo | [Baseline](../../temp/phase7_2/13_reference_photo_baseline.jpg) / [Prototype](../../temp/phase7_2/13_reference_photo_prototype.jpg) | The cached reference is contained with the flow on its left. Photo by kewl on Pixabay, reused locally from the Phase 4.2 artifact. [Source attribution](https://pixabay.com/photos/server-room-datacenter-network-90389/) |
| Rectangular matrix | [Baseline](../../temp/phase7_2/14_rectangular_matrix_baseline.jpg) / [Prototype](../../temp/phase7_2/14_rectangular_matrix_prototype.jpg) | Unlabelled 2×3 grid retains signed and zero values. |

[Sheet 1](../../temp/phase7_2/contact_sheet_01.jpg) · [Sheet 2](../../temp/phase7_2/contact_sheet_02.jpg) · [Sheet 3](../../temp/phase7_2/contact_sheet_03.jpg) · [Sheet 4](../../temp/phase7_2/contact_sheet_04.jpg) · [Sheet 5](../../temp/phase7_2/contact_sheet_05.jpg)

## Verification

The harness asserts that pre-encode pixels change only inside declared enhancement rectangles, that the inclusive presenter rectangle `(965,435)–(1220,660)` is pixel-identical, and that each contained reference still matches the resized source pixel-for-pixel. Icon-only changes preserve labels and relationship geometry through a flat-fill preflight. Array and matrix preflight requires a complete fit of each value and header. The fallback checks cover unknown versions, invalid roles and indices, duplicate attachments, ragged matrices, payload size, missing masks, inconsistent baseline data, and cells too wide to remain readable. No semantic metadata gives the original JPEG bytes.

The current focused offline renderer suite passed **14/14** in 13.64 seconds. The existing socket audit reported `[]`. The harness only invokes the Pillow slide renderer. The rack photo fixture reuses a local image and is skipped if that artifact is absent. The tracked portrait fixture always covers containment.

## Performance and resource use

Windows 11 on an AMD Ryzen 5 5500U, Python 3.10.6 and Pillow 11.3.0. The same release renderer, fixtures, local image inputs, CPU settings, in-memory buffers and JPEG quality were used for both variants. Order alternated within a fixture pair. Cold means the font, fitting, manifest and icon caches were cleared before each render. It excludes process startup and does not reset filesystem caches. Warm means reuse after fixture warmup. Numbers are per slide. P95 uses the nearest rank.

| Run | Paired observations | Baseline median / p95 | Prototype median / p95 | Paired delta median / p95 |
| --- | ---: | ---: | ---: | ---: |
| Cold | 98 | 32.75 / 55.30 ms | 36.14 / 57.34 ms | +2.21 / +15.34 ms |
| Warm | 308 | 18.59 / 34.70 ms | 19.43 / 34.79 ms | +0.68 / +9.40 ms |

| Cost among applicable slides | Cold median / p95 | Warm median / p95 |
| --- | ---: | ---: |
| Total optional composition | 1.761 / 16.139 ms | 0.217 / 9.697 ms |
| Icon lookup and mask load, summed per icon slide | 0.921 / 1.327 ms | 0.002 / 0.003 ms |
| Icon alpha pastes, summed per icon slide | 0.031 / 0.042 ms | 0.026 / 0.038 ms |

The median warm paired cost was +0.61 ms on the dense code-and-equation slide, +4.32 ms for binary search, and +9.96 ms for the labelled matrix. The labelled matrix was also the largest observed cold median overhead among those examples at +15.89 ms. The structural cases pay for drawing the original content panel and composing its replacement in this isolated design. A future single-pass option would need a new measurement before any latency claim. The raw paired timings and per-fixture breakdown are saved locally. [Benchmark data](../../temp/phase7_2/results.json)

Two fresh subprocesses rendered four passes over the same fixture set for memory measurement. Python allocation peaks were 884,231 bytes baseline and 969,636 bytes prototype (+85,405 bytes). Windows process peak working sets, including imports and renderer buffers, were 599,367,680 and 599,785,472 bytes (+417,792 bytes). These working-set numbers describe this run and include allocator variation. The PNG files total 5,534 bytes. The license and manifest bring the pack to 11,504 bytes. The decoded mask pixels across all roles total 9,408 bytes before Pillow object overhead.

**Code and dependency delta.** Existing production files and their executed code paths changed by 0 lines. The isolated helper under `backend/functions/image/` adds 216 physical lines and has no production importer. The fixture/benchmark harness adds 309 lines and the offline mask preparation tool adds 86. There are 0 new runtime dependencies. The mask preparation used an already installed browser.

## Graphify and next decision

Before examining source, Graphify's freshness check succeeded and targeted queries located `SlideCanvasRenderer`, `_grid`, `_diagram_geometry`, `_connector`, `fit_label`, and the font cache. Source review confirmed the reported boundaries and draw order. After prototype changes, `graphify update . --no-cluster` completed with 1,788 nodes and 3,993 edges. A second freshness check passed. `explain compose_visual` resolved the helper and its only importer, the offline fixture harness. The package `0.9.53` and skill `0.17.1` version warning persists. The refresh used local code extraction.

Icon decoration still needs a blinded review at normal player size. The prototype supports node attachments and bounded array/matrix fixtures, including labelled and unlabelled grids. It does not infer relationships, handle dense graphs, validate LLM-proposed roles, or replace equation, code, and reference panels with structural diagrams. Unsupported compositions fall back to the original slide. The offline timing includes the prototype harness and the stable JPEG encode. It cannot establish end-to-end tutorial latency or Windows-to-Linux visual parity.

Recommend independent review of the paired sheets, starting with arrays and matrices as the clearest teaching improvements. Hold production integration until that review and a controlled pipeline performance comparison clear the Phase 7.1 gates.

## Reproduce locally

From the repository root with the existing backend environment. The generated samples and benchmark results are written to `temp/phase7_2`.

```powershell
$env:CPU_ONLY = "true"
$env:CUDA_VISIBLE_DEVICES = "-1"
$env:IMAGE_SEARCH_ENABLED = "false"
$env:SEMANTIC_ANIMATION_ENABLED = "false"
$env:PYTHONPATH = "backend"
& ./backend/.venv/Scripts/python.exe backend/tools/phase7_2_semantic_visual_prototype.py
& ./backend/.venv/Scripts/python.exe temp/phase5_5/offline_pytest.py backend/tools/test_phase5_2_slides.py -q
```

To regenerate masks, place the exact SVG files and license identified in the manifest in one local directory. Then run `backend/tools/prepare_semantic_icon_masks.py` with that directory and the path to an existing Chromium executable. The prototype loads the bundled PNG pack directly.
