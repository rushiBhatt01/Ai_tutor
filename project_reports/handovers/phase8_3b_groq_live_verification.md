# Phase 8.3B bounded Groq live verification

**CONDITIONAL PASS.** One matched plain-text pair completed successfully. This is preliminary provider evidence. Full tutorial timing and independent Gemini acceptance remain open.

## Preflight and scope

The Phase 8.3A.2 handover records 26 smoke and 60 provider tests passing, with no new broad regression failures. The redirect protections in llm_providers.py were present. Existing Cerebras and Groq credentials were available, and the actual Groq and semantic feature flags resolved false. The branch was wave2lip-integration. Graphify check-update and a targeted provider query succeeded. The llm_providers.py manifest timestamp matched disk. The existing CLI/skill version warning remains.

The isolated [probe](../../temp/phase8_3b/probe.py) enabled Groq only within its process. It capped dispatch before the transport call and accepted only one configured host per phase. It used the production helper for fallback and simulated the primary 503 locally. The harness stopped on a non-200 response or unexpected destination. No retry or Gemini recovery was needed.

## Actual results

| Measurement | Cerebras control | Groq fallback |
|---|---:|---:|
| Live completion POSTs | 1 | 1 |
| Host | api.cerebras.ai | api.groq.com |
| Model | gpt-oss-120b | openai/gpt-oss-120b |
| HTTP status / finish | 200 / stop | 200 / stop |
| Prompt / completion tokens | 106 / 166 | 106 / 146 |
| Reasoning tokens | 41 | 27 |
| HTTP time through body receipt | 0.504 s | 0.614 s |
| Full invocation wall time | 3.757 s | 0.663 s |
| Output characters | 563 | 530 |

Two live completion POSTs occurred in total, with no Gemini request. Groq HTTP time was 0.110 s higher, about 21.9% of the Cerebras control. The control was first and included cold local setup. The fallback wall time includes its own setup and simulated Cerebras failure. These boundaries do not isolate injected failure overhead and the pair does not establish statistical or tutorial generation-time parity.

Both requests used identical system and human messages, temperature 0.3 and a 4,000-token cap. No explicit reasoning effort was supplied, matching the existing plain script call. The bounded clients disabled retries and redirects. Recorded requests reached only the expected provider hosts.

## Content review

Both responses explain the sorted-input requirement, midpoint comparison and narrowing to the correct half. Both are relevant, factually correct for the supplied prompt, concise and complete. Both contain three sentences and stopped normally. They have no material repetition. They are stripped plain text with ordinary Markdown emphasis, suitable for the existing text-oriented script path in this limited check. No independent quality review has occurred.

## Evidence and limitations

Sanitized response bodies and complete generated text are in [control response](../../temp/phase8_3b/control-response.json), [Groq response](../../temp/phase8_3b/fallback-response.json), [control text](../../temp/phase8_3b/control.txt), [Groq text](../../temp/phase8_3b/fallback.txt), [request metadata](../../temp/phase8_3b/requests.json) and [timings](../../temp/phase8_3b/summary.json). No authorization headers or keys were saved.

No production files, dependencies or server configuration were changed. Gemini recovery was not exercised live because Groq succeeded. The 60-second client timeout is not a hard wall-clock cancellation guarantee. A clean dependency installation, broader topic quality, matched full tutorial performance and independent acceptance remain unverified.
