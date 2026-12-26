# Phase 7.6A | Semantic slide production verification

**Verdict — offline integration passed. Live semantic generation is blocked for acceptance.** The paired planner run produced zero valid semantic specifications across 36 enabled scenes. Two enabled follow-ups using production categories also yielded none across six scenes. Keep both semantic flags off by default. This is developer verification on `wave2lip-integration` at the stable Git checkpoint `ec9d448c1fb961bbc175b1f7d9d8e2bd801ca4a9` with the Phase 7.5 edits in the working tree.

## Offline regression and visual evidence

The incoming Phase 7.5 suite reproduced **67/67 in 19.51 s**. After correction, **67/67 in 19.33 s** with no external socket attempts in either run. The suite covered all 17 saved stable JPEGs byte for byte with the flag unset, signed/decimal and labelled structures, single-pass process branching, bounded icon cache fallback, rounded borders, mixed reference/code/equation content and an unchanged presenter area with margin. It also exercised older slide specs, unsupported semantic fields, artifact hits and focus invalidation, publication failure behavior, case-insensitive lookup and Unicode filename/header safety. Independent U1–U7 fixture source was unavailable in the workspace. Report-derived cases and Phase 7.2/7.3 fixtures remain separately identified. [Incoming log](../../temp/phase7_6a/focused.txt) · [Final log](../../temp/phase7_6a/focused_final.txt)

The actual planner responses and their deterministic fallbacks produced 78 full-resolution 1280×720 slides. Inspected representative frames preserved signed values and zero for binary search and the matrix, the ordered Power Query stages, Cloud Computing request direction and light-reaction labels. Gradient Descent used deterministic text. Binary and matrix values appeared in the stable cards. Neither a stable diagram nor a fallback counts toward semantic enhancement. [Live planner contact sheet](../../temp/phase7_6a/planner_contact.jpg)

| Topic | Full-resolution enabled sample |
|---|---|
| Binary search | [Array and midpoint](../../temp/phase7_6a/planner_slides/01/images/seg_1.jpg) |
| Matrix operations | [Matrix A](../../temp/phase7_6a/planner_slides/03/images/seg_1.jpg) |
| Power Query transformation | [Transform CSV](../../temp/phase7_6a/planner_slides/05/images/seg_1.jpg) |
| Cloud computing | [Request flow](../../temp/phase7_6a/planner_slides/07/images/seg_1.jpg) |
| Photosynthesis | [Light reactions](../../temp/phase7_6a/planner_slides/09/images/seg_1.jpg) |
| Gradient descent | [Deterministic fallback](../../temp/phase7_6a/planner_slides/11/images/seg_1.jpg) |

## Bounded live planner measurements

One call to the existing batched planner per topic and mode with identical validated storyboard input within each pair. Four 3-scene topics and two 12-scene topics (schema maximum). The initial pairs used the planner's default KEY_CONCEPTS category so the optional field had opportunities in every scene. The two follow-ups used the real 3-scene intro/key-concepts/summary category sequence. The test suppressed SDK retries, set a 30 s Cerebras timeout and stopped requesting a provider in the current probe after HTTP 401, 403 or 429. No TTS or media generation ran during this probe. Responses and token figures were captured at the SDK boundary. Cerebras completion count includes its reasoning tokens. Gemini output is the reported candidate-token count.

| Topic | Scenes | Off provider | Off sec | Off prompt / output | On provider | On sec | On prompt / output | Outcome off / on |
|---|---:|---|---:|---:|---|---:|---:|---|
| Binary search | 3 | Cerebras | 1.452 | 838 / 630 | Cerebras | 1.209 | 1028 / 871 | LLM / LLM |
| Matrix operations | 3 | Cerebras | 1.426 | 865 / 1328 | Cerebras | 1.238 | 1055 / 816 | LLM / LLM |
| Power Query | 3 | Cerebras | 1.306 | 791 / 1162 | Cerebras 429 → Gemini | 4.748 | 907 / 613 | LLM / LLM |
| Cloud computing | 12 | Gemini | 2.550 | 1354 / 628 | Gemini | 4.318 | 1554 / 1451 | deterministic / LLM |
| Photosynthesis | 3 | Gemini | 1.635 | 712 / 258 | Gemini | 2.234 | 912 / 637 | LLM / LLM |
| Gradient descent | 12 | Gemini | 3.288 | 1510 / 1023 | Gemini | 3.237 | 1710 / 1060 | deterministic / deterministic |

- The original 12 batches made 13 completion requests, six Cerebras and seven Gemini, with one Cerebras 429. The HTTP hook recorded 25 calls including ancillary traffic. The follow-up recorded seven HTTP calls, including three completion POSTs and four Cerebras GETs. Across both probes there were 32 HTTP calls and 16 completion attempts. Five later initial invocations used Gemini directly after the quota cutoff. One initial invocation used Gemini after the Cerebras error. One follow-up called Gemini after an incomplete Cerebras response. Production retry policy is unchanged.
- All 12 original completions had parseable JSON and the expected number of scenes. Nine batches (36/72 scenes) passed production required-field normalization. Cloud Computing off and Gradient Descent in both modes failed the production MIN-bullet rule with two bullet points on KEY_CONCEPTS scenes, then rendered all scenes through the deterministic path. Those three fallback batches contained the other 36 scenes. Across enabled scenes, 24/36 were normalized LLM slides and 12/36 were deterministic. These are schema-preservation counts. Reviewed representative content had the expected values and steps. The probe did not independently grade every educational claim.
- Ten of 36 raw enabled scenes supplied optional metadata. **0/10 passed validation and 0/36 rendered a semantic enhancement.** The plain binary and matrix examples were structurally eligible subjects, but Cerebras omitted the optional field on all accepted original Cerebras responses. Gemini supplied wrapped role objects in Power Query, Cloud Computing and Photosynthesis. It also supplied incompatible layouts and a comparison-shaped matrix that used `items` rather than `rows`. Examples of unsuitable proposed roles included `data_store` for oxygen release and `table` for a request queue. Rejected metadata never reached the renderer. All 36 enabled scenes retained stable slides.
- Following the prompt correction, Matrix Operations used 1091 prompt tokens and all 2400 completion tokens on Cerebras (2140 reasoning), finished with `length` and returned truncated JSON. Its Gemini fallback succeeded with 1020 prompt / 264 output tokens. Total planner wall time 4.259 s. The Power Query follow-up passed required normalization at 1017 / 1055 tokens in 1.288 s. Both final responses omitted semantic metadata. Valid semantic output, role fidelity and first-shot budget adequacy remain unverified on live requests. No token cap increase or repair calls were added.
- The sample is small and provider availability changed within the batch. Paired measurements describe the observed calls. They do not establish generation-time parity.

[Raw paired responses and SDK measurements](../../temp/phase7_6a/planner.json) · [Follow-up measurements](../../temp/phase7_6a/planner_followup.json) · [Probe script](../../temp/phase7_6a/planner_probe.py)

## Targeted corrections and Graphify

- `backend/functions/image/generate_queries_function.py` now gives a literal string-role example and a rectangular matrix example. The original vague roles ellipsis coincided with object-shaped roles from Gemini. The follow-up did not establish a higher enhancement rate, so it remains an escalation item. The disabled planner prompt is unchanged.
- `backend/functions/visual/visual_artifacts.py` restores mode-independent storyboard provenance. The same scene's validated titles, bullets and layout should remain available through a late resume. Render reuse still requires a matching prepared-image path and digest, matching semantic metadata, and a separate encoded artifact key per mode. The final topic cache still namespaces enabled entries.
- `backend/tools/test_phase7_5_semantic_slides.py` extends the existing test for same-storyboard copy and cache identity across off/on switches, in addition to highlight invalidation. Production delta relative to Phase 7.5 is **+3/-5 (net -2)**, plus 14 net test lines. No dependencies added.
- Checked branch and incoming graph, traced planning, rendering, fallback, cache and DAG with targeted Graphify queries, and cross-checked source. AST refresh via `backend/.venv/Scripts/graphify.exe update . --no-cluster` completed with 1,885 nodes and 4,316 edges. Final `check-update .` returned 0. The existing CLI 0.9.53 / skill 0.17.1 warning remains.

## CPU worker, checkpoint and cache evidence

Five controlled outputs ran the production Pillow and FFmpeg worker with static Sophia. Two used the saved Power Query planner output, one per mode. Three reused the same saved Binary Search storyboard and copy with a **controlled** five-item array and midpoint highlight added for the worker check. The harness replaced provider results with saved specs and TTS with 8, 9 and 10 second WAV tones. It exercised real manifests, checkpoint selection, slide/video rendering, presenter compositing and artifact publication to a temporary cache. No outside retrieval or live speech was required.

| Run | Actual resume stage | Panel result | Evidence |
|---|---|---|---|
| Power Query off | audio_tts | Stable | [MP4](../../temp/phase7_6a/worker/live_4_0_off/final_video.mp4) |
| Power Query on | audio_tts | Stable, zero accepted semantic metadata | [MP4](../../temp/phase7_6a/worker/live_5_0_on/final_video.mp4) |
| Controlled binary on | audio_tts | Array and zero highlighted | [MP4](../../temp/phase7_6a/worker/controlled_0_on/final_video.mp4) |
| Controlled binary off | stitching | Stable cards preserved the planned title, bullets and values | [MP4](../../temp/phase7_6a/worker/controlled_1_off/final_video.mp4) |
| Controlled binary on again | stitching | Array and zero highlight restored | [MP4](../../temp/phase7_6a/worker/controlled_2_on/final_video.mp4) |

Before planning, the DAG selected audio_tts and the preparation adapter invoked planning once. After planning, the DAG selected stitching without planning or TTS calls. Both toggles produced cache misses as expected. The earlier offline test verified a same-mode cache hit and invalidation on focus change with stable input hashes. Artifact specs reflected semantic metadata only in the enabled controlled runs. Topic cache publication matched the source MP4 SHA-256, selected the proper mode and casing and bypassed worker execution on a hit. Unicode and safe Content-Disposition cases passed in the existing offline suite. [Worker manifests and probes](../../temp/phase7_6a/worker.json) · [Worker log](../../temp/phase7_6a/worker.log)

All five final MP4s were 1280×720 H.264/AAC, with audio tones in scene order. The three toggled replays had identical input audio hashes. Inspected actual frame grabs at 9 s showed the expected scene and a presenter inside the existing reserve. Final tracks measured 27.057 s video and 27.136 s audio, about 79 ms of duration difference in both modes. Nominal output was 30 FPS and average rate was approximately 29.97 FPS in this concat. A first, deliberately short replay tripped the existing avatar file-size minimum in the DAG and a test assumption about ffprobe r_frame_rate. The final fixture uses representative-length audio and records both frame-rate fields. The media difference was common to both modes and is still a Phase 7.6B measurement item. Tone ordering and timestamp checks verify media alignment. Speech and lip-sync quality were outside this CPU static test. [Presenter frame comparisons](../../temp/phase7_6a/worker_contact.jpg)

## Remaining blockers

- Live enhancement reliability remains at zero in the sampled invocations. Review the planner contract and large-batch required-content reliability before independent acceptance. The Cerebras 429 prevented a same-provider 12-scene pair. A 2400-token cap hit was demonstrated on a short run. Findings do not justify raising the budget by themselves.
- Missing icon cases exercised new rendering in the offline guarded tests. Provider-side metadata was never good enough to exercise those cases in a live output. Role semantics still depend on factual planner choices and visual review.
- Late resume preserves static copy. A semantic slide whose previous reference asset is unavailable may fall back without the reference. Reference/code/equation inclusion was verified in the focused renderer fixtures. Live retrieval and retained reference behavior across checkpoint toggles were outside the controlled worker sample.
- Full regression, matched throughput and independent visual acceptance remain pending.

## Phase 7.6B benchmark instructions

Run from the repository root. Preserve the 7.6A evidence directory before regenerating probe output.

```powershell
$env:PYTHONPATH="backend;backend/tools"
$env:PYTHONUTF8="1"
$env:CPU_ONLY="true"
$env:CUDA_VISIBLE_DEVICES="-1"
$env:AVATAR_MODE="static"
$env:IMAGE_SEARCH_ENABLED="false"
$env:SEMANTIC_ANIMATION_ENABLED="false"
$env:SEMANTIC_SLIDES_ENABLED="false"
backend/.venv/Scripts/python.exe temp/phase5_5/offline_pytest.py backend/tools/test_phase7_5_semantic_slides.py backend/tools/test_phase5_2_slides.py backend/tools/test_cache_publication_hotfix.py backend/tools/test_semantic_animation_stabilization.py::SemanticAnimationStabilizationTests::test_visual_pipeline_falls_back_to_static_when_animation_fails -q --tb=short
backend/.venv/Scripts/python.exe temp/phase7_6a/worker_replay.py *> temp/phase7_6a/worker.log
ffprobe -v error -show_entries stream=codec_name,width,height,duration,r_frame_rate,avg_frame_rate -of json temp/phase7_6a/worker/controlled_2_on/final_video.mp4
```

The command above reproduces the verification, including toggled resume. For matched cold timings in Phase 7.6B, call `run_video(board, planned, case, [enabled])` from the same replay file for each mode with identical board and normalized spec, including known-good optional metadata. Use distinct case names and fresh run IDs, alternate order, take at least three pairs, and report median/p95 with raw timings. Replay the same metadata and WAVs with fixed resolution, presenter, FFmpeg and CPU settings. Compare a legacy-only spec too. For warm timing on identical inputs, use `[enabled, enabled]` and confirm cache hits from the artifact manifest. Keep topic-cache hits separate from worker timings. Measure planner, TTS and retrieval separately using existing logs or controlled response/cached reference replay. Compare local scene rendering, encoding, total wall time and peak process RSS. Check scene boundaries and final audio/video durations with ffprobe. Record the fraction of eligible scenes that visibly render an approved enhancement.

If another live probe is authorized, run `backend/.venv/Scripts/python.exe temp/phase7_6a/planner_probe.py` with `PHASE76A_FOLLOWUP` unset for paired 3/12-scene tests, or set it to `true` for the two enabled short checks. Capture finish reasons, normalization omissions and fallback sources at 2400 tokens. Publication smoke used temp storage only. No deployment, commit or push.
