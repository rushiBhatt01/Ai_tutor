# Phase 7.1 — Semantic Visual Slide Architecture Audit

**Status** — Audit complete. Prototype and integration require approval.

## Recommendation

Add an optional, bounded semantic layer to the existing Pillow slide renderer. Start with a small set of local Tabler icon masks and two native structures: an indexed strip and a rectangular grid. Enrich the existing process and relationship diagrams by decorating their labels and reusing their connectors. Add tree and explicit graph geometry only if the first prototype clears quality and performance gates. Keep the current layout, routing, and renderer as the fallback.

The icon set is a versioned asset collection. The application needs only Pillow to composite ready-to-use masks. Reuse the existing batched slide planner to suggest icon roles and, where the scene supplies enough information, a small structured diagram. Keep the same call topology and output budget. The extra prompt and drawing work carry a real performance cost that must be measured before enabling the feature.

## Release checkpoint and Graphify

- The checked-out branch is `wave2lip-integration`. The Phase 6.3 release commit `df5417f8a40b983509458ca1362d4f7190ded121` is in its history. Local HEAD and the branch fetched by `git ls-remote` both reported `ec9d448c1fb961bbc175b1f7d9d8e2bd801ca4a9` during this audit. The tracked worktree was clean before the audit. Local generated samples and `temp/` were present.
- The installed Graphify `check-update .` exited 0. The manifest timestamps matched the inspected planner, renderer, helpers, and integration source. It still listed report paths from before Phase 6.3, so the local index was refreshed with `graphify update . --no-cluster`. The update reported 277 extracted files, 1,738 nodes and 3,861 edges. A second freshness check exited 0. The existing package `0.9.53` / skill `0.17.1` warning remains. This was a code extraction. Historical documents were read from their current paths.
- Targeted Graphify queries located the planner and both rendering paths. After refresh, `path "create_audio_image" "render_slide"` found the inferred worker hop through `get_image` and then `SlideCanvasRenderer`. The source confirms the worker submission. `explain "_validated_visual_specs"` and `explain "_slide_render_data"` located the validation and fallback boundaries. The planner and renderer exchange data through their caller and manifest, which the direct graph path between them did not resolve.
- Phase 5.6 independently passed renderer and native diagram checks within its overall **CONDITIONAL PASS**. Its recorded evidence includes 15 focused tests, 17 deterministic fixtures, seven unseen fixtures plus one fallback, and an 8.6/10 visual assessment. Its scene timing checks recorded deltas of at most 41 ms. The Phase 5.34D report in this checkout contains only `CHECK_PERSIST`. The historical Phase 5.34D 67.78 ms render mean is recorded in project state. Use a new paired run at the released commit as the performance comparator. [Release record](../release/phase6_3_release_report.md) · [Phase 5.6 acceptance](../validation/phase5_6_final_acceptance_report.md) · [Project state](../../PROJECT_STATE.md)

## Current pipeline and reuse

| Existing component | Finding and proposed reuse |
| --- | --- |
| `storyboard_schema.py` and `langgraph_pipeline.py` | Scenes carry identity, narration, intent and visual requirements. The routed `VisualSpec` envelopes capture target media properties and currently start with a query in `input_data`. Keep this schema and the current storyboard request. |
| `generate_storyboard_slide_specs()` | One logical batched slide-planning operation with Cerebras, its existing Gemini fallback, and a deterministic concept-card fallback. The parser enforces scene IDs and normalizes titles, up to six bullets, eight nodes, six table rows of at most three cells, and equations. Integrate semantic hints here. An invalid optional field should be discarded independently so it cannot send a valid batch down the provider fallback path. |
| `create_audio_image()` and `get_image()` | The normalized fields are copied explicitly into `chunk_queries`. The image worker renders while TTS runs. `get_image()` passes the fields to `render_slide()`, embeds approved references, and persists selected fields, provenance and the slide hash to `visual_manifest.json`. Carry the optional extension through that same mapping. |
| `visual_renderer.py` | A matching scene fingerprint and file/hash allow reuse of a prepared slide. `_slide_render_data()` starts with `VisualSpec.input_data` and fills gaps from a matching manifest. `_render_scene_concept_slide()` uses the same Pillow renderer. Forward optional metadata in this path as well. Invalid or unmatched legacy data still gets the existing scene-based fallback. |
| `SlideCanvasRenderer` and `slide_utils.py` | Reuse palette, safe text, cached fonts, `fit_label()`, grid, label drawing, diagram geometry, connector clipping, and reference containment. Native flows, cycles, concept maps, and explicit relationship rows already exist. Existing fitting and overflow behavior supplies the baseline. The current comparison branch is capped at three columns and cannot represent a general matrix by itself. |
| `semantic_animation.py` and `visual_spec.py` | Animation already models labelled objects, groups, tables, edges, paths, plots and highlights. Its validator and connector routing show how to bound identities, endpoints and layout. The timeline, frame caches, fixed animation bounds, FFmpeg encoding and private helpers are coupled to animation. Reuse the concepts and shared slide typography. Consider extracting a small pure geometry helper only after demonstrating identical behavior. The existing search/sort and traversal traces can supply facts when already available in a fixture. Static rendering does not need to generate traces. |
| `visual_routing.py` and image adapters | Routing and attribution belong to the existing pipeline. Local icons are Pillow content. They give no new eligibility for image retrieval. Reuse already validated imagery and keep its provenance separate from bundled icon notices. |

## Icon and SVG options

| Library | Useful properties | Decision |
| --- | --- | --- |
| Tabler Icons | Consistent outline glyphs for technology, science, communications and processes. Upstream publishes SVG and PNG formats. MIT notice is straightforward for a curated subset. | First choice. Pin one upstream revision, check each chosen glyph and keep its source path and notice with the derived assets. [Tabler source](https://github.com/tabler/tabler-icons) · [MIT license](https://github.com/tabler/tabler-icons/blob/main/LICENSE) |
| Lucide | Consistent outline style and standalone SVG sources. ISC license plus MIT notices for identified Feather-derived icons, including some relevant technology glyphs. | Strong alternative if representative glyphs communicate better. Retain the applicable notices by asset and use one family throughout a deck. [Lucide source](https://github.com/lucide-icons/lucide) · [Lucide licenses and exceptions](https://github.com/lucide-icons/lucide/blob/main/LICENSE) |
| Bootstrap Icons | Standalone SVGs under MIT. The catalog includes outline and filled forms. | Viable alternate subset. Select a consistent style if adopted. [Bootstrap Icons catalog](https://icons.getbootstrap.com/) · [MIT license](https://github.com/twbs/icons/blob/main/LICENSE) |

| Rendering approach | Dependencies, compatibility and expected CPU cost |
| --- | --- |
| Small pinned raster set | Convert trusted SVGs to alpha masks offline on an asset preparation machine, or use upstream PNG if the chosen files and sizes fit. Store masks at fixed display sizes with a source manifest and full notices. Windows and Linux use the existing Pillow path. Bounded icon loads and alpha pastes are the expected costs. No vector renderer is needed on a generation host. |
| CairoSVG at runtime | CairoSVG is LGPL licensed and depends on native Cairo via its Python stack, including CSS/XML support. Linux and Windows are supported with different native setup requirements. Cold parsing/rasterization and packaging effort make it unnecessary for a fixed icon set. Offline conversion remains viable after approval. [CairoSVG documentation](https://cairosvg.org/documentation/) · [Upstream packaging metadata](https://github.com/Kozea/CairoSVG/blob/main/setup.cfg) |
| resvg at runtime | MIT or Apache-2.0. Static SVG rendering via a Rust library, C library or CLI. A worker would need a compatible binary or binding for each target OS and architecture. CLI startup or integration overhead needs measurement. Suitable as a development-side converter if available. [resvg upstream](https://github.com/linebender/resvg) |
| Custom SVG interpretation in Pillow | The standard Pillow format list provides PNG support. A custom SVG path parser would introduce conversion logic for curves, strokes, joins and transforms. Maintenance and visual risk outweigh the savings. [Pillow supported formats](https://pillow.readthedocs.io/en/stable/handbook/image-file-formats.html) |

Keep the asset pack to roughly 12 role icons and at most two fixed sizes per role. A 96×96 one-byte alpha mask occupies about 9 KiB decoded, before object overhead. A bounded in-process cache can key on asset role and size, retaining masks rather than every theme-colored variant. Actual compressed bytes and decode times belong in the prototype results.

## Recommended visual specification

Add one optional field, `semantic_visual`, inside a normalized slide record. Keep the existing scene ID, title, bullets, layout, nodes, rows and equation. Use a versioned tagged union with a single visual per scene. The first prototype can consume fixtures with this shape.

```json
{
  "version": 1,
  "kind": "array",
  "items": ["12", "18", "24", "31"],
  "focus": [2]
}
```

| Kind or role | V1 shape and teaching use | Scope |
| --- | --- | --- |
| `icons` | Up to three `{slot, index, role}` entries. `slot` is `bullet` or `node` and `index` is zero-based in the normalized list. Draw the icon beside its existing text label. | First prototype |
| `array` | A single ordered strip of 2–8 supplied string cells, with visible zero-based indices when the teaching context calls for indexing. Up to two focus indices. | First prototype |
| `matrix` | Rectangular 2–4 by 2–4 string cells. Optional row and column labels of matching lengths and up to two focus coordinates. Reuse fitting and cell styles from the table branch. | First prototype |
| Process and cycle | Existing ordered `diagram_nodes` and layout types, with optional icon roles. Existing timeline badges and process arrows keep their current meaning. | Existing geometry |
| Database and network | A database is a role glyph beside a labelled entity. A network is an explicit relation between labelled entities. Reuse the current Source/Relation/Target table path for simple diagrams. | Existing geometry |
| `tree`, `graph` | Future variants with 2–8 labelled nodes, short unique IDs, and up to eight declared edges with endpoints and optional short labels. Tree requires a connected acyclic rooted structure with one parent per non-root. Graph edges explicitly specify direction. A bounded deterministic layout may decline dense or crossing cases. | After prototype |

The initial role vocabulary is `data_store`, `compute`, `client`, `network`, `document`, `table`, `process`, `time`, `measure`, `experiment`, `energy`, and `decision`. Resolve each role through a fixed registry to a local mask. Use existing text, rounded boxes, grids, branches and arrows to teach the relationship. A glyph marks a role and carries no independent claim. Unknown or unhelpful roles can be omitted.

Validation is deterministic. Cap optional metadata at 1 KiB UTF-8 per scene and apply strict field, length, cardinality and index limits. Treat labels and cells as plain text of at most 32 characters each, subject to measured fit. Preserve cell order, signs, and meaningful zeroes. Validate both freshly planned metadata and metadata loaded from a saved record. Resolve attachment indices after the same sanitation and deduplication used at draw time, or drop an attachment whose target no longer maps unambiguously. Reject unsupported versions, invalid shape geometry, duplicate references, unknown endpoints, and paths or URLs in role fields. Accept no model-supplied SVG, coordinates, code or arbitrary filenames. For invalid data or an infeasible layout, omit the enhancement and render the accepted spec. An unavailable single mask can be skipped independently.

## Planner and composition

Add the compact role list and one conditional example to the current slide planner prompt. Ask for an optional enhancement only when it explains a fact already present in the scene, such as an explicitly given sequence, matrix or labelled entity. Prefer references to existing labels. Preserve a complete baseline slide in every reply. Keep the current 2,400-token response cap on both providers and the existing retry/fallback behavior. Measure output completion and fallback rates for long batches because the optional bytes can displace required baseline content. Gate this prompt change behind a default-off prototype flag after the offline renderer prototype passes. With no metadata or the flag off, take the exact baseline render path.

Use the existing 1280×720 rectangles. Reserve the presenter rectangle at `(965,435)–(1220,660)` and honor the existing gaps. Allocate `TOP_HERO` to the teaching diagram when space permits. Place a compact diagram in the left panel when a reference or code already occupies `RIGHT_TOP`. Keep the reference in its current containment slot and use `BOTTOM_STRIP` or `RIGHT_BOT_SAFE` for supporting content according to existing rules. Add an icon only if the label still fits at the baseline size. A primary semantic diagram may replace a redundant native representation only when it conveys the same facts and relationships. Keep supporting bullets, code, formulas, factual rows, lesson order and reference provenance.

Use a single composition pass. Preflight text, cells, connectors and icon bounds against the available panel and actual presenter footprint. Drop decorative icons first, then decline the optional diagram if meaningful text or the media would lose space. Missing photography uses the established fallback. Keep the existing JPEG, FFmpeg, cache lookup, checkpoint, reference image and animation behavior. The feature flag for animated scenes stays `SEMANTIC_ANIMATION_ENABLED=false`.

## Architecture comparison

These are estimates of added production lines, excluding assets and tests. No timing was measured in this audit.

| Option | Educational coverage | Estimated LOC and dependency cost | Expected latency change |
| --- | --- | --- | --- |
| Native shapes only | Strong on exact structure. Limited entity recognition for technical or abstract subjects. | 120–230 LOC, Pillow only | Small bounded drawing cost |
| Existing renderer plus native shapes and local icon masks | Strong on exact structure and role recognition. Keeps the accepted layouts and both rendering entry points. | 160–300 LOC, no runtime dependency, up to 24 raster masks | Extra prompt tokens when enabled and small bounded drawing/decode work |
| Existing renderer plus runtime SVG | Same instructional coverage for fixed icons, with arbitrary sizing. | 210–380 LOC, converter/binding or binary plus native/support dependencies | More cold rendering and packaging variability |
| Separate SVG or browser compositor, or animation-frame reuse | Can express dense diagrams. Would require porting layout and presenter constraints and validating a second text/rendering path. | 350–700+ LOC and either browser/native integration or deeper coupling to the animation engine | Highest startup and regression risk |

## Future change map and prototype

| Exact repository path | Proposed change after approval |
| --- | --- |
| `backend/functions/image/semantic_visual.py` | New small helper for the closed vocabulary, normalization, asset lookup and bounded strip/grid drawing. |
| `backend/assets/semantic_icons/` | New licensed mask subset, `LICENSE` and `sources.json` with upstream revision, file mapping, conversion metadata, and size. |
| `backend/functions/image/get_image_function.py` | Add the final optional renderer argument, fit and draw through existing slots, and persist normalized metadata in the existing manifest. |
| `backend/functions/visual/visual_renderer.py` | Forward the optional field through the existing fallback. Keep fingerprint and artifact checks. |
| `backend/functions/image/generate_queries_function.py` | Extend the current prompt and normalize the optional field behind the default-off switch after offline acceptance. |
| `backend/functions/pipeline/create_audio_image_function.py` | Carry the normalized optional field from each planned slide into its existing render entry. |
| `backend/tools/test_phase5_2_slides.py` | Extend focused tests for fallback parity, absent metadata, image coexistence and presenter bounds. Add a small `backend/tools/semantic_visual_fixtures/` set only if needed for reproducible comparison. |

1. Build deterministic fixture pairs against Phase 6.3. Try icon decoration, indexed strip and matrix using existing fit helpers. Use at least one already-approved reference image. Begin with the first four production/asset paths above and offline fixtures.
2. Compare baseline and embellished 720p slides blind across algorithms, science, business/data, and networks. Include dense labels, a matrix with negatives and zeroes, an ordered process, a wide code sample, an attributed reference and a summary that should remain undecorated. Inspect the presenter-composited frame too.
3. After the offline gate passes, wire the current planner prompt and transport. Replay captured responses and malformed optional payloads, including a long batch near the existing token cap. Verify matching-scene manifest recovery, missing assets, older records, a cache hit, provider fallback, and exact off-path parity.
4. Consider graph and tree geometry only for cases the current relation renderer cannot express. Defer any runtime rasterizer or alternate layout engine unless evidence shows the fixed catalogue is insufficient.

## Acceptance gates before enabling

- **Visual** — Preserve 100% of the supplied instructional values, order and required relationships in the fixture set. Zero presenter overlaps, reference clipping, ambiguous links or new text truncation relative to the baseline. Check equations, code and comparison rows as well as the new visuals. Review at 720p and at typical inline player size.
- **Educational** — On at least 12 paired, independently reviewed scenes, target a median of at least 8/10 and a median gain of at least one point on scenes selected for enhancement. Score factual fidelity, how clearly the visual explains the relationship, and legibility. Reject an enhancement that merely adds decoration or creates a misleading association.
- **Fallback and compatibility** — Disabled and absent-data fixtures match the baseline slide pixels on the same host. Invalid metadata, unavailable masks and incompatible panels still produce valid baseline slides. Routing, attribution, checkpoints and cache hit behavior match current behavior. Existing focused renderer and offline pipeline checks show zero new regressions on Windows and CPU-only Linux. Verify unchanged scene sync against the accepted 41 ms scene-delta reference.
- **Performance** — Use paired cold/warm measurements with identical inputs, route, assets, host, TTS settings and cache state. Record icon decode/composite, slide-render median and p95, planner token/latency, batch completion and retries, then both media preparation and end-to-end wall time. Use enough matched runs to characterize noise before interpreting differences. Gate on zero reproducible wall-time increase at median or p95 and zero additional LLM/TTS/image calls or stages. Track memory and asset size separately. Keep the flag off if a real increase is found or results remain inconclusive.

The audit used source inspection, existing acceptance evidence and upstream library documentation. It did not render a prototype, install dependencies, or measure a candidate. The next decision is approval of the bounded offline prototype.
