# Phase 9.5 — Independent Consolidated Release Acceptance

**Repository:** `rushiBhatt01/Ai_tutor`  
**Branch:** `wave2lip-integration` (`HEAD ec9d448`)  
**Reviewer:** Gemini Pro High (Independent Final Acceptance Reviewer)  
**Date:** 2026-12-26  
**Mode:** Independent acceptance only (zero production code edits, zero test edits, zero dependency changes, zero live API/TTS requests, zero Git mutations)

---

## 1. Overall Verdict

**VERDICT: `PASS` — Approved for consolidated stable local Git release on `wave2lip-integration` using the exact 93-file selective allowlist.**

*(Deployment to remote Oracle Linux/ARM64 hosts remains **`CONDITIONAL PASS`**, and default-on activation of experimental semantic features remains **`FAIL`** — keep `GROQ_FALLBACK_ENABLED=false`, `SEMANTIC_SLIDES_ENABLED=false`, and `SEMANTIC_ANIMATION_ENABLED=false`.)*

Phase 9 introduced zero runtime code changes, preserved the accepted static CPU-only baseline and `26` tracked `.mp4` videos, kept experimental Phase 7 semantic features and Phase 8 opt-in Groq fallback isolated behind default-`false` switches, restored test visibility for all `12` maintained `backend/tests/` modules and `offline_pytest.py`, and achieved exact **`357 passed, 1 skipped, 36 subtests passed, 0 failures, 0 collection errors, 0 blocked external socket events`** parity across both the workspace and an independent isolated source snapshot.

---

## 2. Independent Acceptance Matrix

| Area | Verdict | Independent Verification Evidence |
|---|---|---|
| Architecture integrity | **PASS** | Graphify (`2,294` nodes, `py_newer_than_graph=0`) + direct source inspection confirm unified LangGraph → `route_scene()` → `create_audio_image` → `AVATAR_MODE=static` / optional Wav2Lip → `combine_videos()` → `cache_utils` / `checkpoint_manager`. Zero new LLM stages or Phase 9 code edits. |
| Stable baseline preservation | **PASS** | Verified `en-IN-NeerjaNeural` / `en-IN-PrabhatNeural` (`create_audio_image_function.py:57-58`), Gamma-style `SlideCanvasRenderer` + native diagrams, `RESTRICTED_VISUAL_CUES` / `MATH_PLOT_CUES`, `CPU_ONLY=true` & `AVATAR_MODE=static`, and `cache_utils` / checkpoints intact. |
| Provider routing | **PASS** | Cerebras (`gpt-oss-120b`) primary → opt-in `GROQ_FALLBACK_ENABLED=true` replaces slot 2 only on eligible sync plain-text availability errors with `openai/gpt-oss-120b` → Gemini (`gemini-2.5-flash-lite`) final fallback. Structured/JSON & direct paths stay isolated; `GROQ_FALLBACK_ENABLED=false` by default. |
| Security within tested scope | **PASS** | Sync redirect protections, separate credentials, and log redaction hold; `.gitignore` protects `.env`, `apikeys.json`, `/temp/`, checkpoints, runs, and scratch files; post-9.5 regex scan across **`215`** candidate UTF-8 text files (`<= 2 MiB`) found **`0`** matches. *(Async/proxy & non-text/binary/ignored/history scopes untested.)* |
| Offline regression | **PASS** | Independent rerun via `backend/tools/offline_pytest.py`: **`357 passed, 1 skipped`** (`test_create_speech_real_synthesis`), **`1` warning** (`ChatOpenAI` `reasoning_effort`), **`36` subtests passed**, `0` failures, `0` errors, **`[]` blocked sockets** (`27.84 s`). |
| Isolated source reproducibility | **PASS** | Fresh temporary snapshot of `283` pre-9.5 regular files (excluding `Wav2Lip` gitlink, all `14` sample JSON/txt files, `temp/`, `.env`, `apikeys.json`, `.venv/`, checkpoints, scratch) achieved exact **`357 passed, 1 skipped, 1 warning, 36 subtests passed, [] blocked sockets`** (`29.31 s`) using external `backend/.venv`. |
| Release inventory | **PASS** | Reconciled **`285`** candidate entries (`204` tracked incl. `1` gitlink `backend/Wav2Lip` + **`81`** untracked incl. this report; **`284`** regular files). Replaced Phase 9.4's 3 directory-wide `git add` arguments with an exact **93-file allowlist** (`12` modified tracked + `81` untracked). Preserves all `26` tracked MP4s. |
| Documentation | **CONDITIONAL PASS** | Accurate core workflow, routing boundaries, default flags, Graphify workflow, offline commands, cache/checkpoint details, and non-claims (no false parity/clean-install/default-on claims). Minor `P3` items noted in Section 7 (`Cohere` table/env reference unused in Python code; `Readme.md` references Phase 9.2 handover rather than Phase 9.5 manifest). |
| Repository hygiene | **PASS** | Restored Git visibility for `backend/tests/` & `offline_pytest.py`; `temp/`, secrets, checkpoints, caches, and scratch files remain ignored; `14` unignored Phase 3.7/3.3.1 sample JSON/txt files stay unstaged locally; zero deletions or index changes. |
| Dependency compatibility | **CONDITIONAL PASS** | `git diff -- backend/requirements.txt` is empty (`0` additions); verified active versions (`fastapi 0.135.1`, `uvicorn 0.42.0`, `langgraph 1.2.11`, `langchain-cerebras 0.6.0`, `langchain-openai 0.3.34`, `langchain-google-genai 4.4.2`, `openai 2.54.0`, `httpx 0.28.1`, `pillow 11.3.0`, `edge-tts 7.3.1`, `pytest 9.2.0`, `ffmpeg 6.1`). Clean-env install from `requirements.txt` remains unverified. |
| Local release readiness | **PASS** | Ready for owner-approved selective staging (`93` exact files) and local commit to `wave2lip-integration`. |
| Default-on experimental readiness | **FAIL** | Keep `SEMANTIC_SLIDES_ENABLED=false`, `SEMANTIC_ANIMATION_ENABLED=false`, and `GROQ_FALLBACK_ENABLED=false` (Phase 3.6/7.6C/8.4 blockers remain open for default-on promotion). |
| Deployment readiness | **CONDITIONAL PASS** | Validated for local CPU-only/static profile and `PIPELINE_JOB_MODE=true` worker artifact contract; Oracle Linux/ARM64 host validation, live external retrieval in E2E runs, clean-env install, and shared Linux cache race remain open. |

---

## 3. Workspace & Isolated Snapshot Evidence

All verification runs executed on Python `3.10.6` (`pytest 9.2.0`) with `PYTHONUTF8=1`, `CPU_ONLY=true`, `CUDA_VISIBLE_DEVICES=-1`, `AVATAR_MODE=static`, and `IMAGE_SEARCH_ENABLED=false` through `backend/tools/offline_pytest.py`:

| Environment | Passed | Failed | Errors | Skipped | Subtests | Warnings | Blocked Sockets | Duration |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Workspace (`backend/tests backend/tools`) | **357** | 0 | 0 | **1** | **36** | 1 | `[]` | 27.84 s |
| Isolated snapshot (`283` regular files + `0` local/temp/secrets) | **357** | 0 | 0 | **1** | **36** | 1 | `[]` | 29.31 s |

- **Offline guard & subprocess boundary:** `backend/tools/offline_pytest.py` disables `dotenv`, forces all three optional switches `false`, injects `offline-placeholder` API keys, hooks `socket.connect` (`127.0.0.1`, `::1`) and `socket.getaddrinfo` (`127.0.0.1`, `::1`, `localhost`, `None`), exits nonzero on any blocked socket event, and skips `test_create_speech_real_synthesis`. External subprocesses are not sandboxed by `sys.addaudithook`: direct inspection verified speech tests mock `subprocess.run`, while `test_phase3_7.py` invokes local `ffmpeg`/`ffprobe` solely on synthetic `lavfi` temporary clips.
- **Required assets verified inside snapshot:** Both `backend/assets/semantic_icons/` and `backend/assets/semantic_icons_large/` include `LICENSE` + `sources.json` + 12 PNGs; `backend/characters/` includes `Benjamin.png`, `Sophia.png`, `face.png`; all 19 animation JSON fixtures/regressions and both prototype modules imported by tests are included.
- **Interpreter limitation:** Snapshot executed with the existing `backend/.venv` externally; do **not** claim clean `pip install -r backend/requirements.txt` verification.

---

## 4. Reconciled Release Manifest & Exact 93-File Selective Allowlist

| Segment | Count | Notes |
|---|---:|---|
| Existing tracked entries (`git ls-files`) | **204** | `192` unmodified (incl. `backend/Wav2Lip` gitlink with `.gitmodules` `ignore = all`, `26` tracked `.mp4` files under `frontend/topic2explanation/public/prev_videos/`, `3` presenter PNGs, `19` animation JSONs) + `12` modified tracked files. (`203` regular + `1` gitlink) |
| Selected untracked additions (Phase 9.4 set + Phase 9.5 report) | **81** | `80` files from Phase 9.4 + `project_reports/validation/phase9_5_independent_release_acceptance.md` (`+1`). |
| **Total consolidated release candidate** | **285** | **`284` regular files + `1` submodule gitlink (`backend/Wav2Lip`)**. |
| **Exact selective file allowlist** | **93** | **`12` modified tracked + `81` untracked regular files** — **zero directory-wide `git add` paths**. |

### Correction to Phase 9.4 Staging Proposal
Phase 9.4 Section 7 listed directory-wide arguments (`backend/assets/semantic_icons/`, `backend/assets/semantic_icons_large/`, `backend/tests/`). Phase 9.5 replaces those with the exact **93 individual file paths** below so no accidental untracked file in a directory can ever enter the Git index:

<details>
<summary>Exact 93-file staging allowlist (12 modified tracked + 81 untracked)</summary>

1. `.gitignore`
2. `ARCHITECTURE.md`
3. `PROJECT_STATE.md`
4. `Readme.md`
5. `backend/assets/semantic_icons/LICENSE`
6. `backend/assets/semantic_icons/client.png`
7. `backend/assets/semantic_icons/compute.png`
8. `backend/assets/semantic_icons/data_store.png`
9. `backend/assets/semantic_icons/decision.png`
10. `backend/assets/semantic_icons/document.png`
11. `backend/assets/semantic_icons/energy.png`
12. `backend/assets/semantic_icons/experiment.png`
13. `backend/assets/semantic_icons/measure.png`
14. `backend/assets/semantic_icons/network.png`
15. `backend/assets/semantic_icons/process.png`
16. `backend/assets/semantic_icons/sources.json`
17. `backend/assets/semantic_icons/table.png`
18. `backend/assets/semantic_icons/time.png`
19. `backend/assets/semantic_icons_large/LICENSE`
20. `backend/assets/semantic_icons_large/client.png`
21. `backend/assets/semantic_icons_large/compute.png`
22. `backend/assets/semantic_icons_large/data_store.png`
23. `backend/assets/semantic_icons_large/decision.png`
24. `backend/assets/semantic_icons_large/document.png`
25. `backend/assets/semantic_icons_large/energy.png`
26. `backend/assets/semantic_icons_large/experiment.png`
27. `backend/assets/semantic_icons_large/measure.png`
28. `backend/assets/semantic_icons_large/network.png`
29. `backend/assets/semantic_icons_large/process.png`
30. `backend/assets/semantic_icons_large/sources.json`
31. `backend/assets/semantic_icons_large/table.png`
32. `backend/assets/semantic_icons_large/time.png`
33. `backend/functions/image/advanced_semantic_visual.py`
34. `backend/functions/image/generate_queries_function.py`
35. `backend/functions/image/get_image_function.py`
36. `backend/functions/image/semantic_visual.py`
37. `backend/functions/pipeline/cache_utils.py`
38. `backend/functions/pipeline/create_audio_image_function.py`
39. `backend/functions/script/llm_providers.py`
40. `backend/functions/visual/visual_artifacts.py`
41. `backend/functions/visual/visual_renderer.py`
42. `backend/functions/visual/visual_routing.py`
43. `backend/tests/test_cache_lookup_refactor.py`
44. `backend/tests/test_cerebras_migration.py`
45. `backend/tests/test_chunk_id_alignment.py`
46. `backend/tests/test_create_speech.py`
47. `backend/tests/test_hybrid_visual_engine.py`
48. `backend/tests/test_image_providers.py`
49. `backend/tests/test_langgraph_pipeline.py`
50. `backend/tests/test_phase3_4_narration_sync.py`
51. `backend/tests/test_pipeline_storyboard_integration.py`
52. `backend/tests/test_prev_videos_cache.py`
53. `backend/tests/test_semantic_visual_matcher.py`
54. `backend/tests/test_storyboard_planner.py`
55. `backend/tools/offline_pytest.py`
56. `backend/tools/phase7_2_semantic_visual_prototype.py`
57. `backend/tools/phase7_3_advanced_visual_prototype.py`
58. `backend/tools/prepare_semantic_icon_masks.py`
59. `backend/tools/test_phase7_5_semantic_slides.py`
60. `backend/tools/test_phase7_6a_1_planner.py`
61. `backend/tools/test_phase7_6a_2_planner.py`
62. `backend/tools/test_phase8_3a_groq_fallback.py`
63. `project_reports/handovers/phase7_1_semantic_visual_architecture_audit.md`
64. `project_reports/handovers/phase7_2_semantic_visual_prototype_report.md`
65. `project_reports/handovers/phase7_3_advanced_visual_prototype_report.md`
66. `project_reports/handovers/phase7_5_semantic_visual_integration_report.md`
67. `project_reports/handovers/phase7_6a_1_planner_reliability_report.md`
68. `project_reports/handovers/phase7_6a_2_structured_planner_report.md`
69. `project_reports/handovers/phase7_6a_3_planner_architecture_decision.md`
70. `project_reports/handovers/phase7_6a_4_deterministic_layout_implementation.md`
71. `project_reports/handovers/phase7_6a_5_offline_verification_report.md`
72. `project_reports/handovers/phase7_6a_5_root_cause_hotfix.md`
73. `project_reports/handovers/phase7_6a_6_live_planner_verification.md`
74. `project_reports/handovers/phase7_6a_7_model_comparison.md`
75. `project_reports/handovers/phase7_6a_8_corrected_model_evaluation.md`
76. `project_reports/handovers/phase7_6a_9_extended_qwen_validation.md`
77. `project_reports/handovers/phase7_6a_10_groq_model_evaluation.md`
78. `project_reports/handovers/phase7_6a_semantic_integration_verification.md`
79. `project_reports/handovers/phase7_6c_experimental_feature_closure.md`
80. `project_reports/handovers/phase8_1_groq_fallback_architecture.md`
81. `project_reports/handovers/phase8_2_groq_fallback_implementation.md`
82. `project_reports/handovers/phase8_3a_groq_offline_verification.md`
83. `project_reports/handovers/phase8_3a_1_provider_security_hotfix.md`
84. `project_reports/handovers/phase8_3a_2_final_offline_regression.md`
85. `project_reports/handovers/phase8_3b_groq_live_verification.md`
86. `project_reports/handovers/phase9_1_path_inventory.md`
87. `project_reports/handovers/phase9_1_repository_consolidation_audit.md`
88. `project_reports/handovers/phase9_2_test_maintenance_and_hygiene.md`
89. `project_reports/handovers/phase9_3_final_offline_regression.md`
90. `project_reports/release/phase9_4_consolidated_release_preparation.md`
91. `project_reports/validation/phase7_4_combined_semantic_visual_acceptance.md`
92. `project_reports/validation/phase8_4_groq_independent_acceptance.md`
93. `project_reports/validation/phase9_5_independent_release_acceptance.md` *(this report)*

</details>

*(Intentionally kept local and excluded: all `14` unignored sample JSON/txt files under `backend/tools/phase3_7_samples/` and `backend/tools/semantic_animation_samples/`, plus all ignored `temp/`, `.env`, `apikeys.json`, runs, caches, checkpoints, `.venv/`, `graphify-out/`, and scratch scripts/images.)*

---

## 5. Security Scan & Hygiene Reconciliation

- **`.gitignore` checks (`git check-ignore`):** `backend/tests/*` and `backend/tools/offline_pytest.py` are visible to Git (`exit 1`); `backend/.env`, `backend/apikeys.json`, `temp/phase8_3b/control.txt`, `img.py`, `slide.jpg`, `reder.py`, `backend/runs/*`, and `graphify-out/graph.json` are properly ignored (`exit 0`). Submodule `.gitmodules` declares `ignore = all` on `backend/Wav2Lip`.
- **Reconciled bounded scan counts across the `285`-entry final candidate set (including this report):**
  - **`215`** scanned UTF-8 text files (`<= 2 MiB`; `214` from Phase 9.4 + `1` this report) -> **`0` matches** for provider key prefixes, private keys, credential URLs, local home paths, or raw response fields.
  - **`52`** binary files (`<= 2 MiB`: tracked PNG/JPG/ICO/MP4 + 24 icon PNGs).
  - **`17`** large files (`> 2 MiB`: `logo.jpg`, `benjamin.glb`, `benjamin1.glb`, and `14` of `26` tracked `.mp4` videos).
  - **`1`** submodule gitlink (`backend/Wav2Lip`).
- **Audit scope note:** Bounded regex matching over UTF-8 text files is **not** a complete secret audit; binary files, `> 2 MiB` assets, ignored files, and Git commit history were excluded.

---

## 6. Graphify Freshness

- `graphify check-update .` exited `0`; `graphify-out/graph.json` (`2,294` queried traversal view / `2,121` rebuilt AST nodes, updated `2026-12-26T14:10:30+05:30`) has **`0` Python source or test files newer than `graph.json`**. Harmless `0.9.53` package vs `0.17.1` skill version warning remains; zero upgrades or installs performed.

---

## 7. Documentation Findings

- Verified `Readme.md`, `ARCHITECTURE.md`, `MODEL_WORKFLOW.md`, and `PROJECT_STATE.md` against source:
  - Accurate on setup (`venv`, `.env` placeholders, `backend/deployment_settings.py` exists), `Cerebras` primary → opt-in `Groq` → `Gemini` final routing boundaries, `IMAGE_PROVIDERS` default (`pixabay,wikimedia_commons,unsplash` confirmed at `image_providers.py:309,358`), `en-IN-NeerjaNeural` / `en-IN-PrabhatNeural`, Gamma slides + native diagrams, `CPU_ONLY` / `AVATAR_MODE=static`, cache & checkpoint recovery, Graphify & offline pytest commands, and all known limitations (zero unsupported E2E parity, clean-install, or default-on experimental claims).
  - **Non-blocking `P3` findings:**
    1. `Readme.md` lines `57` & `129` reference `Cohere` / `COHERE_API_KEY`; while `backend/requirements.txt` contains legacy `cohere>=5.0.0` (`L14`) and `langchain-cohere>=0.1.0` (`L43`), zero `backend/*.py` or `backend/functions/**/*.py` modules reference Cohere today.
    2. `Readme.md:232` cites the Phase 9.2 handover rather than the consolidated Phase 9.4/9.5 manifest (minor historical pointer only).

---

## 8. Remaining Blockers & Deferred Improvements

- **Local release blockers:** **None** (once the exact `93`-file allowlist is used instead of Phase 9.4's 3 directory arguments).
- **Deferred (non-blocking for local release; blocking only for cloud deployment / default-on promotion):**
  1. Clean-environment `pip install -r backend/requirements.txt` verification (pinning transitive `openai`/`httpx` if needed).
  2. Live `edge-tts`, live Gemini failover recovery, broader multi-topic Groq script quality, and async/proxy redirect coverage (before promoting `GROQ_FALLBACK_ENABLED=true` by default).
  3. Matched pre-adaptive E2E timing, live external image retrieval E2E exercise, Oracle Linux/ARM64 host validation, and multi-process shared Linux cache race.
  4. Experimental semantic slides planner reliability (`SEMANTIC_SLIDES_ENABLED=false`) and semantic animation spec validity (`SEMANTIC_ANIMATION_ENABLED=false`).
  5. Optional cleanup/ignore decision for the `14` unignored local sample JSON/txt files and historical `26` tracked `.mp4` assets / unused `cohere` deps in `backend/requirements.txt` & `Readme.md`.

---

## 9. Final Release Recommendation & Exact Selective Git Commands

**Recommendation:** Approve selective local staging & commit of the **93 exact files** to `wave2lip-integration` upon explicit owner sign-off. Do **not** execute automatically, and do **not** flip any default feature flag.

```powershell
# Verify index starts clean and only approved files will stage (no git add . / git add -A)
git status --short

git add -- `
  .gitignore ARCHITECTURE.md PROJECT_STATE.md Readme.md `
  backend/assets/semantic_icons/LICENSE backend/assets/semantic_icons/client.png `
  backend/assets/semantic_icons/compute.png backend/assets/semantic_icons/data_store.png `
  backend/assets/semantic_icons/decision.png backend/assets/semantic_icons/document.png `
  backend/assets/semantic_icons/energy.png backend/assets/semantic_icons/experiment.png `
  backend/assets/semantic_icons/measure.png backend/assets/semantic_icons/network.png `
  backend/assets/semantic_icons/process.png backend/assets/semantic_icons/sources.json `
  backend/assets/semantic_icons/table.png backend/assets/semantic_icons/time.png `
  backend/assets/semantic_icons_large/LICENSE backend/assets/semantic_icons_large/client.png `
  backend/assets/semantic_icons_large/compute.png backend/assets/semantic_icons_large/data_store.png `
  backend/assets/semantic_icons_large/decision.png backend/assets/semantic_icons_large/document.png `
  backend/assets/semantic_icons_large/energy.png backend/assets/semantic_icons_large/experiment.png `
  backend/assets/semantic_icons_large/measure.png backend/assets/semantic_icons_large/network.png `
  backend/assets/semantic_icons_large/process.png backend/assets/semantic_icons_large/sources.json `
  backend/assets/semantic_icons_large/table.png backend/assets/semantic_icons_large/time.png `
  backend/functions/image/advanced_semantic_visual.py backend/functions/image/generate_queries_function.py `
  backend/functions/image/get_image_function.py backend/functions/image/semantic_visual.py `
  backend/functions/pipeline/cache_utils.py backend/functions/pipeline/create_audio_image_function.py `
  backend/functions/script/llm_providers.py backend/functions/visual/visual_artifacts.py `
  backend/functions/visual/visual_renderer.py backend/functions/visual/visual_routing.py `
  backend/tests/test_cache_lookup_refactor.py backend/tests/test_cerebras_migration.py `
  backend/tests/test_chunk_id_alignment.py backend/tests/test_create_speech.py `
  backend/tests/test_hybrid_visual_engine.py backend/tests/test_image_providers.py `
  backend/tests/test_langgraph_pipeline.py backend/tests/test_phase3_4_narration_sync.py `
  backend/tests/test_pipeline_storyboard_integration.py backend/tests/test_prev_videos_cache.py `
  backend/tests/test_semantic_visual_matcher.py backend/tests/test_storyboard_planner.py `
  backend/tools/offline_pytest.py backend/tools/phase7_2_semantic_visual_prototype.py `
  backend/tools/phase7_3_advanced_visual_prototype.py backend/tools/prepare_semantic_icon_masks.py `
  backend/tools/test_phase7_5_semantic_slides.py backend/tools/test_phase7_6a_1_planner.py `
  backend/tools/test_phase7_6a_2_planner.py backend/tools/test_phase8_3a_groq_fallback.py `
  project_reports/handovers/phase7_1_semantic_visual_architecture_audit.md `
  project_reports/handovers/phase7_2_semantic_visual_prototype_report.md `
  project_reports/handovers/phase7_3_advanced_visual_prototype_report.md `
  project_reports/handovers/phase7_5_semantic_visual_integration_report.md `
  project_reports/handovers/phase7_6a_1_planner_reliability_report.md `
  project_reports/handovers/phase7_6a_2_structured_planner_report.md `
  project_reports/handovers/phase7_6a_3_planner_architecture_decision.md `
  project_reports/handovers/phase7_6a_4_deterministic_layout_implementation.md `
  project_reports/handovers/phase7_6a_5_offline_verification_report.md `
  project_reports/handovers/phase7_6a_5_root_cause_hotfix.md `
  project_reports/handovers/phase7_6a_6_live_planner_verification.md `
  project_reports/handovers/phase7_6a_7_model_comparison.md `
  project_reports/handovers/phase7_6a_8_corrected_model_evaluation.md `
  project_reports/handovers/phase7_6a_9_extended_qwen_validation.md `
  project_reports/handovers/phase7_6a_10_groq_model_evaluation.md `
  project_reports/handovers/phase7_6a_semantic_integration_verification.md `
  project_reports/handovers/phase7_6c_experimental_feature_closure.md `
  project_reports/handovers/phase8_1_groq_fallback_architecture.md `
  project_reports/handovers/phase8_2_groq_fallback_implementation.md `
  project_reports/handovers/phase8_3a_groq_offline_verification.md `
  project_reports/handovers/phase8_3a_1_provider_security_hotfix.md `
  project_reports/handovers/phase8_3a_2_final_offline_regression.md `
  project_reports/handovers/phase8_3b_groq_live_verification.md `
  project_reports/handovers/phase9_1_path_inventory.md `
  project_reports/handovers/phase9_1_repository_consolidation_audit.md `
  project_reports/handovers/phase9_2_test_maintenance_and_hygiene.md `
  project_reports/handovers/phase9_3_final_offline_regression.md `
  project_reports/release/phase9_4_consolidated_release_preparation.md `
  project_reports/validation/phase7_4_combined_semantic_visual_acceptance.md `
  project_reports/validation/phase8_4_groq_independent_acceptance.md `
  project_reports/validation/phase9_5_independent_release_acceptance.md

# Verify staged set = exactly 93 paths, zero dependency changes, clean whitespace
(git diff --cached --name-only | Measure-Object -Line).Lines
git diff --cached -- backend/requirements.txt
git diff --cached --check
```

### Proposed Commit Message
```text
chore(release): consolidate pipeline baseline, opt-in Groq fallback, and test hygiene

- Add opt-in synchronous plain-text Groq availability fallback (GROQ_FALLBACK_ENABLED=false)
  with redirect rejection, credential isolation, and Gemini final fallback in llm_providers.py
- Preserve default-off experimental semantic slides (SEMANTIC_SLIDES_ENABLED=false) and semantic
  animation (SEMANTIC_ANIMATION_ENABLED=false) with isolated cache keys and icon assets/licenses
- Migrate legacy backend/tests contracts, restore test visibility in .gitignore, and add
  socket-guarded backend/tools/offline_pytest.py (357 passed, 1 skipped, 36 subtests)
- Finalize documentation, bounded release audit, and Phase 7-9 handover/acceptance records
```
