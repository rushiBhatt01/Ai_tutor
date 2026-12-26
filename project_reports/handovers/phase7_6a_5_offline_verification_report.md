# Phase 7.6A.5 offline verification

**Verdict: offline focused verification passed.** Live planner reliability and end-to-end performance remain unverified. Both semantic feature flags remain default-off.

- The expanded guarded suite passed **97 tests in 21.02 seconds**, including the prior 95 and two Gemini fallback budget cases. No tests failed or were skipped. The socket guard reported no blocked external events. [Raw log](../../temp/phase7_6a_5/final_suite.txt).
- All 26 historical completions replayed with required content and semantic metadata matching the pre-implementation snapshot. Disabled prompts and normalized results matched. These are historical responses, not new-wire live reliability evidence. [Replay log](../../temp/phase7_6a_5/final_replay.txt) and [results](../../temp/phase7_6a_4/offline_replay.json).
- Explicit mocked Gemini fallback checks verify 3000 tokens enabled and 2400 disabled. The primary request uses the same budgets. Disabled requests omit strict response format and reasoning effort. The existing guarded smoke also compared disabled prompt and provider arguments against the saved snapshot.
- The focused suite includes cache fingerprint, manifest, mode switching and semantic fallback coverage. The earlier targeted run verified all four production Pillow panels and presenter-area safety. See [root-cause report](phase7_6a_5_root_cause_hotfix.md). This focused run does not establish full end-to-end checkpoint recovery.
- This verification added two parameterized cases in backend/tools/test_phase7_6a_2_planner.py. No production files or dependencies changed during this verification. Existing budget assertion and fixture corrections are described in the root-cause report.
- Graphify was refreshed after the test edit. The rebuild reported 1977 nodes and 4543 edges. check-update returned successfully with the existing CLI/skill version warning. [Graph log](../../temp/phase7_6a_5/verification_graph.txt).

## Reproduction

From the repository root, run the socket-guarded command documented in [the A.4 handover](phase7_6a_4_deterministic_layout_implementation.md), then run `backend/.venv/Scripts/python.exe temp/phase7_6a_4/replay.py` with `PYTHONPATH=backend`. The replay source contains all three historical input sets.

## Phase 7.6A.6

Use the bounded pilot instructions in the A.4 handover. Preserve prior results and record actual provider requests, token usage, finish reasons, latency, fallback counts and visual correctness. Proceed to extended topics only if the short pilot gates pass. Independent acceptance and production default-on remain pending.
