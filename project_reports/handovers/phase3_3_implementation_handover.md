# Phase 3.3 Implementation Handover

## Status

**PARTIAL IMPLEMENTATION** — production routing, the opt-in storyboard contract, animation rendering, and static fallback are implemented. Focused checks pass. A live storyboard/TTS/Wav2Lip end-to-end run and matched production benchmark were not run, so generation-time acceptance remains for Gemini.

## Existing architecture and integration

Graphify was used to navigate the storyboard and visual pipeline. Its generated report is stale: it still lists retired Manim files and does not reflect the semantic renderer. Current sources were checked directly. The production flow remains storyboard generation → audio/image preparation → parallel audio-avatar and visual rendering → existing FFmpeg composition.

The integration keeps the semantic engine in the visual layer, writes scene video artifacts to the existing `image_videos/seg_N.mp4` path, and returns through the current manifest/pipeline contract. Existing static slides and image strategies remain available. If an animation scene fails, the renderer records a concise reason and uses the existing Pillow slide/video path for that scene.

## Storyboard and selection

- Added optional `Scene.animation_spec` metadata and `storyboard_response_format(include_animation=True)`, which combines the existing Pydantic storyboard contract with the semantic engine’s strict schema. The schema closes objects, requires declared properties, and removes unsupported size constraints.
- The LangGraph and secondary `create_storyboard()` paths send the schema and a short visual-selection instruction only when `SEMANTIC_ANIMATION_ENABLED=true`.
- The storyboard chooses `semantic_animation` only when motion/state changes help explain the scene. No topic-specific routing branches were added.
- Disabled by default. With the flag unset or false, the prior JSON-mode request and visual routing remain in use; no animation generation or animation rendering occurs.
- The existing storyboard request is reused. There is no per-scene `generate_semantic_spec()` call. Existing validation repair behavior remains unchanged.
- Cerebras strict JSON Schema is forwarded through the existing client/provider abstraction. The installed Cerebras SDK accepts `response_format`; the [provider structured-output documentation](https://inference-docs.cerebras.ai/capabilities/structured-outputs) describes strict JSON Schema support. No live provider request was made for this handover.

## Renderer and fallback

- Moved the 1,308-line semantic engine to `backend/functions/visual/semantic_animation.py`; `backend/tools/semantic_animation_poc.py` is a 15-line CLI/import compatibility shim. There is one renderer implementation.
- `visual_renderer.py` validates the optional specification, uses scene WAV duration, renders 1280×720 at 25 FPS/H.264, muxes the narration audio, and writes the normal scene artifact atomically.
- Animation scenes are rendered with one visual worker to limit concurrent animation encoders. Existing pipeline parallelism with audio/avatar generation remains.
- Missing/invalid specs, layout or movement failures, unsupported duration, rendering/FFmpeg errors, and missing outputs fall back to the existing Pillow slide path. Temporary/partial outputs are removed by the existing atomic-output and renderer cleanup paths.
- Animation duration is limited to 1–30 seconds by the prototype; scenes outside that range use static visuals. Word-level narration synchronization remains Phase 3.4.

## Files changed for integration

- `backend/functions/script/storyboard_schema.py`: optional animation field and strict combined schema builder.
- `backend/functions/script/langgraph_pipeline.py`: opt-in prompt/schema on the existing storyboard call.
- `backend/functions/script/create_storyboard_function.py`: same contract for the secondary storyboard path.
- `backend/functions/script/cerebras_client.py`: optional `response_format` forwarding.
- `backend/functions/visual/visual_routing.py`: opt-in strategy routing.
- `backend/functions/visual/visual_spec.py`, `visual_artifacts.py`: animation strategy, fingerprint and artifact compatibility.
- `backend/functions/visual/visual_renderer.py`: scene rendering, muxing, worker cap and static fallback.
- `backend/functions/visual/semantic_animation.py`: moved renderer, retaining validation, layout, cache, interpolation and CLI.
- `backend/functions/pipeline/create_audio_image_function.py`: request a static Pillow fallback slide for animation scenes.
- `backend/tools/semantic_animation_poc.py`: compatibility CLI/import shim.
- `backend/tools/test_semantic_animation_stabilization.py`: integration and regression checks.
- `phase3_3_implementation_handover.md`: this report.

No dependency was added or removed for Phase 3.3. The working tree already contained unrelated Phase 1/2 and prior Phase 3 changes; its aggregate Git diff cannot provide an honest Phase 3.3-only LOC delta. The engine was moved without copying its 1,308 LOC; the compatibility shim is 15 LOC. The production orchestration module is 434 LOC. No duplicate engine was introduced.

## Requests and token overhead

- Before/after storyboard request count: one normal storyboard request in either mode; no additional semantic-generation request per animation scene. Existing repair/fallback requests may still occur on validation failure.
- Feature disabled: existing prompt and JSON mode are preserved; no animation schema overhead.
- Feature enabled: local `o200k_base` tokenizer estimate for the combined schema is 2,719 tokens; the opt-in prompt text adds 69 tokens. The estimate is not provider-reported usage. Animation specifications add output tokens only for scenes selected for animation.
- No live LLM latency or usage data was collected. Standalone semantic generation previously measured about 3,550 input tokens; production combined-request usage has not been measured. Cerebras 50–60 second latency spikes remain an external provider limitation.

## Development checks and measurements

- `python -m unittest backend.tools.test_semantic_animation_stabilization -v`: **25 tests passed**. Covers semantic fixtures, schema shape, feature-off routing, one-call storyboard behavior in both storyboard paths, and static fallback after animation failure.
- `python -m py_compile ...`: passed for the modified Python modules and CLI shim.
- Offline mixed-visual smoke: four scenes (Binary Search, TCP Handshake, Power BI transformation, and a static definition) were accepted through the visual pipeline; no live LLM, TTS, or avatar calls were made. Temporary smoke artifacts were cleaned up.
- One local 5-second TCP fixture render plus audio mux: **1.828 seconds**, 38,210 bytes. This is a single component measurement, not a matched benchmark.
- Persistent sample: `backend/tools/semantic_animation_samples/phase3_3_integrated_tcp.mp4`; ffprobe reports 5.0 seconds, H.264, 1280×720, 25 FPS, yuv420p. It uses a semantic fixture and synthetic silent audio, not a generated tutorial.
- No full tutorial MP4 was generated. Edge TTS, Wav2Lip/avatar timing, final tutorial assembly, peak RAM, static-fallback latency, and matched end-to-end timing were not measured. Default-off preserves the current production path; enabled-mode generation-time acceptance is unverified.

## Reproduction

From the repository root in PowerShell:

```powershell
python -m unittest backend.tools.test_semantic_animation_stabilization -v
python -m py_compile backend/functions/script/cerebras_client.py backend/functions/script/create_storyboard_function.py backend/functions/script/storyboard_schema.py backend/functions/script/langgraph_pipeline.py backend/functions/visual/visual_routing.py backend/functions/visual/visual_spec.py backend/functions/visual/visual_artifacts.py backend/functions/visual/visual_renderer.py backend/functions/visual/semantic_animation.py backend/functions/pipeline/create_audio_image_function.py backend/tools/semantic_animation_poc.py
python backend/tools/semantic_animation_poc.py --topic "TCP handshake" --narration "The client sends a request and the server responds before the connection is ready." --duration 5 --spec backend/tools/semantic_animation_fixtures/tcp_handshake.json --output backend/tools/semantic_animation_samples/tcp_repro.mp4
```

To validate production selection, run the normal tutorial job once with `$env:SEMANTIC_ANIMATION_ENABLED="true"`, then again with it set to `false`. Compare storyboard request counts/tokens, scene manifest strategy and fallback reasons, Edge TTS duration, Wav2Lip duration, visual render duration, final assembly duration, total runtime, and peak RAM under matched inputs. Do not use the local fixture MP4 as evidence of a full tutorial run.

## Gemini revalidation

1. Verify default-off mode has no animation prompt/schema overhead and produces the existing static/image strategies.
2. With the flag enabled, inspect the single storyboard response and validate every `animation_spec` against the semantic validator. Confirm no separate LLM call occurs per scene.
3. Exercise mixed animation/static scenes and force invalid references, unsupported elements, exhausted movement slots, a duration over 30 seconds, and FFmpeg failure; confirm only the affected scene falls back and the final tutorial continues.
4. Inspect the final MP4 for 1280×720, 25 FPS, H.264, audio duration compatibility, presenter-safe positioning, and synchronized Wav2Lip composition.
5. Run matched enabled/disabled end-to-end benchmarks over the same topics and machine settings. Report provider latency separately from local render, audio, avatar and assembly time; include token usage and peak RAM.
6. Verify Phase 1 voice behavior, Phase 2 slide/image behavior, and cloud CPU-only compatibility remain intact.

Full end-to-end acceptance remains unmeasured.

PARTIAL IMPLEMENTATION
