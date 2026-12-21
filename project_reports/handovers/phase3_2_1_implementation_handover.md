# Phase 3.2.1 Stabilization Handover

## Status

**READY FOR GEMINI REVALIDATION**. This is a development handover, not an independent acceptance or production integration.

The referenced `phase3_2_validation_report.md` was not present in this checkout. Work was traced against defects D1–D8 in the task and the pre-stabilization `phase3_2_implementation_handover.md`. The Graphify artifact was stale for the prototype, so affected functions were read from the current source.

## Defect resolution

| Item | Status | Resolution |
|---|---|---|
| D1 Rendering performance | Resolved | Cached static background and per-object/table layers; cached text measurement/wrapping and stable connector geometry; replaced deep timeline copies with shallow state snapshots; repeated identical frame bytes in inactive intervals. Dynamic layers bypass the LRU so continuously changing labels/colors do not retain large numbers of full-size images. |
| D2 Object collisions | Resolved | Movement chooses an unoccupied destination slot and routes around other objects with cached orthogonal paths. Scaling is clamped when the enlarged bounds would intersect a neighbor. Binary Search, CPU scheduling, and the preserved original Binary Search move are covered by regression checks. |
| D3 Automatic layout | Resolved | Explicit row/column placements are honored. Crowded process and collection layouts wrap into additional rows, preserving element order; plot and hierarchical layouts retain their relationships and stay in the visual-safe region. |
| D4 Specification reliability | Resolved with provider limits | Prompt now includes concise schema examples and explicit ID/reference, curve, timeline, action, and relationship requirements. Strict validation remains. Provider and validation failures have distinct `SemanticSpecError.stage` values for future fallback handling. Cerebras `gpt-oss-120b`, `max_tokens=4000`, and low reasoning effort remain configured. |
| D5 Chart rendering | Resolved for supported line plots | Shared axes/background and bounds are computed across chart series and timeline states; each series is rendered separately, points are clamped to the plot region, and moving tokens use the current curve state. |
| D6 Animation state | Resolved for tested actions | Appear/disappear opacity starts consistently; label and sublabel updates interpolate numeric values; muted states use dim text/fill colors; scaling refits text; group transforms expand to descendants; moving packet labels are offset from connector labels. |
| D7 Educational correctness | Resolved in supplied fixtures | Database rollback now highlights red while commit highlights green. Original database and Dijkstra states are retained under regression fixtures. The original Binary Search value-move case is retained and exercised; the current educational fixture moves a `mid` pointer instead of relocating an array value. |
| D8 Capability gaps | Partially addressed, bounded | Generic rectangular tables render and accept same-shape `update_table` actions; multiple line series share axes; group scale/color transforms include descendants. Table updates switch as a single state change (not cell-by-cell), and arbitrary group layout/transform composition is not implemented. These limits are explicit. |

## Files and functions

- `backend/tools/semantic_animation_poc.py`
  - Validation/provider boundary: `SemanticSpecError`, `validate_semantic_spec()`, `generate_semantic_spec()`.
  - Layout and motion: `_compute_layout()`, `_move_destination()`, `_move_path()`, `_route_move()`, `_scaled_positions()`.
  - State and caching: `_snapshot_state()`, `_frame_state()`, `_background_base()`, `_cached_node_layer()`, `_cached_table_layer()`, `_measure_text()`, `_wrap_lines()`, `_connector_geometry()`.
  - Rendering and export: `_render_step_base()`, `_draw_arrow()`, `render_semantic_animation()`.
- `backend/tools/test_semantic_animation_stabilization.py` — 11 focused tests.
- `backend/tools/semantic_animation_fixtures/` — cross-domain fixtures, including neural network, Power BI-style table transformation, and multiple chart series; the Binary Search, Dijkstra and transaction fixtures contain corrected states.
- `backend/tools/semantic_animation_regressions/` — preserved original Binary Search, Dijkstra, and transaction cases.
- `phase3_2_1_implementation_handover.md` — this report.

No Phase 1/2 modules, production workflow, dependency manifest, or API contract was changed for this stabilization work. Existing unrelated worktree changes were left untouched.

## Caching and performance

Cache invalidation is keyed by the immutable geometry and all rasterized visual properties (dimensions, colors, label text, font, and shape). Changed visual layers are freshly rendered; stable content reuses cached layers. Connector cache keys include endpoints, source/target shape geometry, offsets, and obstacles. Curve updates recompute projected points. The static background is copied from a cached base before compositing. Identical consecutive rendered states reuse the prior raw frame bytes.

Changed frames still composite the scene on a Pillow canvas; this is not dirty-rectangle rendering. That keeps layering behavior simple while avoiding repeated background, text, shape, table, and connector rasterization.

Warm runs used the same `gradient_descent.json`, 1280×720, 25 FPS H.264 settings, and current renderer. Three runs per duration:

| Duration | Prior Phase 3.2 reference | Current runs (s) | Current mean / max (s) | Target |
|---:|---:|---|---:|---:|
| 5 s | 2.194 s | 1.795, 1.703, 1.627 | 1.708 / 1.795 | <2.5 s |
| 10 s | 4.071 s | 2.215, 2.105, 2.151 | 2.157 / 2.215 | <5 s |
| 30 s | 11.390 s | 4.182, 4.155, 4.235 | 4.191 / 4.235 | <15 s |

All current measured runs met the prototype targets. Previous cold offline import samples were 0.226–0.269 s. A prior current-version 30-second process measurement reported 249.3 MB peak working set; it was not repeated with this final timing batch. These are isolated prototype measurements, not concurrent Wav2Lip or production benchmarks.

## Generation and checks

- One live Cerebras `gpt-oss-120b` generation succeeded in 4.518 s using the configured 4000-token budget and low reasoning effort. The resulting serialized spec was 2,117 characters (7 elements, 5 steps, 13 actions). Token usage was not exposed by the existing provider abstraction. No Gemini call was attempted; Gemini billing remains disabled. One successful call is not a reliability rate.
- Its local render/export took 1.196 s. Offline reproduction does not make an LLM call.
- `python -m unittest backend.tools.test_semantic_animation_stabilization -q` — 11 tests passed.
- `python -m py_compile backend/tools/semantic_animation_poc.py backend/tools/test_semantic_animation_stabilization.py` — passed.
- Fresh Binary Search and Power BI-style table samples were inspected. Both probe as H.264, 1280×720, 25 FPS, 5.000 s. A 30-second benchmark output probes as 30.000 s.
- A Binary Search frame inspection showed the array values stay in place while the `mid` pointer travels; the Power BI-style frame showed a readable rendered table and cleaned values.

Sample outputs (generated files are ignored run artifacts):

- `backend/runs/phase32_1/binary_search_stabilized.mp4`
- `backend/runs/phase32_1/power_bi_transform_stabilized.mp4`
- `backend/runs/phase32_1/gradient_stabilized_5s_0.mp4`
- `backend/runs/phase32_1/gradient_stabilized_10s_0.mp4`
- `backend/runs/phase32_1/gradient_stabilized_30s_0.mp4`
- Representative frames: `backend/runs/phase32_1/binary_search_stabilized_pointer.png` and `backend/runs/phase32_1/power_bi_transform_stabilized_mid.png`.

## LOC and dependencies

The prior Phase 3.2 handover recorded the prototype at 814 lines; the current source is 1,214 lines, a net increase of 400 lines across the stabilization-era prototype. The focused regression test file is 129 lines. The original prototype was untracked in Git, so exact gross added/deleted counts cannot be reconstructed from a VCS diff. No dependencies were added or removed.

## Remaining limits and risks

- `phase3_2_validation_report.md` was absent, so Gemini should compare this handover and the explicit D1–D8 task list against the source report when available.
- Table geometry is intentionally bounded by validation limits; table transformation is atomic at the action midpoint rather than progressive per cell.
- Charts are generic line plots, not a full charting package. Group support covers descendant scale/color transforms, not arbitrary nested layout constraints.
- Movement fails with a staged layout error if no collision-free route fits; this is preferable to silently drawing an overlap. Callers can use that failure boundary for a future static-slide fallback, which is not integrated here.
- The presenter rectangle is reserved in the prototype layout, but audio/presenter synchronization and concurrent production load were not benchmarked.

## Reproduction commands

Run from the repository root in PowerShell:

```powershell
& .\backend\.venv\Scripts\python.exe -m unittest .\backend\tools\test_semantic_animation_stabilization.py -q
& .\backend\.venv\Scripts\python.exe -m py_compile backend/tools/semantic_animation_poc.py backend/tools/test_semantic_animation_stabilization.py
& .\backend\.venv\Scripts\python.exe backend/tools/semantic_animation_poc.py --topic "Binary Search" --narration "Compare the midpoint and narrow the search range." --duration 5 --output backend/runs/phase32_1/binary_search_stabilized.mp4 --spec backend/tools/semantic_animation_fixtures/binary_search.json
& .\backend\.venv\Scripts\python.exe backend/tools/semantic_animation_poc.py --topic "Data transformation" --narration "Clean and transform the table." --duration 5 --output backend/runs/phase32_1/power_bi_transform_stabilized.mp4 --spec backend/tools/semantic_animation_fixtures/power_bi_transform.json
```

## Gemini revalidation instructions

1. Review this handover and the actual source, fixtures, preserved regressions, and the original `phase3_2_validation_report.md` if supplied.
2. Run the commands above, then repeat each benchmark duration three times with the listed fixture and identical FFmpeg settings.
3. Inspect the supplied MP4s and representative frames for collisions, layering, cache invalidation, table visibility, chart bounds, labels, and presenter-safe margins.
4. Exercise the original regression JSON files and invalid specifications. Test live generation through Cerebras only when credentials/quota permit; report provider failures separately and do not enable Gemini billing.
5. Validate CPU/RAM under the intended machine and concurrent production load before making a production latency claim. No Phase 3.3 integration is included.

READY FOR GEMINI REVALIDATION
