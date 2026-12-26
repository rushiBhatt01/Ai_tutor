# Phase 8.3A — Groq Offline Verification and Regression Testing

**Verdict: FAIL — Phase 8.3B live verification is blocked.** The fallback’s ordinary mocked routing and provider requests pass, but installed clients follow cross-host redirects. A redirected Gemini request forwards the Gemini API-key header along with the full prompt. This must be corrected and re-tested before any live fallback trial. No production changes were made in this verification phase.

## Scope and Graphify

- Branch: `wave2lip-integration`, tracking `origin/wave2lip-integration`.
- Phase 8.2’s existing worktree changes were preserved. This phase added one maintained test module and local evidence under `temp/phase8_3a/`.
- The CodeGraph MCP tool could not load this checkout because it has no `.codegraph` directory. The installed repository Graphify CLI was used instead; no upgrade or installation was attempted. It reported the existing skill/package version warning (skill 0.17.1, CLI 0.9.53).
- Graphify’s targeted query located `invoke_with_fallback()` and `get_chat_model()` in `backend/functions/script/llm_providers.py`. Source inspection confirmed the shared helper is reached by the existing LangGraph plain-text path; structured script/storyboard and direct slide-planner paths were not changed.
- After adding tests and this handover, the installed Graphify update and targeted query were run. No production source was edited by Phase 8.3A. The semantic switches and Groq flag all resolved false in the local environment.

## Reproduced and expanded tests

The exact Phase 8.2 command was rerun with offline marker credentials and the existing socket guard:

```powershell
$env:PYTHONPATH='backend'
$env:PYTHONUTF8='1'
backend/.venv/Scripts/python.exe temp/phase5_5/offline_pytest.py temp/phase8_2/test_fallback.py backend/tools/test_semantic_animation_stabilization.py -k "fallback or transport or routes or legacy_arguments or optional_key or failed_cerebras_request" -q --tb=short
```

Result: **26 passed, 28 deselected in 19.93 s**, zero blocked external socket events. Phase 8.2’s preserved log records 26 passed in 17.60 s.

The new maintained suite is [test_phase8_3a_groq_fallback.py](../../backend/tools/test_phase8_3a_groq_fallback.py). With the four redirect assertions excluded, it passed **38 tests, 4 deselected in 17.75 s**, with zero blocked socket events. Run in full, it reported **38 passed, 4 failed in 16.23 s**; all four failures are the redirect checks below. It covers the routing/error matrix, exact legacy disabled arguments and response stripping, configured and absent credentials, structured-call exclusion, timeout allocation, all-provider failures, actual installed client request bodies, provider keys, model/temperature/token/reasoning mapping, Gemini transport and one-send 5xx behavior.

The redirect tests were run separately and in the final broad suite. **All four failed** for the same confirmed behavior, across ChatCerebras, ChatOpenAI, the direct Groq adapter and Gemini. This is retained as a failing safety assertion, not marked xfail or deselected in the broad run.

## Confirmed redirect defect (release blocker)

The mocked transport returned a single `307` from each expected provider endpoint to `https://attacker.invalid/completions`. Every installed client then issued **21 POSTs total**: the original POST plus 20 POSTs to the redirect host. The complete request body, including the synthetic `question marker`, was replayed to that host in all four cases. OpenAI-compatible clients did not forward their Authorization header cross-host. The installed Gemini client did forward its `x-goog-api-key` header. No request left the mocked transport; the audit guard still reported zero external socket events.

This is a pre-existing behavior in shared installed provider transports, not a new Groq routing branch behavior. It nevertheless violates the Phase 8.3A transport/security acceptance criteria and makes live verification unsafe. Exact failing test IDs and evidence are in [broad-regression-final.txt](../../temp/phase8_3a/broad-regression-final.txt); the assertion reports route, host, POST count, body replay and whether credentials were forwarded without printing key values.

**Required next correction:** in a separately authorized focused hotfix, configure all provider clients used by this shared fallback path to reject redirects before forwarding request bodies or credentials. Preserve provider-specific keys, SDK retry bounds and disabled behavior. Re-run the four mocked redirect tests and verify each produces one request to its configured host, no second-host body, and no second-host credential. Do not start Phase 8.3B until this passes. No production hotfix was applied here.

## Routing, transport and compatibility results

| Check | Result |
|---|---|
| Cerebras success | One logical Cerebras call; Groq bypassed. |
| Availability statuses | 429, 500, 502, 503 and 504 substitute the second Cerebras slot with Groq. HTTP 501 and permanent 400/401/403 errors do not. |
| Connection / timeout / wrapped cause | Classified by installed exception types and bounded `__cause__` traversal; opaque error text is not parsed. |
| Missing/blank Groq key or disabled/absent flag | Existing Cerebras → Cerebras → Gemini behavior is preserved. |
| Missing Cerebras / Gemini credentials | Gemini-only, Cerebras+Groq without Gemini, and no-key ValueError paths were exercised. |
| Groq construction, empty result and provider failure | Groq failure does not get another Groq attempt; configured Gemini is the final provider. The existing all-failed `ValueError` prefix is retained. |
| JSON/schema requests | Never select Groq. Groq direct construction rejects JSON and response-format arguments. Existing structured retry shape is preserved. |
| Real mocked 503 sequence | One Cerebras POST, one Groq POST, then one Gemini POST on recovery; each endpoint and credential was captured and checked outside the transport callback. |
| Client 5xx retry count | ChatCerebras, ChatOpenAI, direct adapter and Gemini each issued one POST under the bounded configuration. Gemini’s captured body mapped temperature 0.3 and `maxOutputTokens=4000`; it returned the normal AIMessage interface. |
| Redirect behavior | **FAIL:** 21 POSTs per adapter and cross-host prompt replay; Gemini key header also forwarded. |
| Secret/log check | Synthetic markers did not appear in tested error/log paths. Redirected Gemini header forwarding is the separate confirmed exception. |
| Semantic defaults | `GROQ_FALLBACK_ENABLED=false`, `SEMANTIC_SLIDES_ENABLED=false`, `SEMANTIC_ANIMATION_ENABLED=false`; no actual flag was enabled. |

No production LLM or TTS call occurred. Provider endpoint checks used `httpx.HTTPTransport` mocks and synthetic keys only.

## Deadline and local overhead

Fake-clock tests verify a 60-second per-slot ceiling, a 180-second total budget with Gemini, a 120-second budget without Gemini, 60 seconds reserved for Gemini, intermediate-slot skipping after exhaustion, and admission of the 1 ms minimum timeout. These are mocked allocation checks, not provider latency measurements.

The client timeout is allocated **before** `get_chat_model()` construction. A deterministic test advanced the fake clock by five seconds inside construction and observed that the already-created slot still received 60 seconds, not 55. A second controlled clock probe let Cerebras take 70 seconds despite a 60-second allocation, then let Groq run from second 70 to 185 despite a 50-second allocation; the wrapper skipped Gemini after exhaustion and returned its existing final ValueError. This confirms that the synchronous wrapper cannot interrupt a blocking call and can exceed its total budget. These are provisional admission/transport settings, not hard wall-clock guarantees. A small correction should re-check remaining budget after model initialization and skip invocation if exhausted; blocking overrun remains bounded only by client timeout behavior.

With `get_chat_model` replaced by an immediate in-process mock, nine batches of 500 successful calls measured a median of **2,447 ns/call disabled** and **3,598 ns/call enabled**. The enabled local routing branch added about **1.15 μs/call** in this synthetic local measurement. This excludes model construction in the real path, network latency and provider service time. Evidence: [measure_overhead.py](../../temp/phase8_3a/measure_overhead.py), [blocking-budget.txt](../../temp/phase8_3a/blocking-budget.txt) and [gemini-parameters.txt](../../temp/phase8_3a/gemini-parameters.txt).

## Dependency and scope

Installed metadata is compatible: langchain-cerebras 0.6.0 → langchain-openai 0.3.34 → openai 2.54.0 → httpx 0.28.1. `pip check` reported no broken requirements. The local `pip` wheel cache had no matching cached wheels, so a clean offline environment resolution could not be demonstrated without downloading packages. No package was installed and no requirements file changed.

- Production LOC delta for Phase 8.3A: **0**. Phase 8.2’s existing `llm_providers.py` delta remains +61/-14 (net +47).
- New maintained test module: 506 lines.
- New local helpers: `temp/phase8_3a/measure_overhead.py`, `measure_blocking.py` and `gemini_transport_parameters.py`.
- Logs: `temp/phase8_3a/provider-tests.txt`, `provider-nonredirect.txt`, `blocking-budget.txt`, `gemini-parameters.txt`, and `broad-regression-final.txt`.
- No new runtime dependency, provider call, pipeline stage or feature activation.

## Broad offline regression

Command:

```powershell
$env:PYTHONPATH='backend'
$env:PYTHONUTF8='1'
backend/.venv/Scripts/python.exe temp/phase5_5/offline_pytest.py backend/tests backend/tools --continue-on-collection-errors -q
```

Result: **324 passed, 5 failed, 2 collection errors, 30 subtests passed** in 28.96 s. The socket guard reported zero blocked external events. The five failures comprise:

1. Historical `test_chunk_id_alignment.py::test_generated_visual_specs_keep_query_text_and_chunk_id_bound`, which calls the removed `generate_image_queries` function. The Phase 5.5 broad baseline recorded the same failure.
2. Four new redirect-policy failures detailed above.

Both collection errors match the documented pre-existing issues: missing `backend/functions/cache_utils.py` and missing `split_script_into_smart_chunks` import. The Phase 6.2 recorded baseline was 232 passed, one failure, two collection errors and 30 subtests (one deselected); Phase 5.5 documented the same historical API failure and both collection errors. The broader current suite has since grown, so pass totals are not directly comparable. No unrelated historical issue was changed.

## Phase 8.3B plan — only after redirect hotfix and separate approval

1. Require the offline redirect test to pass for all four clients, the 38 non-redirect provider tests to pass, and the historical suite to show no new failures. Verify no redirected body or key reaches another host.
2. Use identical saved plain-text messages, model settings, temperature, output limit and timeout for one Cerebras control and one opt-in failover invocation. Inject a mocked Cerebras 503 in the failover harness so the only live completion is Groq; do not make a live Cerebras outage request.
3. Hard cap the trial at **three actual completion POSTs total**: one Cerebras control; one Groq failover POST; and, only if Groq fails, one existing Gemini fallback POST. One request per provider, no retries or repeats. Stop on any quota error, unexpected redirect, schema/content mismatch or cap exhaustion.
4. Report each request’s provider/model, request count, prompt/completion usage when supplied, finish reason, provider HTTP latency and end-to-end harness wall time. Compare the identical-message control and fallback timings as a single matched pair; do not claim statistical or tutorial E2E parity from one pair.
5. Keep `GROQ_FALLBACK_ENABLED=false` in the actual environment. Gemini independent acceptance and a later separately approved rollout decision remain required.

## Remaining blockers

- **P0 security:** all four clients follow cross-host redirects and replay prompt bodies; Gemini additionally forwards its API-key header. Implement a focused redirect policy correction and rerun offline checks before any live use.
- **P2 timing:** timeout allocation precedes client construction; the budget is not a strict wall-clock deadline and blocking transports cannot be cancelled by this helper.
- Clean-environment dependency resolution remains unverified because no matching offline wheel cache was available.
- One pre-existing API test failure and two pre-existing collection errors remain unrelated to Groq.

