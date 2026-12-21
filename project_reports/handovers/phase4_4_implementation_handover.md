# Phase 4.4 Implementation Handover

## Summary

Targeted changes address the confirmed routing, diagram preference, ambiguous-query, offline CLIP, JSON-response cleanup, cache validation, and repeated-query issues. No dependencies or provider calls were added. Semantic animation remains disabled.

The exact topic-plus-visual-feature query exposed a Commons limitation: its all-term search missed otherwise relevant diagram titles. Commons now searches the requested feature for long detailed requests and ranks candidates against the full original scene. Pixabay remains first for photographs. Strict CLIP and required-feature checks remain in force.

## Files and behavior

- `backend/functions/visual/visual_routing.py`: `route_scene()` now honors valid storyboard `web_image` requests without requiring membership in a physical-subject allowlist. Mathematical plots, code, syntax, abstract definitions, and paired analogies stay on Pillow. Existing hybrid routing remains.
- `backend/functions/image/image_providers.py`: `ImageSearchService.find()` selects Commons first for diagram requests, uses requested feature terms for Commons searches while scoring against the complete query, rejects weak stock metadata matches and unlabelled stock results when labels were requested, preserves meaningful topic context in topic prompts, and stops when a repeated/refined query adds no relevant terms. Provider JSON responses use `get_json()` and close on all paths. Accepted cache keys now include topic context and a new accepted-cache policy key, so old accepted records cannot skip the corrected checks. Candidate cache remains compatible.
- `backend/functions/image/semantic_visual_matcher.py`: `_load_model()` serializes initialization and uses Transformers' safe `weights_only=True` loading. Safetensors remain preferred online. Offline loading permits the library's safe format selection from the local cache. When installed Torch rejects safe legacy weights, the service reports a `ClipUnavailable` diagnostic and returns the normal retrieval failure for deterministic Pillow fallback.

The Phase 4.2 shared CLIP scoring, batch inference, rate limiting, lock scope, provider adapters, candidate budget, and image cache format are preserved. Six of the six formerly demoted physical examples plus unseen kiln, pottery, and valve examples route to image retrieval. The rejected pressure-cooker analogy routes to Pillow.

## Measured results

Five live developer lookups used fresh retrieval caches and the existing local CLIP snapshot. These are diagnostic samples, not an acceptance benchmark.

| Query | Before result | Corrected result | Cold lookup | Warm cache |
|---|---|---|---:|---:|
| Human heart chambers | General full-body anatomy artwork | Commons heart cross-section diagram | 5.18 s | 12 ms |
| Plant cell mitosis | Interphase onion-root image | Commons condensing chromosome micrograph | 3.93 s | 13 ms |
| Oxygen production in plants | Industrial factory | Leaf macro, without visible oxygen release | 6.40 s | 17 ms |
| Prism refraction | No archived baseline image | Commons ray-path diagram | 4.10 s | 13 ms |
| Server infrastructure | Correct Pixabay rack photo | Same subject and image class | 5.95 s | 15 ms |

Query construction retained the Photosynthesis context, preventing the previously observed German biogas facility. The selected leaf photo is relevant to plants and chlorophyll but does not demonstrate oxygen release. This case needs independent relevance review.

The controlled CPU tutorial replay used the same storyboard, archived candidate bytes, audio, presenter and FFmpeg settings. Baseline was 10.993 seconds and the corrected code replay was 10.209 seconds. This fixture replay reuses the archived image service and cannot establish the live retrieval impact or population-wide E2E performance. It produced a valid H.264 1280×720 30 FPS video with AAC audio at `temp/phase4_2/image42_replay_c8r7ts79/controlled_tutorial/final_video.mp4`.

An empty-result search using the archived “pressure cooker, volcano eruption” analogy is routed directly to Pillow before retrieval. The formerly problematic 39.16-second multi-provider lookup is therefore avoided for that tested storyboard intent.

Image comparison contact sheet: `temp/phase4_4/comparison.jpg`. New retrieved sample JPEGs and provider metadata: `temp/phase4_4/results/`.

## Offline CLIP

The installed runtime is Transformers 5.16.1 with Torch 2.5.1. Safetensors loading succeeded from the existing local snapshot. An offline legacy-weight-only cache fails safely with a clear message because this Torch build is rejected by Transformers' safety guard. No unsafe pickle loading was enabled and no model download was attempted. CPU execution is retained.

## Tests

Focused Phase 4.4 tests cover web-image routing and exclusions, topic-aware query construction, diagram provider order, weak Pixabay feature fallback, response closure, cache topic separation, safe offline fallback, and failed searches. Full selected suite result: **169 passed, 3 failed, 2 collection errors, 30 subtests passed**.

Failures/errors are existing environment or working-tree issues outside this retrieval change:
- Three storyboard tests depend on Cerebras/Gemini response expectations and ran against live configured Cerebras credentials.
- `test_cache_lookup_refactor.py` imports the absent legacy `backend/functions/cache_utils.py`.
- `test_pipeline_storyboard_integration.py` imports the absent legacy `split_script_into_smart_chunks`.

No Phase 4.4 test failure remained.

## Change size and dependencies

Production changes: **3 files, about 75 net lines added**. Focused regression coverage: `backend/tools/test_phase4_4_retrieval.py`. No dependencies added or removed. No production LLM/TTS or additional search stage.

## Reproduction

```powershell
$env:HF_HUB_OFFLINE = "1"
$env:IMAGE_SEARCH_ENABLED = "true"
$env:SEMANTIC_ANIMATION_ENABLED = "false"

backend/.venv/Scripts/python temp/phase4_4/bench.py results

backend/.venv/Scripts/python -m pytest backend/tools/test_phase4_4_retrieval.py backend/tests/test_image_providers.py backend/tests/test_semantic_visual_matcher.py -q
```

The cold-run benchmark requires the existing local CLIP snapshot and configured image-provider credentials. Warm runs reuse accepted-image cache entries. For offline model verification, the report's exact runtime produced an explicit `ClipUnavailable` diagnostic due to Torch 2.5.1 safety policy.

## Gemini revalidation

Independently inspect `temp/phase4_4/comparison.jpg` and image metadata, and run the original Phase 4.3 14-subject set plus unseen diagrams, ambiguous biology queries, physical subjects, mathematical plots, and the pressure-cooker analogy. Measure cold and warm retrieval separately against Phase 4.2 with matched inputs. Confirm no weak or misleading image is counted as successful, verify six formerly demoted subjects route to retrieval, inspect all provider JSON response closure paths, and re-run the backend regression suite under isolated mocked LLM credentials. Keep `SEMANTIC_ANIMATION_ENABLED=false`.

Phase 4.4 implementation is ready for independent review. Production acceptance is not claimed.
