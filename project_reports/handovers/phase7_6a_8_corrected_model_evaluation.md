# Phase 7.6A.8 — Corrected model evaluation

**PASS for the four matched semantic panels.** Cerebras qwen-3.8-27b with explicit low effort enhanced 4/4 eligible scenes. All four enhancements were accurate. One supporting bullet added an ungrounded destination. Treat the result as a pilot and keep the feature experimental pending extended validation.

## Controls and evidence

On wave2lip-integration, Graphify check-update completed with the existing skill version warning. The manifest matched planner, Cerebras client and LLM provider source timestamps. The 2,133-node graph traced the planner and fallback interfaces. Direct source inspection confirmed the slide planner owns its provider sequence and the existing client filters effort to GPT OSS. No production source changed.

The [isolated probe](../../temp/phase7_6a_8/probe.py) reuses A.7's captured request and A.1's first four matched scene sets. It obtains the production prompt through a mocked completion, asserts schema equality, and checks the serialized body before sending. The Binary body matched A.6 except for model. Both flags start false and only the isolated planner and renderer enable semantic slides. The installed HTTP client sends once with zero transport retries. The production planner normalizes the captured content with provider access mocked. Image search is disabled. Each topic has a unique request.json, response.bin (original HTTP body), metrics.json and planned.json plus images. No credentials or request headers in evidence. Manual review unlocked each next topic. The harness refuses duplicate output directories, caps attempts at eight and stops a candidate after a failed gate.

Six offline MockTransport checks passed before spending credits. Cases covered valid JSON, length truncation, absent content, HTTP 429, missing usage and malformed choices. Each preserved the response body and status. An initial local directory creation error occurred before any POST. After fixing nested directory creation all six checks passed again. Raw bytes are written before decoding and metrics including finish and usage before message access.

The [official effort table](https://inference-docs.cerebras.ai/capabilities/reasoning) confirms low for Qwen and minimal for Inkling. The [strict output list](https://inference-docs.cerebras.ai/capabilities/structured-outputs) covers both. Two authenticated model-list GETs returned 200. Cerebras listed both candidates. Groq listed GPT OSS 20B and 120B, with Muse absent. Groq documents [strict support](https://console.groq.com/docs/structured-outputs). The alternative stage was unnecessary.

## Live primary results

Four completion POSTs out of eight allowed, all HTTP 200, strict schema, low effort, temperature 0.2, 3000 max tokens, finish stop. Zero retries, fallback calls, repairs or truncations. Six provider HTTP operations including model discovery. All 12 slides normalized from the primary. The disabled limit of 2400 was covered offline in A.5.

| Topic and rendered panel | Input | Completion | Reasoning | Other completion | HTTP seconds |
|---|---:|---:|---:|---:|---:|
| [Binary Search](../../temp/phase7_6a_8/qwen-3.8-27b/0/images/seg_1.jpg) | 1677 | 835 | 664 | 171 | 0.7581 |
| [Matrix](../../temp/phase7_6a_8/qwen-3.8-27b/1/images/seg_1.jpg) | 1695 | 916 | 706 | 210 | 0.7794 |
| [Power Query](../../temp/phase7_6a_8/qwen-3.8-27b/2/images/seg_1.jpg) | 1621 | 1092 | 907 | 185 | 0.8748 |
| [Cloud](../../temp/phase7_6a_8/qwen-3.8-27b/3/images/seg_1.jpg) | 1638 | 821 | 658 | 163 | 0.8459 |
| Total | 6631 | 3664 | 2935 | 729 | 3.2582 |

Median send-to-response time was 0.8127 s. A.6 GPT OSS 120B took 1.160 s for Binary including client setup and normalization, used 1690/261 tokens with 118 reasoning and chose none. A.7 default-high Qwen took 1.522 s for Binary, 1.831 s for Power Query and 1.929 s for Cloud. Reasoning usage was 2414, 2791 and 3000 respectively. Matrix timing was lost. The three corresponding low-effort HTTP observations were 0.764, 0.956 and 1.083 s shorter. Different timing boundaries and one observation per input limit comparison. No end-to-end inference is justified.

## Educational review

Visual inspection of all four production Pillow middle slides confirmed the following.

- Binary preserved −12, −3, 0, 19, 31 in order and highlighted 0 at index 2.
- Matrix preserved First and Second against X, Y, Z with rows [1,0,−1] and [2,−0.5,4]. The negative decimal sits at Second/Y.
- Power Query showed document → process → compute → table. Supporting text correctly identified blank Quantity rows and whole-number conversion. The phrase “to workbook” assumes a destination absent from the supplied narration. This needs review before rollout.
- Cloud showed client → network → compute → data_store with load balancer, worker and storage labels. The bullet correctly describes reading an object.

All four non-none emissions survived validation and rendered, giving 100% metadata validity and 4/4 coverage. All eight intro and summary choices were none. Across 12 decoded 1280×720 JPEGs the presenter interior (970,440)–(1215,655) had at most eight levels of variation per channel. All four visible instructional panels cleared the reserved region. The gate covers required content and semantic diagrams. Full copy grounding remains open.

Raw evidence lives under [Qwen low](../../temp/phase7_6a_8/qwen-3.8-27b/) in topic directories 0–3 in table order. Each includes the three production JPEGs. The retained requests contain the outgoing reasoning field. Inspect these files offline. Re-running the live probe requires a separate authorization and fresh evidence location.

## Fallback feasibility and next decision

Recommend extended verification of Qwen low on unseen inputs and maximum batches with disabled controls, factual review and matched timing. A separate routing phase should follow only after those checks. Neither an alternative model nor a production replacement was validated here.

For a future enabled-only change, scope the provider choice to backend/functions/image/generate_queries_function.py generate_storyboard_slide_specs. Reuse the existing prompt, _semantic_response_format, strip_markdown_code_fences and nested normalize. In backend/functions/script/cerebras_client.py generate_cerebras_completion the current GPT OSS condition at line 121 would omit Qwen effort. Forward low explicitly for the approved model only. Preserve disabled calls and keys. backend/functions/script/llm_providers.py get_chat_model and invoke_with_fallback illustrate existing provider handling but operate on other tasks. Avoid changing their global routing.

Use installed httpx with a single Groq completion and the same JSON contract only after an eligible primary failure such as unavailable credentials, timeout, quota, unusable JSON or required-content rejection. Check actual model access and schema acceptance in a separate approved phase. Bind every attempt to a shared monotonic deadline with explicit per-attempt timeouts and no SDK retries. Reserve time for existing Gemini and return the deterministic template when exhausted. A valid normalized slide batch ends the operation even with missing optional visuals. A three-provider chain can cost one extra call on a double failure. Require separate approval for that worst case or let Groq substitute for an unavailable primary within today's two-attempt limit. No routing changes made here.
