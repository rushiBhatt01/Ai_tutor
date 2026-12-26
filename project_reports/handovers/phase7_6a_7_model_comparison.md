# Phase 7.6A.7 model comparison

**Verdict: INCONCLUSIVE.** Cerebras Qwen produced a correct Binary Search panel, then the observed Power Query and Cloud completions exhausted the 3000-token limit. The Matrix response was lost to a harness error. This run does not establish the four-scene gate. Keep the feature experimental and default-off. Do not add production routing on this evidence.

## Provider and model findings

Both Cerebras and Groq keys were present, and each account's model-list endpoint returned HTTP 200. No key values were printed or stored. Targeted source search found no Groq integration under backend/functions. Current slide planning calls Cerebras and then the existing Gemini fallback. The isolated evaluation used the installed httpx client. There were zero production changes or new dependencies.

| Candidate | Official support and evaluation |
|---|---|
| Cerebras qwen-3.8-27b | Listed by the account. Strict schema accepted on the first response. Four completion attempts were made. |
| Cerebras inkling-2-small | Listed in the [Cerebras catalog](https://inference-docs.cerebras.ai/models/overview) and its [strict output documentation](https://inference-docs.cerebras.ai/capabilities/structured-outputs). Not tested after Qwen passed Binary Search. |
| Groq meta-models/muse-spark-open | [Strict mode supported](https://console.groq.com/docs/structured-outputs), with [enterprise access](https://console.groq.com/docs/model/meta-models/muse-spark-open). Account access was not separately recorded. Not tested. |
| Groq qwen/qwen3.8-27b | [Strict mode supported](https://console.groq.com/docs/structured-outputs). Not tested after Qwen passed Binary Search. |
| Groq openai/gpt-oss-120b and 20b | Official documentation lists [strict support](https://console.groq.com/docs/structured-outputs). Not tested under the requested selection order. |

Cerebras publishes [model-specific quotas](https://inference-docs.cerebras.ai/support/rate-limits). Groq publishes [developer plan limits and prices](https://console.groq.com/docs/models), including Qwen at $0.80 input and $4.00 output per million tokens. Actual account quota and billing rates were not retrieved. Muse pricing is contact sales. Cerebras per-model prices were not reliably captured, so actual cost cannot be calculated.

## Actual results

| Topic | HTTP | Finish | Input / completion / reasoning tokens | Wall time | Outcome |
|---|---:|---|---|---:|---|
| Binary Search | 200 | stop | 1689 / 2554 / 2414 | 1.522 s | Required content and strict schema passed. Array values -12, -3, 0, 19, 31 and focus index 2 matched. Intro and summary had no enhancement. |
| Matrix | Unknown | Unknown | Unknown | Unknown | One completion was attempted. The harness raised KeyError while reading response content and did not persist that response. No retry was made. |
| Power Query | 200 | length | 1633 / 3000 / 2791 | 1.831 s | Truncated JSON. Local deterministic fallback rendered. No semantic panel. |
| Cloud | 200 | length | 1650 / 3000 / 3000 | 1.929 s | Message had no content. Harness raised KeyError after saving the response. No semantic panel. |

**Method limitation.** The candidate harness removed reasoning_effort rather than setting the requested lowest supported value. [Cerebras documentation](https://inference-docs.cerebras.ai/capabilities/reasoning) states Qwen defaults to high and supports low and none. The large reasoning usage and truncations therefore reflect this incorrect setting. These are valid observations of the requests actually sent, not a fair assessment of Qwen with low reasoning. The requested no-retry rule was respected. Four completion attempts total, two model-list GETs and zero Gemini requests. The Matrix HTTP status and usage cannot be reconstructed from the saved output.

The identical saved production prompt, schema, 3000-token cap and Binary storyboard were reused. Follow-up prompts were produced by the same planner with the matched historical storyboards. Normalization used the production planner with a mocked provider response and Gemini disabled. The successful Binary result was rendered through get_image and visually inspected. [Binary slide](../../temp/phase7_6a_7/cerebras_qwen-3.8-27b/images/seg_1.jpg) shows the correct highlighted zero and the presenter region is clear. Other completed samples use the stable fallback.

[Binary raw request and response](../../temp/phase7_6a_7/results.json) · [Power Query response and rendered fallback](../../temp/phase7_6a_7/followup.json) · [Cloud raw response](../../temp/phase7_6a_7/last_response.json) · [Evaluation harness](../../temp/phase7_6a_7/evaluate.py) · [Follow-up harness](../../temp/phase7_6a_7/followup.py).

No candidate met the 4/4 gate. Binary primary enhancement was 1/1. Across the four attempted scenes, one successful enhancement was observed and Matrix is unknown. Semantic validity across all four responses cannot be calculated because Matrix evidence is missing and two responses were incomplete. A small sample and network-only timing cannot demonstrate tutorial generation-time parity.

## Routing assessment

A future Cerebras → Groq → Gemini chain is technically feasible through the existing OpenAI-compatible HTTP interface, but it would add a production provider integration and could add inference requests and latency on failures. It must never call Groq merely because valid optional metadata is absent. No production routing was implemented. The stable disabled-mode pipeline and deterministic fallback remain the safe release choice.

If the owner authorizes a new bounded experiment, use the verified lowest Qwen effort, capture every response before processing and separately evaluate four matched scenes before considering a minimal routing phase. This recommendation is not an acceptance result.
