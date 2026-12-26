# Phase 8.3A.1 — Provider redirect and deadline hotfix

**Focused offline checks passed.** Broad offline regression belongs to Luna. Live verification remains on hold pending separate approval. Gemini owns independent acceptance.

## Changes

On wave2lip-integration at ec9d448, [llm_providers.py](../../backend/functions/script/llm_providers.py) changed by +33/−4 lines, net **+29** against the incoming Phase 8.2 working copy saved in [before.txt](../../temp/phase8_3a_1/before.txt). No dependencies changed. The [maintained test module](../../backend/tools/test_phase8_3a_groq_fallback.py) grew from 506 to 625 lines. Documentation changes cover this handover and PROJECT_STATE.md.

SDK retry limits did not prevent HTTP redirects. The installed clients followed 307 responses and resubmitted the POST body. Gemini retained its custom key header on a host change.

- `_openai_transport` supplies the installed OpenAI default HTTPX clients with redirect following disabled. ChatCerebras and ChatOpenAI receive sync and async clients through `get_chat_model`. `CerebrasDirectChatModel.__init__` uses the same sync configuration for Cerebras and Groq. The sync response hook prevents a 3xx response from requesting an SDK retry via x-should-retry.
- Gemini receives `client_args={"follow_redirects": False}` through ChatGoogleGenerativeAI. These settings apply independently of Groq activation and request format.
- `invoke_with_fallback` ends the current provider's attempts on a 3xx status. A configured final Gemini remains available. A rejected redirect never selects Groq. Models, normal retry limits, message handling and token settings remain unchanged.

## Transport evidence

The original four unmodified cross-host 307 assertions failed before the patch in 22.97 s. For **each** of ChatCerebras, ChatOpenAI, direct Groq and Gemini, the original provider received one POST and the mock redirect target received 20. All replayed the synthetic prompt. Only Gemini forwarded its key header. After the fix each isolated adapter made **one original POST and zero redirected requests**, so no body or credential reached the second host. The guard recorded zero external events. See [reproduction](../../temp/phase8_3a_1/redirect-before.txt) and [original evidence](../../temp/phase8_3a/provider-tests.txt).

Same-host 301/302/303/307/308 responses including a retry-requesting header produced one Cerebras POST followed by one independently configured Gemini recovery POST in both modes. Additional checks cover disabled 308 cross-host rejection, same-host direct Cerebras, Groq and Gemini 307 rejection, provider credentials, sanitized stdout, stderr, logs and final errors. The bounded 503 path still sends once to each provider in order.

## Time accounting

The previous timeout was computed before construction and reused unchanged. Each bounded slot now subtracts elapsed monotonic setup time before invocation. Below 1 ms it skips dispatch. LangChain binds the remaining timeout per invocation and the direct client uses its remaining seconds. The ceiling stays 60 s per slot with 180 s total and 60 s reserved for Gemini, or 120 s without Gemini.

Five simulated seconds of construction yielded actual captured read timeouts of 55 s on Cerebras, Groq and Gemini. With 60 s consumed constructing Cerebras, only Gemini invoked. At 180 s no invocation occurred. The original 1 ms boundary fixture now advances time inside the blocking call so it continues to exercise minimum admission. The old setup characterization retains both initial 60 s assertions and also checks reduced timeouts. Synchronous blocking work can still overrun the allocation.

## Results and graph

- [Phase 8.2 smoke](../../temp/phase8_3a_1/smoke.txt) passed 26 with 28 deselected in 19.71 s.
- [Final provider suite](../../temp/phase8_3a_1/final.txt) passed all 42 existing cases and 18 additions in 21.31 s. One existing ChatOpenAI reasoning_effort placement warning remains. Both runs recorded zero blocked external socket events. Tests used synthetic credentials and mocked transports. No live inference or broad run.
- Graphify check-update and targeted queries located provider and test symbols. After edits, [update . --no-cluster](../../temp/phase8_3a_1/graph.txt) rebuilt 2,115 nodes and 4,886 edges. Follow-up queries located the new cases and both Python manifest timestamps matched disk exactly. Existing CLI/skill mismatch remains. No upgrade.

## Luna verification

Run from the repository root in a disposable PowerShell session using the existing local guard.

```powershell
$env:PYTHONPATH='backend'
$env:PYTHONUTF8='1'
$env:CEREBRAS_API_KEY='dummy-c'
$env:GEMINI_API_KEY='dummy-m'
$env:GROQ_API_KEY='dummy-g'
$env:GROQ_FALLBACK_ENABLED='false'
$env:SEMANTIC_SLIDES_ENABLED='false'
$env:SEMANTIC_ANIMATION_ENABLED='false'
backend/.venv/Scripts/python.exe temp/phase5_5/offline_pytest.py temp/phase8_2/test_fallback.py backend/tools/test_semantic_animation_stabilization.py -k "fallback or transport or routes or legacy_arguments or optional_key or failed_cerebras_request" -q --tb=short
backend/.venv/Scripts/python.exe temp/phase5_5/offline_pytest.py backend/tools/test_phase8_3a_groq_fallback.py -q --tb=short
backend/.venv/Scripts/python.exe temp/phase5_5/offline_pytest.py backend/tests backend/tools --continue-on-collection-errors -q
```

Require 26 and 60 passes, zero socket events and no new broad failures. Compare with the [8.3A baseline](phase8_3a_groq_offline_verification.md) of 324 passes, four redirect failures, one historical failure and two historical collection errors. Keep historical failures visible. Check proxy-specific constructor settings separately if used, as LangChain can reject an explicit proxy combined with injected HTTP clients. Only synchronous production calls were exercised. Clean-install compatibility and real latency remain unverified. Keep all three flags off.
