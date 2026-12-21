# Phase 5.34C.1 content-aware layout correction

Implemented on `wave2lip-integration`. The single requested reproduction passed. Focused regression and independent acceptance are pending.

## Cause and correction

In `backend/functions/image/get_image_function.py`, `SlideCanvasRenderer.render_slide()` previously sent six bullets and six table rows through `supporting()` as twelve separate cards. Two columns created six rows in the 225 px strip. Fourteen-pixel gutters and 16 px total text padding left approximately 10 px per label. The accent guard prevented a drawing exception, but `fit_label()` still had to ellipsize even short bullets. Stage numbering survived sanitization.

Production delta for this correction is +32 / −6 lines, net +26. Dependencies, additional service calls and pipeline stages added are all zero.

- For native diagrams, group explanations separately from ordered table rows, supplementary relationship labels and the optional equation. Keep a bullet that exactly duplicates a detail only in the detail group. Single groups retain the existing supporting cards.
- Use `_grid()` for two panels in `BOTTOM_STRIP`. Reserve the smaller strip when both code and reference media are present. The local `line_heights()` measures wrapped text through cached `fit_label()` at the available width. Each line block receives its measured height plus spacing and a share of unused space.
- When either group exceeds the strip height and the media slot is free, stack the groups in `LEFT_MAIN` and move the native diagram to `RIGHT_TOP`. Existing diagram geometry handles that space.
- If a group still overflows, equal row allocations preserve a place for every item. The existing fitter can shrink to its 12 px floor, log an overflow warning and display an ellipsis. Very long labels and simultaneous media still need inspection. Supplementary table rows use inline separators, so columns can vary in alignment.

## Verification

Python compilation passed. The real Pillow draw calls included all 20 expected entries in [mixed.jpg](../../temp/phase5_34C1/mixed.jpg). Full-resolution inspection confirmed the eight-step serpentine flowchart, six complete explanations and six rows including the header. All labels were readable without ellipses, and the presenter area was clear. This example exercised the two bottom panels. The stacked alternative and mixed-media limits await Luna verification.

Graphify's initial index postdated the incoming renderer. The targeted `SlideCanvasRenderer` query identified both `get_image()` and `_render_scene_concept_slide()`. The code refresh after editing completed with 4,865 nodes and 8,482 edges. The refreshed JSON postdates the renderer.

## Luna verification

Run from the repository root in PowerShell. First reproduce the same slide.

```powershell
$env:PYTHONPATH='backend'
@'
from pathlib import Path
from unittest.mock import patch
from PIL import Image, ImageDraw
from functions.image.get_image_function import SlideCanvasRenderer
out=Path("temp/phase5_34C1/mixed.jpg")
out.parent.mkdir(parents=True, exist_ok=True)
nodes=["Collect","Validate","Clean","Sort","Group","Count","Review","Publish"]
bullets=["Save the raw input","Confirm field types","Remove empty values","Sort by region","Count each group","Review the result"]
rows=[["Region","Count"],["North","12"],["South","15"],["East","10"],["West","14"],["Central","11"]]
with patch.object(ImageDraw.ImageDraw,"text",autospec=True,side_effect=ImageDraw.ImageDraw.text) as calls:
    SlideCanvasRenderer().render_slide("Regional totals","KEY_CONCEPTS",bullets,layout_type="flowchart",diagram_nodes=nodes,table_rows=rows,save_path=str(out))
drawn=[c.args[2] for c in calls.call_args_list]
expected=nodes+bullets+[" | ".join(r) for r in rows]
assert all(v in drawn for v in expected), drawn
with Image.open(out) as im:
    im.load()
    assert im.size==(1280,720)
print(out,len(expected),"complete text entries")
'@ | backend/.venv/Scripts/python.exe -X utf8 -
```

Then run the focused checks.

```powershell
backend/.venv/Scripts/python.exe -m pytest backend/tools/test_phase5_2_slides.py backend/tools/test_semantic_animation_stabilization.py::SemanticAnimationStabilizationTests::test_visual_pipeline_falls_back_to_static_when_animation_fails -q
```

Check all four diagram label cases with the original assertions. Exercise long wrapped bullets, six three-column rows plus an equation, exact duplicates, and occupied media slots. Inspect the stacked diagram labels and five-pixel presenter margin. Verify irreducible overflow is visible and logged. The separate reference-corner coordinate assertion remains assigned to Luna.
