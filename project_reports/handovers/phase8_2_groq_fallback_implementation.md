# Phase 8.2 — Minimal Groq availability fallback

**Focused offline verification passed. Production readiness is pending.** The availability substitution is opt-in. The rollout gates are comprehensive offline verification, a separately authorized bounded trial and independent Gemini acceptance.

## Scope and configuration

The only production file edited was [llm_providers.py](../../backend/functions/script/llm_providers.py) on wave2lip-integration. Git measured **61 additions and 14 deletions, net +47 lines**. Runtime dependency delta is zero. This phase also updated PROJECT_STATE.md and created this report and local smoke evidence. Pre-existing Phase 7 changes in the working tree are outside this delta.

- `invoke_with_fallback` reads `GROQ_FALLBACK_ENABLED` (default false, trimmed case-insensitive true) and checks that server-side `GROQ_API_KEY` has content. It requires an existing Cerebras primary, plain text and an available retry slot. Missing Cerebras credentials leave the configured Gemini-only route intact.
- `_availability_failure` inspects up to four explicit cause-chain entries. The installed ChatCerebras adapter uses OpenAI's transport. OpenAI APIStatusError and HTTPX HTTPStatusError qualify on 429, 500, 502, 503 and 504. OpenAI APIConnectionError includes API timeouts. HTTPX network and timeout exceptions and built-in connection and timeout errors also qualify. An explicit permanent HTTP status ends classification. Raw error string matching is absent.
- `get_chat_model` uses the existing `CerebrasDirectChatModel` for the Groq slot. The direct adapter selects a fixed endpoint from its provider flag. Groq uses only the server Groq key and https://api.groq.com/openai/v1 with openai/gpt-oss-120b. The adapter preserves the existing system, user and assistant conversion, content, temperature, caller max_tokens and optional low/medium/high reasoning_effort. Groq receives plain text only. The wrapper returns AIMessage or the existing content-compatible object. The public helper returns stripped text. Error logs and final ValueError use sanitized exception class names. Final failure retains the existing ValueError prefix.

## Attempts and time

| Case | Maximum logical order with both original keys |
|---|---|
| Primary success | Cerebras |
| Eligible primary outage | Cerebras → Groq → Gemini |
| Flag off or blank Groq key | Cerebras → Cerebras → Gemini |
| 400, authentication, forbidden, malformed content or empty output | Existing Cerebras retry with one-second pause, then Gemini |
| JSON mode | Cerebras twice then Gemini |
| Strict schema | Cerebras once then Gemini |

There is one invocation per existing call. The two plain-script callers in langgraph_pipeline.py use this helper. The classifier, storyboard and repair calls use their existing structured paths. Direct slide, script and storyboard functions have their own provider handling. Optional enhancement omission has no routing effect. Groq takes the second slot immediately on classified failure. Its failure goes directly to the final configured Gemini slot. Deadline exhaustion skips calls. The all-failed path raises ValueError.

The old helper has no shared deadline. Installed ChatCerebras forwards its default None timeout to OpenAI. OpenAI's own omitted-timeout default is 600 seconds with a five-second connect setting and two retries. The separate installed native Cerebras SDK uses a 60-second default and five-second connect setting. Gemini's LangChain wrapper defaults to six attempts and no explicit timeout. These are different client paths.

For the configured plain-text route, the code uses the native Cerebras SDK's 60-second timeout as a provisional ceiling for each existing logical slot. The monotonic budget is 180 seconds with Gemini and 120 seconds without. Reserve 60 seconds for configured Gemini. Subtract that reserve before either preceding slot and cap each timeout at the lesser of 60 seconds and usable time. Skip a slot below one millisecond because the Google adapter converts to integer milliseconds. A fake clock verified 60, 7 and 59 seconds for starts at 0, 113 and 121 seconds, plus direct Gemini dispatch at 120 and no dispatch after exhaustion.

The OpenAI clients receive max_retries=0. Installed langchain-google-genai 4.4.2 converts max_retries=1 to HttpRetryOptions(attempts=1). The guarded HTTP 503 path recorded three completion sends total. The configured path permits one normal completion POST per slot. Disabled and structured paths retain their original SDK defaults and may make more HTTP sends than logical calls. Blocking setup, redirects and socket inactivity timeouts can exceed a wall-clock budget. The deadline controls admission and timeout allocation. A matched latency study is still required.

## Dependencies and evidence

Local package metadata verified the complete installed chain. backend/requirements.txt requires langchain-cerebras >=0.6.0. Installed 0.6.0 requires langchain-openai >=0.3.0,<0.4.0. Installed 0.3.34 requires openai >=1.104.2,<3.0.0. Installed openai 2.54.0 requires httpx >=0.23.0,<1. Installed httpx 0.28.1 satisfies it. The local client imports and mocked requests succeeded. This is an offline metadata check. A clean supported build and other dependency combinations still require verification.

The first guarded run passed 21 cases. The final run passed **26 in 17.60 s**, with 28 deselected and zero blocked external socket audit events. This includes 24 isolated smoke cases and two existing schema fallback cases. Mocked HTTPTransport exercised installed clients, including role order, token limit, temperature, low effort, schema omission, endpoint and key separation, exact request counts, Gemini single-send failure and redaction. Mocked logical routes covered success, missing flag/key, JSON and strict schema, status errors, wrapped timeout, connection failure, empty output, all unavailable, Gemini recovery and deadline accounting. No live inference ran.

Local [smoke cases](../../temp/phase8_2/test_fallback.py) and [result log](../../temp/phase8_2/smoke.txt) are under temp. The test file is outside production and may need to accompany a fresh checkout. Run from the repository root in PowerShell.

```powershell
$env:PYTHONPATH='backend'
$env:PYTHONUTF8='1'
backend/.venv/Scripts/python.exe temp/phase5_5/offline_pytest.py temp/phase8_2/test_fallback.py backend/tools/test_semantic_animation_stabilization.py -k "fallback or transport or routes or legacy_arguments or optional_key or failed_cerebras_request" -q --tb=short
```

## Phase 8.3A verification

1. Preserve the local smoke module and run the command above with dummy credentials. Confirm 26 passes and an empty socket audit. Extend maintained tests for missing/whitespace keys, missing Gemini, deep cause chains, schema rejection, empty Groq, 501, quota, constructor errors and no accidental cross-provider headers. Assert exact HTTP destinations and counts outside mocked callbacks so a swallowed mock assertion fails the test.
2. Exercise ChatCerebras, ChatOpenAI and direct Cerebras initialization paths separately with mock transports. Confirm a single retryable 503 per bounded slot, Gemini success and failure, and no unexpected replays or redirects. Check disabled request arguments, failure sequence, SDK retry parity, output stripping and secrets in stdout, stderr and raised errors. Check the supported clean installation and Google retry mapping offline.
3. Verify fake-clock exhaustion, remaining time after initialization and SDK timeout overshoot. Measure matched primary-success and failure paths and run the broader offline suite with the external socket guard. Record unrelated historical failures separately. Keep the activation flag off pending these checks.
4. Obtain separate authorization for bounded live checks. Measure actual provider sends, latency and content quality, then matched tutorial timing before independent Gemini review. Both semantic features stay default-off.

Graphify check-update and targeted provider queries located the shared functions. The installed update workflow rebuilt the graph without clustering after edits. The final manifest timestamp for llm_providers.py matched disk and a follow-up query located the new classifier and invocation loop. The existing CLI/skill version warning persists.
