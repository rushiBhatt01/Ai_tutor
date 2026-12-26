# Phase 8.1 — Groq availability fallback architecture

**Plan for review.** Substitute Groq for the existing second Cerebras attempt only in eligible plain-text calls through `invoke_with_fallback`. Keep Gemini in its existing final slot. The scope and deadline tradeoffs below require approval before implementation.

## Current paths

Graphify check-update completed and its targeted query located the provider and planner functions. The graph manifest matched all six reviewed source files. Direct source inspection confirms:

| Caller | Format | Existing path |
|---|---|---|
| langgraph_pipeline.py:249,309 | Plain script text | invoke_with_fallback. Eligible for this proposal. |
| langgraph_pipeline.py:102 | JSON classification | Shared helper with json_mode. Excluded. |
| langgraph_pipeline.py:391,417 | Storyboard JSON or strict schema and existing repair invocation | Shared helper. Excluded. |
| create_script_function.py:156,201 | Direct text calls | Cerebras then Gemini outside the shared helper. Excluded from this initial phase. |
| create_storyboard_function.py | Direct storyboard and repair calls | Cerebras, Gemini and existing deterministic path. Excluded. |
| image/generate_queries_function.py | Batched slide JSON | Direct Cerebras then Gemini and deterministic slides. Excluded. |

The shared helper currently makes up to two Cerebras attempts when response_format is absent, then one Gemini attempt. That includes json_mode requests. Structured response_format requests get one attempt per provider. SDK transport retries are not currently explicitly bounded, so logical attempt counts alone do not establish HTTP counts. A failed storyboard validation can start an existing separate repair invocation. This proposal adds no invocation.

## Decision and attempt limits

In `backend/functions/script/llm_providers.py::invoke_with_fallback`, enter the substitution only when `GROQ_FALLBACK_ENABLED=true`, a nonempty `GROQ_API_KEY` exists, `json_mode=false`, `response_format is None`, and the first Cerebras attempt failed with a classified availability error. Replace attempt two, never append another slot. Successful primary exits immediately.

| Condition | Logical provider sequence, maximum |
|---|---|
| Primary succeeds | Cerebras once |
| Eligible availability failure and Groq configured | Cerebras once, Groq once, Gemini once |
| Groq disabled or key missing | Existing Cerebras twice, Gemini once |
| Empty response or permanent/configuration error | Existing handling, including the existing second Cerebras attempt |
| JSON or strict structured request | Existing handling unchanged |
| Groq fails | Continue to existing Gemini slot if configured and time remains |
| All fail | Preserve existing ValueError contract |

Treat HTTP 429 including quota, connection errors, timeout and transient 5xx as eligible. Map actual exception types from the installed Cerebras, OpenAI and LangChain layers. Unwrap only explicit causes with a bounded depth and recognize status codes without parsing secret-bearing strings. Schema errors, 400, authentication/authorization, invalid required content, empty responses and optional metadata omissions do not activate Groq. Existing empty and permanent-error behavior stays unchanged.

## Client, model and boundaries

The local environment has openai 2.54.0 and httpx 0.28.1. Neither is directly pinned in backend/requirements.txt. The installed OpenAI distribution declares httpx as a dependency, but a clean supported installation was not built in this audit. Verify clean resolution before relying on either transitive package. Existing `_DirectCerebrasChat` already formats LangChain messages and returns AIMessage. Prefer an opt-in Groq branch in the existing `get_chat_model` and reuse the installed OpenAI-compatible client and message conversion only where it can be done without changing Cerebras semantics. Avoid a parallel provider framework. Groq documents its [OpenAI-compatible endpoint](https://console.groq.com/docs/openai).

Use `openai/gpt-oss-120b` as the fixed initial Groq model. Phase 7.6A.8 recorded it in the account model listing. Groq documents low, medium and high effort, and lists $0.33 input / $0.71 output per million tokens on its published rate card. Model availability and actual account limits must be rechecked during the separately authorized live trial. [Model documentation](https://console.groq.com/docs/model/openai/gpt-oss-120b) · [Reasoning documentation](https://console.groq.com/docs/reasoning). Consider 20B only after separate quality and latency evidence.

Preserve roles, content, temperature and output cap from the original invocation. Map model IDs and endpoint independently. Pass a supported reasoning effort only when the caller supplies one. Do not pass a response schema for this scope. Configure `GROQ_FALLBACK_ENABLED=false` by default and reuse `GROQ_API_KEY`. Keep CEREBRAS_MODEL untouched. Never log credentials, authorization headers, raw provider exceptions or full sensitive prompts. Emit a concise provider and error-class code.

## Deadline and latency

Use a monotonic per-invocation budget for the **opt-in eligible plain-text path**. Give each active call an explicit timeout no greater than the remaining budget. Reserve a bounded portion for Gemini and skip an intermediate attempt when it cannot fit. Disable internal SDK transport retries on each bounded client and verify LangChain and Gemini transports independently. Preserve the existing Gemini slot only while budget remains. An overall timeout may stop Gemini if the deadline is already exhausted. Do not claim a hard deadline for a blocking client until measured.

There is no established current global deadline, so choosing exact budget values or applying a deadline to successful disabled-mode calls would alter behavior without baseline evidence. Establish baseline timing and compatible timeout controls before selecting numerical limits in implementation. With the flag off and for structured calls, preserve existing behavior. With the flag on, first-primary success incurs a configuration check. Failure-path time can vary, and no generation-time guarantee follows without matched tests.

## Scope

- Proposed production edit is `backend/functions/script/llm_providers.py`, its provider selection, existing direct client handling and `invoke_with_fallback`. Prefer existing environment handling and message types.
- Add focused tests in the existing provider test modules after locating their actual cases. Record exception wrapping and HTTP calls. Estimate +25–55 production LOC, subject to real client timeout integration. Dependency delta target zero.
- Keep langgraph_pipeline.py, direct create_script_function.py and create_storyboard_function.py, slide planner, semantic schema, renderer, cache and checkpoints untouched in the initial implementation. No new model stage, service or routing for invalid optional metadata.
- Existing Groq strict schema rejection remains separate. Do not send this semantic schema to Groq.

## Verification plan

Use mocked clients and fake monotonic time. Count calls at both logical and HTTP transport layers. Check primary success, 429, quota, timeout, connection error, 5xx, Groq success, Groq failure then Gemini success, missing credentials, disabled flag, all providers down, permanent errors, empty output, deadline exhaustion, and no reserved Gemini time. Confirm model, temperature, roles, content and output budget mapping. Check structured and json_mode paths remain unchanged. Exercise error wrapping and ensure secrets do not appear in logs. Verify no transport retries in the new bounded path. Compare disabled requests and output contract against current fixtures.

After offline success, seek separate authorization for a bounded live trial. Use matched prompts and count all completion and HTTP requests. Measure successful-primary latency and failure-path timings under matched conditions. Full tutorial performance requires matched end-to-end measurements.

## Graph and evidence

Branch wave2lip-integration at ec9d448 contains pre-existing unstaged and untracked Phase 7 work. Graphify check-update succeeded. Targeted provider query and manifest timestamps for the six inspected modules matched actual source. The CLI emitted the existing skill version warning. No graph refresh was required. Phase 7.6A.8 recorded Groq 120B and 20B as account-visible. No current inference or account request was made in this planning phase. Production changes and dependency additions are zero.
