# Phase 8.3A.2 — Final Groq offline regression

**PASS for the applicable offline gates.** The redirect failures are resolved. The broad suite remains red on three documented historical issues. Live verification and independent acceptance remain pending.

## Reproduction

On wave2lip-integration, HEAD ec9d448 plus the existing uncommitted hotfix, ran the [8.3A.1 PowerShell commands](phase8_3a_1_provider_security_hotfix.md#luna-verification) from the repository root. Each process received dummy credentials and false Groq, semantic slide and animation flags. Only isolated mocks exercised enabled behavior. All three guarded runs reported zero blocked external socket events.

| Run and raw log | Passed | Failed | Collection errors | Deselected | Seconds |
|---|---:|---:|---:|---:|---:|
| [Original smoke](../../temp/phase8_3a_2/smoke.txt) | 26 | 0 | 0 | 28 | 24.30 |
| [Maintained providers](../../temp/phase8_3a_2/providers.txt) | 60 | 0 | 0 | 0 | 25.38 |
| [Broad offline](../../temp/phase8_3a_2/broad.txt) | 346 | 1 | 2 | 0 | 31.88 |

The broad run additionally passed 30 subtests. No skips or expected failures were reported. The focused runs overlapped and their durations are for reproducibility only. The provider and broad runs retained one ChatOpenAI warning about passing reasoning_effort through model_kwargs. The captured value remained correct.

The [8.3A baseline](../../temp/phase8_3a/broad-regression-final.txt) had 324 passes. Four recovered redirects plus 18 added tests account for all 22 additional passes. No new regression appeared. Pytest exited 1 because of the same historical issues.

- test_chunk_id_alignment.py calls the removed generate_image_queries API at line 20.
- test_cache_lookup_refactor.py loads the absent backend/functions/cache_utils.py at collection.
- test_pipeline_storyboard_integration.py imports the removed split_script_into_smart_chunks at collection.

## HTTP and security

Reviewed the [transport assertions](../../backend/tools/test_phase8_3a_groq_fallback.py#L414) and ran them without changes. Counts below are per mocked case. The single original request and matching destination establish that the redirect target received neither payload nor credentials.

| Isolated 307 adapter | Original POSTs | Redirected requests | Replayed prompts | Forwarded credentials |
|---|---:|---:|---:|---:|
| ChatCerebras | 1 | 0 | 0 | 0 |
| ChatOpenAI targeting Cerebras | 1 | 0 | 0 | 0 |
| Direct Groq | 1 | 0 | 0 | 0 |
| Gemini | 1 | 0 | 0 | 0 |

Same-host 301/302/303/307/308 cases, including a retry-requesting header, produced one Cerebras POST and one independent Gemini recovery POST in each mode. No Groq request or repeated Cerebras POST occurred. Direct Cerebras, direct Groq and Gemini rejected same-host 307 in one POST each. Disabled Cerebras and Gemini each rejected a cross-host 308 in one request. Synthetic markers stayed out of tested stdout, stderr, logs and final ValueError. Gemini used its own x-goog-api-key header. Cerebras and Groq used their own bearer credentials.

Primary success bypassed Groq. Bounded 503 recovery used exactly three POSTs in Cerebras, Groq, Gemini order. Each isolated bounded 503 used one POST. Disabled or missing-key routes retain two Cerebras logical slots and configured Gemini. JSON retains two primary slots, strict schema one, both bypass Groq. Legacy SDK retry defaults remain outside the bounded one-POST guarantee. Checked stripped output, AIMessage, message roles, temperature 0.3, 4,000 tokens, explicit low effort on compatible calls and model IDs gpt-oss-120b, openai/gpt-oss-120b and gemini-2.5-flash-lite.

## Deadlines and applicability

The [shared helper](../../backend/functions/script/llm_providers.py#L312) deducts construction time before dispatch. Five seconds of simulated setup produced 55-second HTTP read timeouts on all three providers. A 60-second primary setup skipped that dispatch and left Gemini available. At 180 seconds no request started. The 1 ms minimum, 60-second ceiling, 120-second budget without Gemini and 180 seconds with a 60-second Gemini reserve passed. Blocking calls can overrun the deadline and consume the reserve.

No nonempty proxy variables were present in the current process, root or backend dotenv configuration. No explicit proxy arguments were found in the production provider path. Proxy-specific mocks were inapplicable here. Remote deployment settings were outside scope. Recheck constructor conflicts if explicit proxies are added.

LangGraph calls at langgraph_pipeline.py lines 102, 249, 309, 391 and 417 and the optional structured call in semantic_animation.py line 433 use the synchronous helper. It dispatches chat.invoke. No asynchronous shared-model caller was found in backend/functions or backend/main.py. Configured async clients were not exercised and do not block this synchronous path.

## Environment and scope

Installed metadata satisfies langchain-cerebras 0.6.0 → langchain-openai 0.3.34 → openai 2.54.0 → httpx 0.28.1. langchain-google-genai is 4.4.2. Pip check found no broken requirements. Clean-environment installation remains unverified. No packages were installed.

The [existing helper](../../temp/phase8_3a/measure_overhead.py) measured [nine batches of 500 mocked primary successes](../../temp/phase8_3a_2/overhead.txt). Medians were 2.545 µs disabled and 3.846 µs enabled, a 1.301 µs difference. The mock excludes SDK construction and network work. Live latency and tutorial performance remain unmeasured.

Graphify check-update and targeted provider and redirect queries used the existing 2,280-node graph. Manifest timestamp differences were zero for llm_providers.py, langgraph_pipeline.py and test_phase8_3a_groq_fallback.py. No indexed source changed or required refresh. The existing CLI/skill warning remains. Phase delta is zero production LOC, zero test LOC and zero dependencies. Only this report, PROJECT_STATE.md and local logs changed.

## Phase 8.3B proposal pending separate approval

Cap the entire trial at **three live completion POSTs**, including failed sends. Use one Cerebras control and one isolated opt-in invocation with a locally injected primary 503. Permit one live Groq POST and only on eligible failure one existing Gemini recovery POST. Enforce the global count before transport dispatch, one live send per provider, no retries or repeats. Stop on quota, redirect, unexpected destination, content mismatch or exhausted cap.

Match saved plain-text messages, model family where applicable, temperature, output cap, timeout and host. Record provider, model, actual sends, token usage where supplied, finish reason and complete output quality. Measure HTTP dispatch through body receipt separately from invocation entry through stripped result or failure, including setup and injected failure. Report individual times and paired differences. One pair cannot establish generation-time parity. Keep server flags off and reserve independent acceptance for Gemini.
