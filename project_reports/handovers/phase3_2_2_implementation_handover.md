# Phase 3.2.2 Final Stabilization Handover

## Status

**PARTIAL IMPLEMENTATION.** Core renderer fixes and offline checks are complete. Live generation did not meet the 12/13 end-to-end target, so the prototype is not ready for production integration.

## Defect resolution

- **Memory retention:** `_load_fonts()` now reuses font instances. The LRU caches have bounded sizes, including smaller raster caches, and font-size variants are derived from the shared font. This prevents each render from pinning fresh FreeType fonts. The existing `lru_cache` synchronization is retained.
- **Prompt/schema drift:** The generation prompt now documents required table rows, curve points, edge endpoints, action fields and references, distinct explicit grid cells, and the supported action forms. An action-form `pulse_arrow` is normalized into the renderer’s existing step field only after its edge reference validates. The validator remains strict.
- **Structured output:** The existing provider path requests JSON mode. The current Cerebras client maps JSON mode to `response_format={"type":"json_object"}`. No dependency or additional provider call was added.
- **Layout and movement:** Automatic placement resolves duplicate explicit cells deterministically, respects explicit row/column values where capacity permits, wraps process diagrams, and keeps horizontal circle/token collections on one row when they fit. Movement uses bounded candidate slots and cached orthogonal routes. If no valid destination or route fits, it returns a structured layout failure. Round Robin rendered from its retained live specification.
- **Visual correctness:** Circle sublabels now draw within their cached layer. Table highlighting is applied to the table border. Elements with an `appear` action start hidden, even when their element metadata says visible.
- **Existing capabilities:** Multi-series charts, dynamic bounds, table updates, group transforms, interpolation, presenter margins, lazy LLM imports, and FFmpeg cleanup remain in place.

## Modified files

- `backend/tools/semantic_animation_poc.py`
- `backend/tools/test_semantic_animation_stabilization.py`
- `backend/tools/semantic_animation_regressions/02_dijkstra.json`
- `backend/tools/semantic_animation_regressions/04_round_robin.json`
- `backend/tools/semantic_animation_regressions/07_photosynthesis.json`
- `phase3_2_2_implementation_handover.md`

The three QA-supplied specifications are preserved unmodified as regression inputs. No dependency manifests or production modules changed.

## Checks and measurements

- **Tests:** 16 focused unit tests passed, including circle sublabel pixels, table highlight border, duplicate Dijkstra coordinates, pulse action normalization, original failure specs, and the existing schema/state tests. Python syntax compilation passed.
- **Memory:** 40 sequential five-second `gradient_descent.json` renders in one process. Working set was 17.79 MB before the first render, 24.09 MB after render 5, 24.34 MB after 10, 27.07 MB after 20, 27.16 MB after 30, and 24.74 MB after 40. Peak working set was 37.06 MB. Cache sizes after the run were background 1, node layer 2/48, font-size variants 1/48, text-fit 94/256, text measurement 126/4096, and wrapping 92/4096. The table cache was unused in this chart fixture and remained 0/8.
- **Rendering:** All 12 benchmark configurations passed. Each configuration used three warm runs at 1280×720, 25 FPS, H.264. Maximum elapsed time by workload and duration was Binary Search 1.376/2.378/6.391 s, Dijkstra 1.090/1.986/5.427 s, Gradient Descent 1.516/2.868/8.128 s, and the ten-element multi-action scene 1.371/2.527/6.840 s for 5/10/30 seconds respectively. These are below the 2.5/5/15-second thresholds.
- **Live generation:** Exactly 13 Cerebras calls were used. Across the first ten attempts, 3 specifications validated, with no MP4 render attempted in that batch. The three focused calls for TCP, Round Robin and Gradient Descent produced 1 valid rendered MP4 and 2 validation failures. Round Robin passed. TCP had a missing action target and Gradient Descent had an edge missing source/destination references. Overall, 4/13 specs validated and 1/13 produced a live MP4. No Gemini request or billing change was made. No retries or manual repairs were performed.
- **Fixtures:** Offline Binary Search, Dijkstra, CPU scheduling, Power BI transformation, multi-series chart, the preserved Round Robin specification, and the prior Photosynthesis specification were exercised. Round Robin rendered at 1280×720, 25 FPS, H.264. Photosynthesis still reports a structured layout failure for at least one movement; it was not hidden by changing the fixture.

## LOC and performance comparison

The revalidation report measured Phase 3.2.1 at 1,214 renderer lines. The current source is 1,214 lines, with no net LOC change. The focused test module is 180 lines. No dependencies were added or removed. The 40-render mean for the five-second Gradient Descent workload was 1.542 seconds. The 12-config matrix above confirms no warm rendering target regression on those workloads.

## Remaining limitations

- Live schema reliability is below target. TCP and Gradient Descent still fail strict validation. Repair loops were not added, as requested.
- The previous Photosynthesis input can fail because no collision-free position exists within the safe region. The renderer reports a layout-stage failure instead of drawing an overlap.
- Duplicate explicit cells are assigned to adjacent available positions. There is no new semantic attachment relation for distance badges. Generated labels therefore need distinct cells or a `sublabel` on their node.
- The live check covers only the 13-call allotment. Some of the first ten attempts used the earlier compact prompt before the pulse-action normalization was added. The three priority topics were rechecked against the updated code. Comprehensive live reliability remains for Gemini.
- The Graphify artifact does not index `semantic_animation_poc.py`, matching the stated stale-index warning. Graphify confirmed no current symbol context for the prototype. Current functions and the retained regression specs were verified directly.

## Reproduction

From the repository root in PowerShell:

```powershell
& .\backend\.venv\Scripts\python.exe -m unittest backend/tools/test_semantic_animation_stabilization.py -q
& .\backend\.venv\Scripts\python.exe -m py_compile backend/tools/semantic_animation_poc.py backend/tools/test_semantic_animation_stabilization.py
& .\backend\.venv\Scripts\python.exe backend/tools/semantic_animation_poc.py --topic "Round Robin Scheduling" --narration "P1 uses a time slice and returns to the queue." --duration 5 --output backend/runs/phase322/04_round_robin.mp4 --spec backend/tools/semantic_animation_regressions/04_round_robin.json
```

The 40-render memory workload used `gradient_descent.json` repeatedly at five seconds, writing to the same output path. Benchmark summaries are saved in `backend/runs/phase322/benchmark_results.json`.

Benchmark samples and the retained generated specifications are under `backend/runs/phase322/`. These are local run artifacts.

## Gemini revalidation

Use the original Phase 3.2 and Phase 3.2.1 reports, then inspect this stabilization handover and source. Repeat the 40-render test and all 12 workload configurations. Inspect circle labels, table highlights, Dijkstra badges, duplicate-cell placement, Round Robin motion, Photosynthesis failure handling, and presenter margins. For live checks, use Cerebras only, do not repair generated specifications, and report invalid specs separately from provider failures. Verify all 13 requested topics before considering production integration.

PARTIAL IMPLEMENTATION
