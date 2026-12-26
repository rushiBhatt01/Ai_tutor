# Phase 7.6A.10 Groq model evaluation

**Verdict: FAIL at strict schema acceptance.** The Parcel Dispatch pilot returned HTTP 400 before generating slides. No follow-up topics were attempted. Retain semantic slides as experimental and default-off.

## Harness and model

The [isolated harness](../../temp/phase7_6a_10/probe.py) passed five offline MockTransport cases covering success, length truncation, missing content, HTTP error and missing usage. Before each completion it asserts the serialized model, low reasoning effort, temperature 0.2, 3000-token limit and the exact A.8 strict schema. It uses zero HTTP transport retries, preserves response bytes before parsing and creates unique directories. A hard in-process counter caps live completion attempts at four. The execution stopped at one.

Groq model discovery returned 200. The account listed openai/gpt-oss-20b and did not list the different-family Muse model. GPT OSS 20B was selected under the requested priority. Groq documents [strict structured output](https://console.groq.com/docs/structured-outputs) and [low reasoning effort](https://console.groq.com/docs/reasoning) for this model. No credentials were written to evidence.

## Parcel Dispatch result

One completion POST returned **HTTP 400 in 0.061 s**, with no usage or finish reason. Groq rejected the existing strict schema because the optional `layout_type` property in the none branch was not included in that object's required array. The exact error and schema path are in [response.bin](../../temp/phase7_6a_10/0/response.bin), with [request body](../../temp/phase7_6a_10/0/request.json) and [metrics](../../temp/phase7_6a_10/0/metrics.json).

No slides or semantic panels were generated. Normalization, factual grounding, presenter safety and local renderer timing are therefore not measurable. The other three topics and maximum-batch validation were not run. There were no provider fallback calls, retries or additional completion requests.

## Scope and next decision

Graphify check-update completed on wave2lip-integration with the existing CLI/skill version warning. A targeted planner, provider and validator query preceded the pilot. No production files or dependencies changed. A compatible Groq strict schema would require a separately reviewed schema change, potentially including nullable required fields. This evaluation did not redesign the shared schema.

The current candidate failed the first gate. Recommend closing the semantic feature as experimental rather than entering another automatic model-tuning phase. No E2E performance claim is supported.
