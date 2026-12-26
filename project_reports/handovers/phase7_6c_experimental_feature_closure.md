# Phase 7.6C — Semantic slide experiment closure

**Closed as experimental. Production integration and independent acceptance are deferred.** The working tree contains an opt-in implementation. The accepted local release remains the operating baseline. Keep both semantic switches off.

## Renderer and pipeline

The production Pillow path retains adaptive Gamma-style cards, stable native diagrams, presenter geometry and deterministic layout resolution. The optional layer supports indexed arrays, labelled rectangular matrices, large local icons, ordered process panels and central concept maps. The renderer can display correct structured inputs. The planner still has to select appropriate structures, supply required content and ground supporting copy.

- In `backend/functions/image/generate_queries_function.py`, `generate_storyboard_slide_specs` derives the layout from the explicit visual kind and supports legacy payloads. Required slide checks precede optional enhancement. Invalid optional metadata leaves the stable slide available. Invalid required copy or diagram structure can trigger the existing batch fallback.
- `semantic_visual.py::validated_visual` checks structure and exclusions. `draw_structure` and `advanced_semantic_visual.py::compose_panel` reuse existing Pillow geometry. `get_image_function.py::SlideCanvasRenderer.render_slide` and the visual worker reuse the same panels and presenter reservation. Local masks, prototypes and their licensing evidence remain part of the workspace.
- `backend/functions/visual/visual_routing.py` defaults both switches to false. The local environment plus backend/.env resolved both to false. SEMANTIC_SLIDES_ENABLED used its default and SEMANTIC_ANIMATION_ENABLED was explicitly false. The selected Cerebras model was `gpt-oss-120b`. This check covers the local checkout. Deployment configuration was outside scope.
- The existing batched planner uses 2,400 completion tokens disabled and 3,000 enabled for Cerebras and Gemini. Strict schema and low effort apply to the enabled compatible Cerebras model. The production path tries Gemini 2.5 Flash Lite on primary failure and ultimately returns deterministic slides. These values apply to slide planning only.
- Restricted image suitability continues through visual_routing.py. The worker preserves validated input precedence and optional manifest data. `visual_artifacts.py::visual_scene_fingerprint` and `visual_cache_key` separate modes. `pipeline/cache_utils.py::topic_cache_filename` and `find_cached_video` retain legacy disabled keys and isolate enhanced publications. The checkpoint manager and run format carry forward. Full recovery across every interruption point remains unverified. [Integration handover](phase7_5_semantic_visual_integration_report.md)

## Evidence and limits

| Historical check | Result and interpretation |
|---|---|
| [A.5 guarded verification](phase7_6a_5_offline_verification_report.md) | 97/97 passed in 21.02 s. Zero blocked external events. All 26 saved completions preserved required content and semantic metadata. Disabled arguments and prompt parity were checked offline. |
| [A.5 panel verification](phase7_6a_5_root_cause_hotfix.md) | Four actual Pillow panels rendered with correct data and presenter clearance. |
| [A.6 live run](phase7_6a_6_live_planner_verification.md) | The primary completed required copy and chose none on the eligible array. |
| [A.7 comparison](phase7_6a_7_model_comparison.md) | Inconclusive because the effort setting was omitted and one response was lost. |
| [A.8 corrected pilot](phase7_6a_8_corrected_model_evaluation.md) | Cerebras Qwen low enhanced 4/4 matched panels with 12/12 normalized slides. Power Query added an unsupported workbook destination. |
| [A.9 unseen validation](phase7_6a_9_extended_qwen_validation.md) | 2/3 attempted eligible topics enhanced. Parcel Dispatch selected an intro flowchart with no nodes and failed required normalization. The disabled warehouse control invented a deficit interpretation. The fourth topic and maximum 12-scene batch were never reached. |
| [A.10 Groq evaluation](phase7_6a_10_groq_model_evaluation.md) | One GPT OSS 20B HTTP 400 response. Generation never began. Model quality is unmeasured. |

Factual grounding, maximum-batch reliability and matched production end-to-end time parity remain unresolved. The developer evidence supports retention of renderer capability. It provides no release authorization for semantic planning.

## Proposed separate Groq availability phase

Start with disabled-mode plain script generation. Scope a future opt-in provider substitution to calls with an available retry slot. Preserve the existing Gemini final fallback and never call another model solely because optional semantic metadata is absent.

| Existing interface under backend/functions | Future work and bounds |
|---|---|
| script/llm_providers.py — get_chat_model and invoke_with_fallback | Reuse the message and response.content interface and the existing key resolution pattern. The loop allows two unstructured Cerebras attempts plus one configured Gemini attempt. Structured requests get one attempt per provider. The two-attempt limit here applies to Cerebras. Replace its second plain-text attempt with Groq only on eligible availability failure. Keep Gemini last. |
| script/langgraph_pipeline.py — existing invoke_with_fallback callers | Verify plain script, JSON and structured call sites independently. Count storyboard repairs separately and preserve current validation. |
| script/cerebras_client.py — resolve_cerebras_api_key, get_cerebras_client and generate_cerebras_completion | Reuse message construction conventions and existing model configuration. Keep provider keys and endpoints separate. The current effort guard is GPT OSS specific. |
| image/generate_queries_function.py — generate_storyboard_slide_specs, normalize and resolve_gemini_api_key | Direct planner has two provider slots total. Preserve Cerebras → Gemini → deterministic fallback. A third attempted completion would exceed the current cap. Only substitute Groq for a skipped primary if separately approved. |
| script/create_script_function.py and script/create_storyboard_function.py | Direct provider paths bypass the shared helper. Audit their explicit Gemini paths and existing storyboard repair limits before any broader rollout. |

The A.10 probe already exercised installed httpx with zero transport retries. Reuse it if available in the supported runtime. backend/requirements.txt currently relies on transitive installation for httpx. Verify clean-environment availability before selecting it. Resolve optional GROQ_API_KEY from the server environment. Send credentials only to the designated provider and redact headers and exceptions. Missing keys skip the provider. Keep current disabled prompts, primary model, temperature, output limits and response handling. Verify account access, model ID, supported reasoning fields and token parameter mapping before routing each request type.

Use a shared monotonic deadline and reserve the final Gemini slot. Pass remaining time to each transport, explicitly bound SDK retries and avoid stacking provider timeouts. Allow failover on connection errors, timeout, quota or transient service outage. Route invalid configuration and schema errors to the existing compatible path, avoiding repeated identical failures. Preserve deterministic fallback where available. Mock missing keys, 429, timeout, empty output, valid optional omission, actual HTTP counts, disabled parity and Gemini recovery before a separately authorized bounded trial.

### Strict schema compatibility

Groq rejected optional `layout_type` in the `none` branch because its required list omitted that property. The rejection occurred before inference. Keep this schema issue separate from availability routing. Exclude that strict contract from Groq until a separately approved compatibility test succeeds. [Saved provider rejection](../../temp/phase7_6a_10/0/response.bin)

## Workspace and graph

Verified wave2lip-integration at ec9d448 tracking origin/wave2lip-integration. Existing unstaged backend edits cover seven tracked files in image planning/rendering, pipeline media preparation and caching, visual routing, rendering and artifact identity. Untracked assets, semantic modules, test tools, prototypes, reports, sample media and temp evidence predate closure. The index was empty of staged changes. Preserve this scope when reviewing a future release.

Graphify check-update and a targeted planner, provider and renderer query read graphify-out/graph.json (2,133 nodes). The manifest matched source timestamps for the reviewed provider, routing, planner and renderer modules. No stale indexed backend/functions source was detected. The installed CLI reported a skill version warning. No refresh was needed. This phase changed only PROJECT_STATE.md, ARCHITECTURE.md and this report. Production LOC and dependency delta are zero. Verification used local source, configuration and prior reports. No live requests or new model experiments ran.
