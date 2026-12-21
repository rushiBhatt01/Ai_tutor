# Phase 5.3A adaptive layout handover

Implementation on `wave2lip-integration`. Phase 5.3B testing and independent acceptance are pending.

## Production changes
Counts compare against the working files at the start of 5.3A, including the previously accepted 5.2 edits.

| File | Functions and decisions | Added / removed |
|---|---|---|
| `backend/slide_utils.py` | Shared layout vocabulary and `slide_layout()` guard for missing, unknown or malformed names | 9 / 0 |
| `backend/functions/image/generate_queries_function.py` | `generate_storyboard_slide_specs()`, nested `normalize()` and deterministic fallback. The existing batch prompt now distinguishes independent points, simple ordered steps and dated milestones. Fallback uses scene facts and required labels without inferring links from query words. | 14 / 31 |
| `backend/functions/image/get_image_function.py` | `_layout()`, `_grid()` and `SlideCanvasRenderer.render_slide()` with local `draw_label`, `cards` and `supporting` helpers | 119 / 50 |
| `backend/functions/visual/visual_renderer.py` | `_render_scene_concept_slide()` falls through blank/null titles to the override or scene and uses steps/narration when no usable bullets remain. Ordered layouts never inherit chronology from unordered `must_show`. Validated-spec merge precedence is unchanged. | 16 / 13 |

Total +158 / −94, net +64 production lines. No new dependencies, calls, stages or changes to routing, animation defaults, audio or composition. Existing cached fonts, `fit_label()`, Pillow and `ImageOps.contain` remain in use.

## Selection and geometry
- Code and reference media use the split layout. Existing explicit diagrams with nodes and equations retain their drawing routines. Two-column comparisons become paired cards with aligned rows. Three columns retain the table. Explicit comparison cards can also show paired statements.
- Generic content becomes `title_visual` for short introductions (up to four bullets and three labels), `summary_cards` for conclusions, or `comparison_cards` for two comparison statements without nodes. Other independent content uses `concept_cards`. Explicit `process_steps` and `timeline` use numbered cards and milestone tracks respectively, in supplied order. No sorting or invented dates.
- Mode A places primary cards above the presenter and supporting points below on the left. Mode B pairs a left stack with a right visual and optionally a short final callout. Mode C uses the full safe left area for dense cards, switching to a single column for bullets over 95 characters. Grid rows share available width with 14 px gutters. Content ends at y=415 or x=945 around the unchanged presenter slot [965,435,1220,660].
- Limits remain eight nodes, six bullets and six rows. Very long labels can still trigger the logged ellipsis fallback. A single visual slot prioritizes media over structured content. Existing concept-map connector crossings and cycle geometry remain for 5.4.

## Developer check
Syntax and imports passed. One fallback render produced `temp/phase5_3A/smoke.jpg` (1280×720 JPEG). Inspection confirmed six milestones in order, the scene title replacing null, two narration sentences replacing whitespace-only bullets and a clear presenter slot. No timing or regression verdict was collected.

To reproduce that one check from the repository root, run

```powershell
$env:SEMANTIC_ANIMATION_ENABLED='false'
@'
import sys
sys.path.insert(0, "backend")
from types import SimpleNamespace
from PIL import Image
from functions.image.generate_queries_function import generate_storyboard_slide_specs
from functions.visual.visual_renderer import _render_scene_concept_slide
scene = SimpleNamespace(on_screen_text="A day at the weather station", narration="Record the temperature at regular intervals. Compare the readings from morning to evening.")
path = "temp/phase5_3A/smoke.jpg"
_render_scene_concept_slide(scene, path, spec={"title":None,"bullets":["  "],"layout_type":"timeline","diagram_nodes":["06:00 Sunrise","08:00 Morning","10:00 Late morning","12:00 Noon","14:00 Afternoon","18:00 Evening"]})
with Image.open(path) as im:
    im.load()
    assert im.size == (1280,720)
    print(im.size,im.format)
'@ | backend/.venv/Scripts/python.exe -X utf8 -
```

## Phase 5.3B verification
Run from the repository root in PowerShell. The following tests and benchmark were deliberately deferred.

```powershell
$env:SEMANTIC_ANIMATION_ENABLED='false'
$py = 'backend/.venv/Scripts/python.exe'
& $py -m pytest backend/tools/test_phase5_2_slides.py backend/tools/test_semantic_animation_stabilization.py::SemanticAnimationStabilizationTests::test_visual_pipeline_falls_back_to_static_when_animation_fails -q
& $py temp/phase5_2/bench.py phase53b
& $py -m pytest backend/tests backend/tools --continue-on-collection-errors -q
```

Add coverage for all six new families through normalization and both rendering paths. Check 1–8 labels, five/seven-item wrapped rows, six long bullets, paired versus three-column six-row data, fallback with null and whitespace fields, conflicting manifests, edge-labeled references, equation and code panels. Inspect reading order, callout placement, clipping, empty areas and the five-pixel presenter margin. Compare the six-slide mean with the 85 ms target on matched hardware. The old benchmark alone does not exercise all new families.
