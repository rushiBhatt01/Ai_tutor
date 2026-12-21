# Phase 5.4A native diagram implementation

Implementation on `wave2lip-integration`. Combined 5.3 and 5.4 testing and independent acceptance are pending.

## Rendering decisions and changes

| Production file | Functions and behavior | Lines added / removed |
|---|---|---:|
| `backend/functions/image/get_image_function.py` | `SlideCanvasRenderer.render_slide` reuses the adaptive zones, themes, label fitting and supporting cards. `_diagram_geometry` returns ordered rectangles and links. `_connector` clips directed arrows at rectangle borders and uses a shared gutter for concept-map branches. `get_image` uses independent cards for unspecified layouts. | 112 / 49 |
| `backend/slide_utils.py` | Extended the vocabulary used by `slide_layout` with two relationship layouts. | 2 / 1 |
| `backend/functions/image/generate_queries_function.py` | Updated the existing batched prompt in `generate_storyboard_slide_specs` to describe explicit relationships in existing table rows. | 1 / 1 |
| `backend/functions/visual/visual_renderer.py` | `_render_scene_concept_slide` presents unordered scene features as cards when a diagram lacks supplied nodes. Validated input continues through the existing merge. | 3 / 1 |

Production delta against the incoming working tree is +118 / −52, net +66. Added dependencies and production service calls both total zero.

- **Flowchart** uses a single row for short sequences, a column for short sequences beside media and two serpentine rows for five to eight steps. Input order determines arrow direction.
- **Cycle** places three to eight stages clockwise on an ellipse and closes the loop. Shorter lists become cards.
- **Concept map** places the declared central concept above a balanced row of related labels. Branches share an empty horizontal channel above the leaves. Semantic triples retain grouped reading order.
- **Cause-effect and architecture** use separate factual triples. Supply `table_rows` with header `["Source","Relation","Target"]` and up to five data rows. Header matching ignores case. Each row draws its verb between the named endpoints. Other headers fall through to ordinary comparisons and absent relationship data to independent content. The planner is responsible for factual accuracy.
- **Mixed media** uses the upper hero zone for standalone diagrams and a narrower upper-left diagram beside code or a reference. Supplementary information fits below. If both code and an image are present, the image occupies the small area left of the presenter. Existing card, equation and table branches continue to handle their own layouts.

## Graph and developer verification

The initial graph timestamp followed the previous renderer edit. The installed code-only Graphify refresh completed before architecture review. Incoming edges identified `get_image`, `_render_scene_concept_slide` and Phase 5.2 renderer tests. Source inspection confirmed the real call paths, dictionary-backed VisualSpec input and reuse of cached fonts, `fit_label` and contained reference placement. The post-edit source graph was refreshed. Graphify reported partial extraction in 68 files including vendored headers under temp and a CLI/skill version difference.

All four production modules compiled. One real fallback render produced `temp/phase5_4A/cycle.jpg`. Pillow decoded the 1280×720 JPEG. Visual inspection showed all eight lunar phases in clockwise order, visible arrows, readable labels and a clear presenter slot. The final concept-map gutter adjustment received a syntax check. Throughput and other diagram families await combined testing.

## Verification commands for Luna

Run the smoke reproduction from the repository root in PowerShell.

```powershell
$env:PYTHONPATH='backend'
$env:SEMANTIC_ANIMATION_ENABLED='false'
@'
from types import SimpleNamespace
from PIL import Image
from functions.visual.visual_renderer import _render_scene_concept_slide
path = "temp/phase5_4A/cycle.jpg"
scene = SimpleNamespace(narration="The visible phase changes as the Moon orbits Earth.")
_render_scene_concept_slide(scene, path, spec={"layout_type":"cycle","title":"Phases of the Moon","diagram_nodes":["New moon","Waxing crescent","First quarter","Waxing gibbous","Full moon","Waning gibbous","Last quarter","Waning crescent"]})
with Image.open(path) as im:
    im.load()
    assert im.size == (1280,720)
    print(im.format, im.size)
'@ | backend/.venv/Scripts/python.exe -X utf8 -
```

Run the existing regression and benchmark commands in the combined testing phase.

```powershell
$py = 'backend/.venv/Scripts/python.exe'
& $py -m pytest backend/tools/test_phase5_2_slides.py -q
& $py temp/phase5_2/bench.py phase54_combined
& $py -m pytest backend/tests backend/tools --continue-on-collection-errors -q
```

Exercise horizontal, vertical and five/seven/eight-step flows, three through eight cycle stages, two and seven concept-map leaves, complete and ambiguous relation rows, unordered fallback features, code plus reference, null fields and conflicting manifests. Cover all six adaptive card families and the existing equation and table cases. Inspect arrows on odd-row turns, label ellipsis in narrow media layouts, small reference labels, supporting-card density and the five-pixel presenter margin. Relationship rows render independently and repeated entities retain separate boxes. Long text remains subject to the existing logged overflow policy. Benchmark on matched hardware before drawing performance conclusions.
