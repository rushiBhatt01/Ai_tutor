# Phase 3.3.1 Storyboard Stabilization Handover

## Status

**PARTIAL IMPLEMENTATION**. Storyboard token configuration, native Gemini schema fallback, and visual-selection guidance are updated. Unit tests and live storyboard/scene-render checks pass. A complete Edge TTS + Wav2Lip + final tutorial run was not performed; Power BI remained static in the final live smoke, so independent validation is still needed.

## Root causes and fixes

1. **Cerebras completion exhaustion:** both storyboard entry points requested 3,500 completion tokens and omitted the GPT-OSS reasoning effort, which defaulted to medium. The observed Binary Search request spent 2,573 of 3,500 completion tokens on reasoning. A shared `storyboard_generation_options()` now returns 6,000 tokens and `reasoning_effort="low"` only when semantic animation is enabled. Static mode remains at 3,500 with no reasoning override. The direct Cerebras client forwards reasoning effort only for GPT-OSS models.
2. **Gemini discarded the Cerebras schema:** the shared fallback now binds Gemini's native `response_mime_type="application/json"` and `response_json_schema`. The direct Gemini fallback in `create_storyboard()` sends the same JSON schema through `GenerateContentConfig`. Current LangChain Google and Google GenAI docs support these interfaces, and installed versions accepted the storyboard schema locally (`langchain-google-genai 4.1.3`, `google-genai 1.56.0`). No billing settings were changed. If Gemini cannot construct or use the schema, the existing provider/storyboard fallback returns the deterministic static storyboard; no animation-specific retry was added.
3. **Weak visual-selection directions:** shared opt-in guidance now names the selection fields and asks for narrated process/algorithm transitions with related elements and meaningful actions. It keeps definitions and summaries static, tells the model to mark initially hidden elements `visible=false` before `appear`, and prohibits invented table rows or numbers. No topic-specific routing was added.

## Modified files and functions

- `backend/functions/script/llm_providers.py`: added shared `storyboard_generation_options()`; `get_chat_model()` now binds Gemini to the supplied JSON Schema; existing one-attempt-per-provider behavior for structured output remains.
- `backend/functions/script/cerebras_client.py`: `generate_cerebras_completion()` forwards optional `reasoning_effort` for GPT-OSS.
- `backend/functions/script/storyboard_schema.py`: shared `STORYBOARD_ANIMATION_GUIDANCE` text.
- `backend/functions/script/langgraph_pipeline.py`: `generate_storyboard()` uses shared token/effort settings and guidance for both initial and existing repair requests.
- `backend/functions/script/create_storyboard_function.py`: `create_storyboard()` uses the same settings and schema for Cerebras and Gemini fallback.
- `backend/tools/test_semantic_animation_stabilization.py`: configuration, provider binding, fallback, and disabled-mode checks.
- `backend/tools/semantic_animation_samples/phase3_3_1_tcp_handshake.json`, `phase3_3_1_power_bi.json`, `phase3_3_1_gemini_fallback.json`: live storyboard responses for review.
- `backend/tools/semantic_animation_samples/phase3_3_1_gemini_fallback_mp4/seg_0.mp4`, `seg_1.mp4`, `seg_2.mp4`: scene renders from Gemini fallback output.

No dependencies were added. The renderer, layout, animation engine, audio generation and Wav2Lip code were not modified.

## Token configuration and consumption

| Request | Input tokens | Completion/output tokens | Reasoning tokens | Result |
|---|---:|---:|---:|---|
| Previous Binary Search, animation on | 4,436 | 3,500 | 2,573 | Truncated; Cerebras fell back to Gemini |
| New Binary Search smoke, animation on | 4,232 | 1,376 | 605 | Valid 4-scene storyboard; one valid animation scene |
| New TCP smoke, animation on | 4,213–4,230 | 571–948 | 228–297 | Valid; latest output contains a valid four-step handshake animation |
| New Power BI smoke, animation on | 4,217–4,248 | 517–816 | 169–449 | Valid; latest output stayed static |
| Previous Binary Search, animation off | 729 | 2,236 | 1,504 | Static baseline from the Phase 3.3 revalidation report |
| Forced-fallback Gemini request | 454* | 2,869 | not reported | Valid 3-scene storyboard with 3 valid animation specs |

*Gemini usage metadata may omit tokens used to represent the response schema. The previous Cerebras failure and current live requests used different generated script text, so these are observed results, not a strictly matched A/B token benchmark. Disabled-mode tests confirm the animation prompt/schema is omitted and the existing 3,500-token setting remains.

The centralized configuration is bounded at 6,000 completion tokens. Cerebras `gpt-oss-120b` supports `reasoning_effort` values `low`, `medium`, and `high`; its completion limit includes reasoning tokens. Sources: [Cerebras chat completions API](https://inference-docs.cerebras.ai/api-reference/chat-completions), [Cerebras reasoning](https://inference-docs.cerebras.ai/capabilities/reasoning), [LangChain Google structured output](https://python.langchain.com/docs/integrations/chat/google_generative_ai/), [Google GenAI JSON Schema output](https://github.com/googleapis/python-genai/blob/main/README.md).

## Request counts and live checks

- **Six live Cerebras HTTP requests** across the requested Binary Search, TCP Handshake, and Power BI smoke cases (including re-runs after prompt clarification). Each returned on its first provider request; no Cerebras truncation or repair occurred.
- **One live Gemini HTTP request** during the forced-fallback test. The Cerebras failure was injected locally before an HTTP request, then the existing provider fallback made exactly one Gemini request. Gemini returned a valid storyboard and all three semantic specs passed `validate_semantic_spec()`.
- Total observed live provider requests: **7** (6 Cerebras + 1 Gemini). There was no per-scene semantic generation call. No Gemini billing configuration was changed.
- Binary Search latest token-config smoke: one animation scene, valid schema, 1.545 seconds provider latency.
- TCP Handshake with the revised guidance: one animation scene with six related elements and four sequential appear actions; semantic validation passed. The earlier TCP run remained static, illustrating generation variability.
- Power BI: latest run returned three static scenes. An earlier draft response used two tables and a no-op appear; it was not retained as the final sample. The final response avoids fabricated rows and numbers. Meaningful Power BI animation is therefore not demonstrated yet.
- Animation disabled: unit checks show the prior JSON mode, 3,500-token budget, no reasoning override, and no animation schema/prompt. No additional live disabled request was made.
- The forced fallback plus Gemini output is recorded in the JSON sample above. All three scene MP4s are H.264, 1280×720, 25 FPS and match the requested 14-, 18-, and 20-second synthetic-audio durations. They are scene artifacts with silent synthetic audio, not complete voiced tutorial outputs.

## Development checks

- `python -m unittest backend.tools.test_semantic_animation_stabilization -v`: **30 tests passed**.
- `python -m py_compile` passed for all modified Python modules and the focused test file.
- `git diff --check` passed; only existing line-ending warnings were reported.
- Local SDK schema construction/binding passed without a network request. The one actual Gemini fallback request also completed successfully using native structured output.
- Renderer performance and memory were not re-benchmarked because renderer changes were explicitly out of scope.

## Remaining limitations

- No full final tutorial MP4 with Edge TTS and Wav2Lip was generated for this stabilization task; voice/avatar/assembly behavior is therefore not newly re-verified here. Phase 3.3 revalidation had previously exercised those paths.
- Power BI remained static in the final smoke. It had no concrete table values in the supplied narration, so the prompt correctly prohibits inventing them; a later source script with explicit before/after rows is needed to demonstrate animated table updates.
- Narration-to-animation timeline duration remains unsynchronized. The Phase 3.3 report noted a short animation freezing for the remainder of a long scene; synchronization is explicitly deferred to Phase 3.4.
- Provider latency remains variable. Local storyboard calls in this smoke ranged below four seconds; this does not predict future 50–60 second service spikes.

## Reproduction and Gemini revalidation

From the repository root:

```powershell
python -m unittest backend.tools.test_semantic_animation_stabilization -v
python -m py_compile backend/functions/script/llm_providers.py backend/functions/script/cerebras_client.py backend/functions/script/langgraph_pipeline.py backend/functions/script/create_storyboard_function.py backend/functions/script/storyboard_schema.py
```

Review the live JSON samples in `backend/tools/semantic_animation_samples/`. For independent acceptance, test feature-off and feature-on with matched scripts, verify one storyboard request per successful call and count provider fallback attempts separately. Confirm first-shot valid semantic JSON for Binary Search and TCP, evaluate Power BI using explicit narrated before/after data, verify Gemini schema fallback without changing billing, and run a full tutorial to inspect voice/avatar composition and final duration. Keep animations opt-in until that matched full-pipeline check passes.

PARTIAL IMPLEMENTATION
