# Phase 9.3 — Final Offline Regression and Release Verification

**Repository:** `rushiBhatt01/Ai_tutor`  
**Branch:** `wave2lip-integration` (`HEAD ec9d448`)  
**Date:** 2026-12-26  
**Mode:** Verification only (zero production edits, zero test edits, zero dependency changes, zero live API/TTS requests, zero staging/deletion/commits)

---

## 1. Verdict

**PASS — Workspace and isolated release snapshot offline regressions match 100% (`357 passed, 1 skipped, 36 subtests passed, 0 failures, 0 collection errors, 0 blocked external socket events`).**

Recommend proceeding to **Phase 9.4 — Selective Cleanup and Release Preparation**, keeping **independent final acceptance reserved for Gemini**.

Active feature flags remain unchanged and disabled by default:
- `GROQ_FALLBACK_ENABLED=false`
- `SEMANTIC_SLIDES_ENABLED=false`
- `SEMANTIC_ANIMATION_ENABLED=false`

---

## 2. Maintained Offline Runner & Subprocess Safety (`backend/tools/offline_pytest.py`)

Inspected `backend/tools/offline_pytest.py` (41 lines):
- Inserts `backend/` on `sys.path` relative to its own path (no dependency on `temp/` or CWD).
- Sets `PYTHON_DOTENV_DISABLED=1`, forces `GROQ_FALLBACK_ENABLED=false`, `SEMANTIC_SLIDES_ENABLED=false`, `SEMANTIC_ANIMATION_ENABLED=false`, and sets synthetic `offline-placeholder` values for `CEREBRAS_API_KEY`, `GEMINI_API_KEY`, `GROQ_API_KEY`, and `GOOGLE_API_KEY`.
- Installs `sys.addaudithook(guard)` allowing `socket.connect` only to `127.0.0.1` / `::1` and `socket.getaddrinfo` only for `127.0.0.1` / `::1` / `localhost` / `None`. Any blocked event increments `blocked` and raises `OSError`, causing a nonzero exit (`exit_code or int(bool(blocked))`).
- Explicitly skips `test_create_speech_real_synthesis` (`Live Edge TTS CLI requires internet`).
- **Subprocess limitation & audit:** Python's `sys.addaudithook` does **not** sandbox external child processes. `Select-String` across `backend/tests/*.py` and `backend/tools/*.py` confirmed:
  - `test_create_speech.py` and `test_phase3_4_narration_sync.py` mock `subprocess.run` on every offline speech test (`test_create_speech_real_synthesis` is the only live `edge-tts` test and is skipped by the runner).
  - `test_phase3_7.py` invokes local `ffmpeg` / `ffprobe` on synthetic `lavfi` test clips in `tmp_path`.
  - Non-test prototype/asset scripts (`phase7_2_semantic_visual_prototype.py`, `phase7_3_advanced_visual_prototype.py`, `prepare_semantic_icon_masks.py`) are not collected by pytest.

---

## 3. Workspace vs. Isolated Snapshot Regression Results

All runs used `PYTHONUTF8=1`, `CPU_ONLY=true`, `CUDA_VISIBLE_DEVICES=-1`, `AVATAR_MODE=static`, `IMAGE_SEARCH_ENABLED=false`, and `backend/.venv/Scripts/python.exe` (`pytest 9.2.0`):

| Suite | Passed | Failed | Errors | Skipped | Subtests | Warnings | Blocked Sockets | Duration |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Migrated modules (`test_chunk_id_alignment.py`, `test_cache_lookup_refactor.py`, `test_pipeline_storyboard_integration.py`) | **15** | 0 | 0 | 0 | **6** | 0 | `[]` | 17.64 s |
| Focused regression (Phase 8.3A Groq + Phase 7.5/7.6A slides + cache + storyboard + `test_storyboard_planner.py`) | **186** | 0 | 0 | 0 | **6** | 1 | `[]` | 21.47 s |
| Broad workspace (`backend/tests backend/tools --continue-on-collection-errors -q -rs`) | **357** | 0 | 0 | **1** | **36** | 1 | `[]` | 26.63 s |
| **Isolated release snapshot** (`backend/tests backend/tools --continue-on-collection-errors -q -rs`) | **357** | 0 | 0 | **1** | **36** | 1 | `[]` | 30.31 s |

- **Exact parity:** Isolated snapshot matches broad workspace on every count (`357 passed`, `1` documented skip on `test_create_speech.py::test_create_speech_real_synthesis`, `36` subtests, `1` pre-existing `ChatOpenAI` `reasoning_effort` `UserWarning`, `0` failures, `0` collection errors, `0` blocked socket events).
- **Snapshot scope:** `281` regular candidate files (`204` tracked entries excluding the `backend/Wav2Lip` gitlink, plus `78` selected untracked release files). Excluded raw evidence (`temp/`, `backend/tools/phase3_7_samples/`, `semantic_animation_samples/`), `backend/.env`, `backend/apikeys.json`, `backend/runs/`, `backend/prev_videos/`, `backend/.venv/`, model checkpoints, `graphify-out/`, and scratch files (`img.py`, `slide.jpg`, `reder.py`).
- **Interpreter caveat:** Snapshot used the existing `backend/.venv` interpreter externally; clean-environment dependency installation from `backend/requirements.txt` remains unverified.

---

## 4. Feature Compatibility & Phase 9 Scope

- Existing Gamma-style Pillow slides, restricted image routing, cache publication/lookup, scene alignment, and checkpoint/resume tests all pass.
- Groq availability fallback remains accepted for local opt-in synchronous plain-text use only (`GROQ_FALLBACK_ENABLED=false` by default).
- Semantic slides and semantic animation remain experimental and disabled by default.
- Zero production source edits and zero new dependencies were introduced in Phase 9 (`backend/functions/*` changes predate Phase 9 from Phases 7–8).

---

## 5. Release Inventory, Documentation & Security Scan

- **Git visibility (`git check-ignore`):**
  - Visible to Git (exit `1`): `backend/tests/test_chunk_id_alignment.py`, `backend/tools/offline_pytest.py`.
  - Properly ignored (exit `0`): `backend/.env`, `backend/apikeys.json`, `temp/phase8_3b/control.txt`, `img.py`, `slide.jpg`, `reder.py`.
- **Assets & media:** `backend/assets/semantic_icons/` and `backend/assets/semantic_icons_large/` both contain `LICENSE` and `sources.json`. All `26` tracked MP4s in `frontend/topic2explanation/public/prev_videos/` are untouched (`git status --short` empty).
- **Documentation (`Readme.md#testing`):** All tested PowerShell commands match `backend/tools/offline_pytest.py` and reproduce cleanly against the isolated snapshot.
- **Bounded security scan (281 candidate files):** Scanned `212` text files (`<= 2 MiB`), excluded `52` binary files, `17` files `> 2 MiB`, and `1` gitlink (`backend/Wav2Lip`). Found **`0` matches** for provider key prefixes (`sk-`, `gsk_`, `AIza`, `csk-`, `nvapi-`), private key blocks, credential-bearing URLs, or local `Users/Rushi` paths. This is a bounded pattern check, not a complete secret audit (binaries, `>2 MiB` files, ignored files, Git history, and `temp/` raw evidence were excluded).

---

## 6. Graphify Freshness & Remaining Limitations

- **Graphify:** `test_pipeline_storyboard_integration.py` (`14:04:31`) was newer than `graphify-out/graph.json` (`14:02:11`), so ran `python -m graphify update . --no-cluster` (`78/78` uncached files re-extracted -> `2,121` nodes, `4,683` edges). Known harmless CLI/skill warning (`0.9.53` vs `0.17.1`) persists; no upgrade performed.
- **Remaining limitations (unchanged):** Clean-environment `pip install` from `requirements.txt`, live `edge-tts` speech synthesis, live Gemini recovery, broader multi-topic Groq quality, matched pre-adaptive E2E timing, and Oracle Linux/ARM64 host validation remain outside offline scope.

**Next step:** Proceed to **Phase 9.4 — Selective Cleanup and Release Preparation**, then reserve final independent acceptance for Gemini.
