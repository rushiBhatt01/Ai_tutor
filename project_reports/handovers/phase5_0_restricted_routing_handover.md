# Phase 5.0 Restricted Retrieval Handover

## Status

Developer verification is complete. The restricted routing policy is implemented and ready for independent Gemini acceptance. This is not a claim that image-retrieval acceptance has passed.

## Files and Functions

- `backend/functions/visual/visual_routing.py` — added `RESTRICTED_VISUAL_CUES` and applied it in `route_scene()` before honoring explicit external-image or semantic-animation selections. The route context now includes topic and `must_show` metadata.
- `backend/tools/test_phase4_4_retrieval.py` — added restricted-category, eligible-query, and provider-bypass regression coverage.
- No dependencies or new production modules were added.

The production change is approximately **18 net lines**. The routing tests add approximately **43 lines**. Existing unrelated working-tree changes were left intact.

## Routing Policy

The router first checks the combined topic, learning objective, concept, narration, visual query, headline, and required visual terms. Matching restricted content routes to Pillow before requested visual types are considered. The restriction therefore also overrides explicit `web_image`, `hybrid_image`, and semantic-animation requests.

Restricted cues cover scientific processes and reactions, cellular/microscopy content, anatomy, wafer/fabrication terms, abstract architecture and scalability, math plots, code/syntax, and analogy requests. Paired analogy requests remain excluded; a concrete physical example may retain external routing when the query asks for that object itself.

Other explicit, valid external-image requests continue through the existing route. Existing automatic routing for real-world subjects, physical equipment, motion, and technical diagrams is preserved, including Wikimedia-first provider selection downstream. No provider, ranking, cache, or retrieval-budget code changed.

The recovered `temp/phase4_7/task3_relevance_report.json` fixtures were replayed through `route_scene()` with image capability enabled. All 20 were classified: the chloroplast/photosynthesis, plant-cell mitosis, human-heart anatomy, oxygen-production, and silicon-wafer cases route to Pillow; concrete racks, engines, sockets, fiber equipment, oscilloscope, landforms, structures, and other physical references retain `web_image`/`hybrid_image` routing. This replay verifies routing only; it does not count or claim image retrieval success.

## Verification

Ran:

```powershell
python -m pytest backend/tools/test_phase4_4_retrieval.py backend/tests/test_hybrid_visual_engine.py backend/tests/test_image_providers.py -q
```

Result: **85 passed**, with two upstream SWIG deprecation warnings.

Coverage includes existing physical-photo and hybrid routing, math/code exclusions, analogy prefix/suffix behavior, unseen process/microscopy/architecture examples, and explicit image-type overrides. An integration-level test passed restricted web and hybrid scenes through the existing `get_image()` path with `IMAGE_SEARCH_ENABLED=true`; its mocked provider received zero `find()` calls.

No live retrieval benchmark or end-to-end tutorial was run, as requested. The 12-second retrieval budget was not changed.

## Configuration

After the focused tests passed, the existing local `backend/.env` setting remains `IMAGE_SEARCH_ENABLED=true`. Recommended CPU-only deployment values:

```ini
IMAGE_SEARCH_ENABLED=true
SEMANTIC_ANIMATION_ENABLED=false
_RETRIEVAL_BUDGET_SECONDS=12  # retain the existing implementation setting
AVATAR_MODE=static
```

Keep image search disabled in deployments that have not received this routing change. `AVATAR_MODE=static` remains required for CPU-only deployment. The semantic-animation flag continues to default off.

## Limitations

- Routing uses compact text cues, not semantic classification. Unseen phrasing may evade a restriction or match one conservatively.
- Some cue matches such as “reaction” or “division” can route an otherwise concrete scene to Pillow; this favors avoiding misleading external retrieval over retrieval coverage.
- This change prevents restricted scenes from reaching image search; it does not improve external image relevance for eligible subjects.
- Independent Gemini review and production acceptance remain outstanding.
