# Phase 7.3 — Advanced Semantic Visual Composition Prototype

## Implementation

Phase 7.3 adds an offline alternative for process, relationship, comparison, and concept-map panels. Labels sit below or beside 64–96 px icons. Process steps use arrows between icons, and relationship rows place the supplied relation above the arrow. Concept maps use branches without arrowheads. Comparisons use two aligned columns with a short description under each icon. The narrow process layout leaves the right-hand slot to the stable renderer for code or reference media. The color palette and surrounding slide layout come from Phase 6.3.

An icon describes the supplied label. Instructional content comes from the existing ordered nodes, explicit relationship rows, or comparison cells. A decision diamond, neutral circle, or box can stand in for an icon. These shapes do not add a connection or infer a branching outcome. An unsupported layout, role, label, or unavailable asset falls back to the stable panel. Indexed arrays and matrices use the Phase 7.2 code path directly.

Local HEAD and its tracking ref were both `ec9d448c1fb961bbc175b1f7d9d8e2bd801ca4a9` on `wave2lip-integration`. Existing tracked application files were verified against that checkpoint. Phase 7.1 and 7.2 work and local artifacts were present in the working tree. [Release checkpoint](../release/phase6_3_release_report.md) · [Architecture audit](phase7_1_semantic_visual_architecture_audit.md) · [Phase 7.2 report](phase7_2_semantic_visual_prototype_report.md)

### Changed files

| Path | Change |
| --- | --- |
| `backend/functions/image/advanced_semantic_visual.py` | Fixture-only compositor, fit preflight, and explicit connector planning. Reuses Pillow, `CATEGORY_THEMES`, `_grid()`, `_connector()`, `fit_label()`, and `load_slide_fonts()`. |
| `backend/functions/image/semantic_visual.py` | Extends the existing bounded mask cache to accept approved large sizes. Default calls continue loading the 28 px masks. The structural diagram code remains unchanged. |
| `backend/tools/prepare_semantic_icon_masks.py` | Adds offline 96 px pack generation from the same pinned SVGs. |
| `backend/assets/semantic_icons_large/` | Stores 12 native 96 px alpha masks, their MIT license, and revision, source, and digest provenance. The 64 and 80 px variants are downsampled from 96 px once per cache entry. No mask is enlarged from 28 px. [Manifest](../../backend/assets/semantic_icons_large/sources.json) · [License](../../backend/assets/semantic_icons_large/LICENSE) |
| `backend/tools/phase7_3_advanced_visual_prototype.py` | Runs three-way fixtures, exact fallback and safety checks, slide and presenter sample generation, paired benchmark, and memory measurement. Reuses Phase 7.2 fixtures, renderer harness, cache reset, timing statistics, and working-set counter. |
| `PROJECT_STATE.md` and this report | Records the prototype and handover for combined independent acceptance. |

The harness intercepts the call that would make the stable panel's nodes and connectors, then preflights the replacement using the **actual** selected region. On success it skips the old nodes and arrows and pastes the new panel before the existing JPEG encode. A successful comparison skips the two original comparison cards at their grid call. Stable supporting cards, presenter slot, equations, reference image, code and JPEG encode are still produced once. The legacy full-canvas renderer still draws the stable diagram panel background. The temporary panel and scoped offline hooks carry overhead that a future native layout branch can avoid. Phase 7.2 arrays and matrices still use their original post-layout overlay. This experiment adds no production hook or planner path.

## Three-way evidence

Each slide is 1280×720. Each sheet uses three native-width columns in this order: stable release, Phase 7.2, and Phase 7.3. Readability and layout judgments below are developer observations for handover to Gemini.

| Fixture | Full-resolution slides | Development observation |
| --- | --- | --- |
| Web application architecture | [Stable](../../temp/phase7_3/01_web_baseline.jpg) · [7.2](../../temp/phase7_3/01_web_phase7_2.jpg) · [7.3](../../temp/phase7_3/01_web_phase7_3.jpg) | Two explicit directed relationships and their verbs. The repeated application server has a consistent role. |
| Cloud request path | [Stable](../../temp/phase7_3/02_cloud_baseline.jpg) · [7.2](../../temp/phase7_3/02_cloud_phase7_2.jpg) · [7.3](../../temp/phase7_3/02_cloud_phase7_3.jpg) | The request sequence reads across three large, separately labelled glyphs. |
| Database relationships | [Stable](../../temp/phase7_3/03_database_baseline.jpg) · [7.2](../../temp/phase7_3/03_database_phase7_2.jpg) · [7.3](../../temp/phase7_3/03_database_phase7_3.jpg) | `customer_id references` labels the arrow, with the two tables as endpoints. |
| Power Query transformation | [Stable](../../temp/phase7_3/04_power_query_baseline.jpg) · [7.2](../../temp/phase7_3/04_power_query_phase7_2.jpg) · [7.3](../../temp/phase7_3/04_power_query_phase7_3.jpg) | Four named steps have the same order. The conversion step has a neutral circle and a text label. |
| Binary search | [Stable](../../temp/phase7_3/05_binary_search_baseline.jpg) · [7.2](../../temp/phase7_3/05_binary_search_phase7_2.jpg) · [7.3](../../temp/phase7_3/05_binary_search_phase7_3.jpg) | Indexed array and highlight are retained byte-for-byte. |
| Array swap | [Stable](../../temp/phase7_3/06_array_operations_baseline.jpg) · [7.2](../../temp/phase7_3/06_array_operations_phase7_2.jpg) · [7.3](../../temp/phase7_3/06_array_operations_phase7_3.jpg) | Eight positions, the two highlights, negative values, and zero are retained. |
| Matrix addition | [Stable](../../temp/phase7_3/07_matrix_baseline.jpg) · [7.2](../../temp/phase7_3/07_matrix_phase7_2.jpg) · [7.3](../../temp/phase7_3/07_matrix_phase7_3.jpg) | Labelled row/column intersections and the highlighted −4 are retained. |
| Heating experiment | [Stable](../../temp/phase7_3/08_science_baseline.jpg) · [7.2](../../temp/phase7_3/08_science_phase7_2.jpg) · [7.3](../../temp/phase7_3/08_science_phase7_3.jpg) | The larger flask, energy, and measurement glyphs distinguish the three steps. |
| Purchase approval | [Stable](../../temp/phase7_3/09_business_baseline.jpg) · [7.2](../../temp/phase7_3/09_business_phase7_2.jpg) · [7.3](../../temp/phase7_3/09_business_phase7_3.jpg) | The decision uses a native diamond. The supplied sequence remains linear. |
| Dense code and equation | [Stable](../../temp/phase7_3/10_dense_baseline.jpg) · [7.2](../../temp/phase7_3/10_dense_phase7_2.jpg) · [7.3](../../temp/phase7_3/10_dense_phase7_3.jpg) | Side labels fit the narrow left zone. Code, equations, and supporting notes stay in their original positions. |
| Existing portrait | [Stable](../../temp/phase7_3/11_reference_baseline.jpg) · [7.2](../../temp/phase7_3/11_reference_phase7_2.jpg) · [7.3](../../temp/phase7_3/11_reference_phase7_3.jpg) | The portrait and native diagram occupy separate original zones. |
| Summary | [Stable](../../temp/phase7_3/12_summary_baseline.jpg) · [7.2](../../temp/phase7_3/12_summary_phase7_2.jpg) · [7.3](../../temp/phase7_3/12_summary_phase7_3.jpg) | All three versions use identical JPEG bytes. |
| Existing rack photo | [Stable](../../temp/phase7_3/13_reference_photo_baseline.jpg) · [7.2](../../temp/phase7_3/13_reference_photo_phase7_2.jpg) · [7.3](../../temp/phase7_3/13_reference_photo_phase7_3.jpg) | Cached Phase 4.2 reference photo by kewl on Pixabay, with the same containment. [Photo provenance](https://pixabay.com/photos/server-room-datacenter-network-90389/) |
| Rectangular matrix | [Stable](../../temp/phase7_3/14_rectangular_matrix_baseline.jpg) · [7.2](../../temp/phase7_3/14_rectangular_matrix_phase7_2.jpg) · [7.3](../../temp/phase7_3/14_rectangular_matrix_phase7_3.jpg) | The plain 2×3 grid is retained byte-for-byte. |
| Unseen batch/stream comparison | [Stable](../../temp/phase7_3/15_comparison_baseline.jpg) · [7.2](../../temp/phase7_3/15_comparison_phase7_2.jpg) · [7.3](../../temp/phase7_3/15_comparison_phase7_3.jpg) | Two contrasting approaches and all four facts remain aligned. Phase 7.2 uses the stable comparison because it has no icon comparison layout. |
| Unseen irrigation concept | [Stable](../../temp/phase7_3/16_concept_baseline.jpg) · [7.2](../../temp/phase7_3/16_concept_phase7_2.jpg) · [7.3](../../temp/phase7_3/16_concept_phase7_3.jpg) | A central controller connects to the named sensor, valve and timer. The valve uses a native box. |
| Unseen library request | [Stable](../../temp/phase7_3/17_unseen_process_baseline.jpg) · [7.2](../../temp/phase7_3/17_unseen_process_phase7_2.jpg) · [7.3](../../temp/phase7_3/17_unseen_process_phase7_3.jpg) | The same four-step process adapts without a topic-specific layout. |

[Sheet 1](../../temp/phase7_3/contact_sheet_01.jpg) · [Sheet 2](../../temp/phase7_3/contact_sheet_02.jpg) · [Sheet 3](../../temp/phase7_3/contact_sheet_03.jpg) · [Sheet 4](../../temp/phase7_3/contact_sheet_04.jpg) · [Sheet 5](../../temp/phase7_3/contact_sheet_05.jpg) · [Sheet 6](../../temp/phase7_3/contact_sheet_06.jpg) · [Sheet 7](../../temp/phase7_3/contact_sheet_07.jpg) · [Sheet 8](../../temp/phase7_3/contact_sheet_08.jpg) · [Sheet 9](../../temp/phase7_3/contact_sheet_09.jpg)

Presenter samples use Sophia's existing portrait, scaled and cropped to 250×220 and placed at the stable compositor offsets (968,438). They are still-frame proxies for the presenter slot, using Pillow in the offline harness. The renderer verifies the inclusive presenter rectangle (965,435)–(1220,660) before adding the portrait. [Architecture sample](../../temp/phase7_3/01_web_phase7_3_presenter.jpg) · [Matrix sample](../../temp/phase7_3/07_matrix_phase7_3_presenter.jpg) · [Dense sample](../../temp/phase7_3/10_dense_phase7_3_presenter.jpg) · [Reference sample](../../temp/phase7_3/11_reference_phase7_3_presenter.jpg) · [Comparison sample](../../temp/phase7_3/15_comparison_phase7_3_presenter.jpg) · [Concept-map sample](../../temp/phase7_3/16_concept_phase7_3_presenter.jpg)

## Developer verification

The fixture assertions compare all pixels outside the changed panel, including equations, code, supporting text, and the reserved presenter region. For the two reference fixtures they also check the entire contained source against the rendered pixels. Edge direction, labels and endpoints are checked against the supplied data. Geometry is preflighted against available space, and each new label must fit without ellipsis. Malformed roles and metadata, missing masks, overlong facts, and a narrow panel with too many steps return identical baseline JPEG bytes. The four array/matrix regressions match Phase 7.2 JPEG bytes, and every retained historical Phase 7.2 sample also matches its saved evidence.

All 17 three-way fixture checks passed. Twelve used an advanced panel, four reused the Phase 7.2 array or matrix, and one preserved the unchanged summary. The run saved 51 full-resolution slide frames, 21 presenter-composited frames and nine contact sheets. The focused offline suite passed **14/14 in 14.72 s** and reported zero blocked external socket events. The intentional overflow fixture emitted the same warning from both baseline and fallback. Independent educational acceptance is deferred.

## Performance, memory and code size

Matched Windows 11 CPU run on the Ryzen 5 5500U with Python 3.10.6 and Pillow 11.3.0. Each fixture used the same narration-independent content, reference input, JPEG encoding, and in-memory output. Variant order rotated each pass. Cold resets the font, text fit, registry and mask caches before each slide. Warm reuses them after a fixture warmup. Timing includes slide rendering and JPEG encoding. It excludes import and process startup, thumbnail sheets, and the still presenter samples. P95 uses the nearest rank.

| Mode | Fixture pairs per variant | Stable median / p95 | Phase 7.2 median / p95 | Phase 7.3 median / p95 |
| --- | ---: | ---: | ---: | ---: |
| Cold | 102 | 32.55 / 52.73 ms | 35.50 / 54.12 ms | 26.07 / 41.28 ms |
| Warm | 306 | 17.80 / 31.21 ms | 18.37 / 31.31 ms | 14.83 / 27.82 ms |

Phase 7.3's median paired difference against Phase 7.2 was −8.01 ms cold and −3.11 ms warm. The warm medians for Web architecture were 24.10 / 24.43 / 17.12 ms, Power Query 17.79 / 17.93 / 14.65 ms, and dense code 25.64 / 25.82 / 17.65 ms. These runs use the preflight hook that skips legacy node and edge draws. The new comparison was slower at 14.56 ms warm versus 10.87 ms stable. These are slide measurements on this fixture mix, with no inference about production lesson latency. [Raw timings and per-slide breakdown](../../temp/phase7_3/results.json)

| Median / p95, per applicable slide | Cold | Warm |
| --- | ---: | ---: |
| Phase 7.2 icon load or lookup | 0.799 / 1.227 ms | 0.002 / 0.004 ms |
| Phase 7.2 icon paste | 0.030 / 0.038 ms | 0.026 / 0.032 ms |
| Phase 7.3 icon load or lookup | 1.407 / 2.470 ms | 0.003 / 0.006 ms |
| Phase 7.3 icon paste | 0.145 / 0.256 ms | 0.125 / 0.201 ms |
| Phase 7.3 panel build, including its icon costs | 6.622 / 10.480 ms | 3.770 / 6.144 ms |
| Phase 7.3 panel paste into final canvas | 0.246 / 0.546 ms | 0.262 / 0.421 ms |

Fresh subprocesses rendered four fixture passes per variant. Python allocation peaks were 905,038 bytes stable, 992,566 bytes Phase 7.2, and 967,058 bytes Phase 7.3. Process peak working sets were 572.10, 572.90, and 571.93 MiB respectively. These include imports and Pillow buffers. The small differences in working set are within the variation of this local run. The large asset pack uses 110,592 decoded alpha bytes if all twelve original masks are loaded, before Pillow object overhead. The shared cache has 48 entries for the fixed role and size combinations.

The 96 px pack adds 18,219 bytes of PNG masks and 24,189 bytes including provenance and license. Both packs total 35,693 bytes. The new compositor adds 195 physical lines, the existing mask helper has a net increase of 4 lines, the two offline tools add 257 new fixture/benchmark lines and a net increase of 2 preparation lines. Tracked application files at the release checkpoint have zero changed lines. Runtime dependencies added: **0**.

## Graphify freshness

The initial installed `check-update .` passed and indexed source timestamps matched the stable renderer, shared fitting helpers, Phase 7.2 compositor and harness, and mask preparation tool. Targeted graph queries located the private layout, geometry, connector and cache functions, then source reads confirmed the panel boundaries and render order. The local post-change `update . --no-cluster` rebuilt 1,818 nodes and 4,075 edges. A follow-up freshness check passed. `explain compose_panel` identified only the offline harness as importer and confirmed reuse of stable `_grid()` and `_connector()`. The installed `0.9.53` versus skill `0.17.1` warning remains.

## Remaining limits and integration recommendation

The prototype supports bounded diagrams. Relationship rows show one or two edges and may repeat an entity. Sparse two-entity examples leave a wide span between icons. Narrow flows allow three steps. Concept maps use one explicit hub with supplied leaves. Comparisons support two sides and up to three descriptions per side. General graph routing, branch outcomes, dense edge labels, topic inference, and advanced narrow layouts are outside these fixtures. The asset palette still requires meaningful role selection, and a generic shape needs a clear label.

Have Gemini review both prototypes side-by-side in Phase 7.4, with particular attention to arrow labels, visual hierarchy at player size, and cases where the original renderer is clearer. If later approved, use a bounded panel branch inside the existing Pillow layout decision, preflight before drawing, and preserve the baseline branch on rejection. Carry validated role hints through the existing visual spec and cached manifest only if the approved implementation needs persisted hints. Run controlled CPU end-to-end and cross-platform checks before enabling production behavior.

## Reproduce

```powershell
$env:CPU_ONLY = "true"
$env:CUDA_VISIBLE_DEVICES = "-1"
$env:IMAGE_SEARCH_ENABLED = "false"
$env:SEMANTIC_ANIMATION_ENABLED = "false"
$env:PYTHONPATH = "backend"
& ./backend/.venv/Scripts/python.exe backend/tools/phase7_3_advanced_visual_prototype.py
& ./backend/.venv/Scripts/python.exe temp/phase5_5/offline_pytest.py backend/tools/test_phase5_2_slides.py -q
```

The optional `--samples-only` flag runs composition and fixture checks without timing. Local evidence is stored in `temp/phase7_3`. The rack photo fixture runs when its saved Phase 4.2 artifact is available. To regenerate large masks from the pinned local SVGs, run `backend/tools/prepare_semantic_icon_masks.py <local-source-dir> <installed-chromium-path> --size 96`.
