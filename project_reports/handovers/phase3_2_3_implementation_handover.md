# Phase 3.2.3 Semantic Generation Reliability Handover

## Status

**PARTIAL IMPLEMENTATION.** Strict structured generation is enabled. Gemini's Phase 3.2.3 matrix measured 11/13 valid specifications and 10/13 end-to-end MP4s, below the 12/13 target. Follow-up fixes address the confirmed null-text regression and tighten the contract for table, edge and movement failures. The 13-topic matrix was not rerun after these edits.

## Root causes and fixes

- **Structured output mismatch:** Cerebras documentation lists `gpt-oss-120b` as supporting strict JSON Schema. The installed `cerebras-cloud-sdk` is version 1.91.0 and its `chat.completions.create` signature accepts `response_format` and `reasoning_effort`. An initial live request showed the actual endpoint rejected schema `const` fields, despite the documentation listing them as supported. Schema discriminators now use single-value `enum` fields instead. A live Cerebras request then succeeded with the schema.
- **Semantic failures:** The strict schema closes the vocabulary and requires each element/action field. Local validation still checks IDs, edge endpoints, pulse targets, move destinations, table rows, curve points, action timing and layouts, since JSON Schema cannot enforce references between generated objects. The prompt now uses one scalar `target` representation and includes concise examples for edges, highlight, move and pulse actions. Unsupported `point` is excluded.
- **Safe normalization:** A singleton action `target` list and a singleton legacy `targets` list normalize to their scalar form. Incomplete or null row/column pairs are removed to request automatic layout. No IDs, relationships, data or actions are invented or discarded.
- **Unnecessary structured retry:** `invoke_with_fallback()` now makes one attempt for structured-output requests before proceeding to its existing provider fallback. Non-structured Cerebras calls retain their previous retry behavior. This avoids resending identical unsupported schemas.

## Structured output compatibility

### Gemini revalidation follow-up

- Explicit JSON nulls for optional element/action text now normalize to empty strings. Explicit null transform colors are removed so the existing transform default applies; absent fields remain absent. This prevents the literal `None` from reaching Pillow while preserving omitted-label behavior.
- The prompt now specifies 2–6 rectangular table rows with 2–4 cells per row, forbids edge endpoints from referencing curves/paths/axes, and recommends grid/process layouts with only position-changing objects for multi-object movement. Cerebras strict-schema documentation says `minItems`/`maxItems` are unsupported, so local validation remains responsible for table dimensions.
- Gemini's 13-topic matrix measured provider/schema compatibility 13/13, first-shot spec validation 11/13, and first-shot MP4 generation 10/13. Failures were an undersized table, an edge referencing curve IDs, and a crowded merge-sort movement layout. All 11 live rendered outputs showed the null-text defect; the null fix now has offline unit and MP4 coverage, but those live outputs have not been regenerated.
- Gemini measured 3,495–3,514 input tokens per call (3,072 cached on 10/13), compared with 577–596 in Phase 3.2.2. The prompt has been updated, but the new live token footprint is unmeasured. Provider latency spikes of 50.260 s and 58.391 s were also reported; rendering time was about 1.1–1.4 s for successful scenes.
- The independent report recommended authorizing a targeted retry if single-shot reliability remains below target. The original task prohibits added calls/retries, so no retry was implemented. The full live matrix was not repeated after these prompt/normalization fixes.

Official Cerebras documentation lists `gpt-oss-120b` as supporting JSON Schema and `strict: true`, and documents `anyOf`, enums and nulls. It also distinguishes strict schema output from JSON object mode, which only guarantees JSON syntax. The local installed SDK supports the request fields. The endpoint’s rejection of `const` was handled by using enums, and the subsequent live request confirmed compatibility with this generated schema. Semantic references remain subject to local validation.

- [Cerebras Structured Outputs](https://inference-docs.cerebras.ai/capabilities/structured-outputs)
- [Cerebras Chat Completions API](https://inference-docs.cerebras.ai/api-reference/chat-completions)

## Modified files and functions

- `backend/tools/semantic_animation_poc.py`
  - `_semantic_output_schema()`, `_variant()`: closed strict schema, supported enum discriminators, required fields for actions/elements.
  - `_normalize_semantic_spec()`, `validate_semantic_spec()`: deterministic scalar target and incomplete-coordinate normalization before existing strict checks.
  - `generate_semantic_spec()`: passes strict `response_format`, preserves `max_tokens=4000` and `reasoning_effort="low"`, and reports provider and validation timing separately.
- `backend/functions/script/llm_providers.py`
  - `CerebrasDirectChatModel`, `get_chat_model()`, `invoke_with_fallback()`: pass through response format and GPT-OSS reasoning effort; do not retry a structured-output request after an error.
- `backend/tools/test_semantic_animation_stabilization.py`
  - Added schema, propagation, normalization, retry and failure-pattern regression checks; existing renderer regression checks remain in place.
- `backend/tools/semantic_animation_samples/phase3_2_3_tcp_smoke.mp4`
  - Live-generated demonstration artifact from before the null normalization follow-up; visually it contains the reported null-text regression.
- `backend/tools/semantic_animation_samples/phase3_2_3_null_fix_offline.mp4`
  - Offline fixture render with explicit null labels and transform color; verifies the normalized spec renders as H.264 at 1280×720, 25 FPS, 5 seconds.

No `_render_step_base`, cache, interpolation, layout, storyboard or production pipeline code was changed. No dependencies were added or removed.

## LOC and token comparison

- Source file: 1,214 LOC at the Phase 3.2.2 handover; 1,308 LOC now (**+94 LOC** for strict schema construction, normalization, timing and null handling). The stabilized rendering/layout algorithms remain frozen.
- Provider module diff: 30 lines added, 8 removed (**+22 net LOC**).
- Focused test module: 180 LOC at the Phase 3.2.2 handover; 286 LOC now (**+106 LOC**).
- The Phase 3.2.2 prompt text was not retained, so exact before/after token comparison is unavailable. Before the Gemini-driven prompt tightening, the sample prompt measured 1,403 characters / 311 tokens with `tiktoken`’s `gpt-4o`/`o200k_base` encoding; the updated prompt count has not been remeasured. The serialized schema is 8,841 characters / 2,209 tokens under that tokenizer; its strict-schema counted text (property names and enum/constant strings) is 1,481 characters, below Cerebras’ documented 5,000-character limit. Gemini measured request input at 3,495–3,514 tokens/call, including schema and provider accounting. These measures are not directly comparable; the existing wrapper does not expose provider usage metadata.
- `max_tokens=4000`, `reasoning_effort="low"` are retained.

## Checks and live results

- Focused suite: **21 tests passed**; Python compilation passed. The suite covers invalid references, invalid pulse targets, unsupported kinds, tables/curves, legacy specs, schema propagation and structured-request single-attempt behavior.
- The six named historical failure patterns are represented by local synthetic invalid-reference regressions: Dijkstra missing appear target; Photosynthesis, Database Transactions and DNA Transcription invalid pulse targets; Power BI missing dim target; Supply and Demand unsupported `point` kind. Each is rejected by strict validation. These are pattern tests, not the original generated payloads.
- The Phase 3.2.2 revalidation report and exact original failing payloads were not present in the repository. The Phase 3.2.3 revalidation report was supplied from Downloads. The six prior failure patterns remain synthetic reconstructions; the new 13-topic matrix findings are summarized above.
- First live probe found two compatibility issues during implementation: the endpoint rejected `const`, then a generated spec with incomplete grid coordinates failed layout validation. Those raw provider specs were not saved. After switching to enum discriminators and normalizing incomplete coordinates, the live TCP Handshake smoke succeeded.
- Successful live run: Cerebras `gpt-oss-120b`; provider time **2.670 s**; semantic parsing/validation **<1 ms** at three-decimal precision; CLI `llm_seconds` **17.714 s** including roughly 15 seconds cold startup/import overhead; render and encode **1.608 s**.
- MP4 verified with `ffprobe`: H.264, 1280×720, 25 FPS, 5.000 seconds. Path: `backend/tools/semantic_animation_samples/phase3_2_3_tcp_smoke.mp4`.
- During the first incompatible-schema probe, the pre-existing fallback reached Gemini and returned HTTP 429 quota exhaustion. The final successful run used Cerebras; no Gemini billing or credentials were changed.

## Remaining limitations

- The latest independent first-shot end-to-end result is 10/13, below the 12/13 target. No repeat calls or repair loops were added because the original task prohibits them. The report recommends authorizing a targeted retry only if single-shot reliability remains below target; that change requires revised task authorization.
- The original report and original failed live specs were not available locally, so regression coverage uses the named defect patterns and retained local fixtures.
- The current prompt token count is measured locally; exact historical prompt size and Cerebras-reported token usage are unavailable.
- Strict JSON Schema constrains shape and types, while ID relationships, numeric ranges, timing and layout validity remain enforced by local validation.
- Rendering performance and memory were not rebenchmarked because the rendering engine was not changed. Phase 3.2.2 reported all 12 warm configurations passing and 42.31 MB peak memory over 40 renders. Gemini also reported missing curve context in the final Gradient Descent frame; this remains unaddressed.

## Reproduction

From the repository root:

```powershell
python -m unittest backend/tools/test_semantic_animation_stabilization.py -q
python -m py_compile backend/tools/semantic_animation_poc.py backend/functions/script/llm_providers.py backend/tools/test_semantic_animation_stabilization.py
python backend/tools/semantic_animation_poc.py --topic "TCP three-way handshake" --narration "The client starts with SYN. The server answers SYN-ACK to acknowledge and synchronize. The client sends ACK, completing the connection handshake." --duration 5 --output backend/tools/semantic_animation_samples/phase3_2_3_tcp_smoke.mp4
```

## Gemini revalidation instructions

1. Independently verify the strict Cerebras request using the current model and SDK without changing credentials or billing.
2. Replay the six original failing payloads if available to Gemini; compare against the local synthetic pattern tests.
3. Run the required 13-topic first-shot generation matrix, recording provider failures separately from schema-validation failures and MP4 failures.
4. Confirm the TCP smoke MP4 metadata and visually inspect its educational sequence.
5. Recheck the Phase 3.2.2 performance and memory fixtures only if needed to confirm the unchanged renderer; no production pipeline integration is authorized in this phase.
6. Verify both the retained pre-fix live TCP artifact and the null-fix offline artifact; repeat the live 13-topic matrix after the prompt changes. Do not add a retry unless the task scope is revised.

**PARTIAL IMPLEMENTATION**
