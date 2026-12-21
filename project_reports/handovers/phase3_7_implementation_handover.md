# Phase 3.7 implementation handover

**Status — ready for independent testing with semantic animation opt-in.** The local smoke test still exposed chart routing and anchor generation misses. Default-on readiness remains subject to Gemini’s Phase 3.6 gates.

## Root causes and changes

| File and function | Before | After |
| --- | --- | --- |
| `backend/functions/script/storyboard_schema.py` — `STORYBOARD_ANIMATION_GUIDANCE` | The planners repeated animation guidance, and generated references often named inferred array slots or directions. Charts and tables were underspecified. | Both planners use one contract. It gives a declared pointer and destination example, states which kinds can serve as movement destinations or connector endpoints, and ties axes, curves, tables, arrays, hierarchies and processes to what the narration teaches. Narrated examples stay together so transitions can appear in the same visual. |
| `backend/functions/script/create_storyboard_function.py` — `create_storyboard()` and `_PLANNER_PROMPT_TEMPLATE` | The static slide rule and appended animation guidance competed. An invalid animation-enabled storyboard response could prompt a repair request. | The slide rule describes static visuals. A parseable storyboard retains per-scene validation and fallback. An invalid animation-enabled storyboard falls back through the existing deterministic chunker. |
| `backend/functions/script/langgraph_pipeline.py` — `generate_storyboard()` | The graph supplemented the common guidance and could call an LLM to repair an invalid animation-enabled storyboard. | One shared animation instruction block. Invalid animation-enabled responses reach the graph’s existing deterministic fallback. The pre-existing disabled-mode repair and provider fallback paths remain available. |
| `backend/functions/visual/semantic_animation.py` — `_semantic_output_schema()`, `_validate_semantic_spec()` | The generation schema allowed arbitrarily long anchors. The local contract only bounded characters. | Generated anchors are null or match the at-most-eight-word pattern. Local validation checks both eight whitespace-separated words and 120 characters. Existing movement cross-reference validation remains strict. Invalid or invented IDs are never redirected. |
| `backend/functions/visual/visual_renderer.py` — `_align_animation_timeline()` | The first available match could win even when a phrase had multiple plausible placements. Null anchors counted as supplied. | Alignment discards ellipsis anchors, counts actual supplied anchors, and uses estimated timing when repetition cannot be disambiguated. Ordered, one-for-one repeated phrases still match monotonically. Punctuation and case use the existing word normalization. |
| `backend/slide_utils.py` — `safe_slide_text()` | Musical accidentals were discarded during text sanitization. | Preserve ♭, ♯ and ♮ when the existing font can draw them. Otherwise render flat, sharp and natural. The existing math substitutions apply as before. |
| `backend/functions/video/combine_videos_function.py` — `combine_videos()` | A visual EOF could make FFmpeg `-shortest` cut narration during final assembly even when the animation segment mux was within one frame. | Clone the last composed visual frame through narration EOF. Retain the existing overlay, 30 FPS final encoding, AAC audio and stream-copy concat. |

Graphify’s existing report guided navigation. Functions and callers were checked in the working tree. No new dependencies, animation actions, topic-specific renderer branches, production LLM calls or TTS calls. The existing Edge TTS backoff runs only after a failed attempt. Sentence cues yield sentence-level estimates, and a long opening clause can still place several events late when the actual anchor phrases occur together. The prompt asks for short sentences for successive events. The 1–90 second guard, proportional alignment and static fallback still apply.

The code change is confined to the seven production files above, with one focused 87-line regression file and one 66-line live smoke script under `backend/tools/`. The existing stabilization test now checks one provider response and deterministic fallback for an invalid outer storyboard. The workspace already held earlier phases as uncommitted and untracked changes, so a repository-wide HEAD diff would overstate the Phase 3.7 production LOC delta.

## Development evidence

| Check | Result |
| --- | --- |
| Phase 3.6 baseline | 24/36 generated animation specs valid and rendered. Among valid specs, 24/24 rendered. Eight invalid movement references and four oversized anchors. |
| Final five-case live smoke, before the last prompt sentence grouping edit | 5/5 boards passed the strict JSON schema. Of three selected animations, 3/3 passed raw semantic checks and rendered to H.264 at 1280×720, 25 FPS. Normalization recovered 0 extra specs. Static decisions for Gradient Descent and Supply and Demand count as routing misses in this smoke. Five standalone requests, one per topic. |
| Visual selection | Binary Search used individual cells and a pointer. Power BI showed before and after tables. The cam follower selected a connected mechanism, although its generated animated narration omitted the earlier rise. An earlier Gradient Descent response rendered with a path and nodes. An earlier Supply and Demand response produced an unsupported connector endpoint and was rejected. |
| Raw anchor agreement | One of four supplied anchors matched its own scene verbatim and in order. The other three required estimated timing because the phrases were paraphrased or belonged to a different scene. Two steps used null. Word-count compliance and phrase fidelity are distinct checks. |
| Targeted and collectable regressions | The final focused run passed 42 tests and 30 subtests in 12.61 s. The broader collectable run passed 119 tests and 30 subtests, with 1 failure and 5 deselections in 18.47 s. The failure still calls retired `generate_image_queries`. Full collection reported two legacy errors for missing `functions/cache_utils.py` and removed `split_script_into_smart_chunks`. The earlier broader run also had two Docker mock tests fail when the configured Cerebras client took precedence over Gemini mocks. |
| Timing | Last five provider calls took 1.05–1.47 s each. The live MP4 renders took 1.075–3.896 s for 5–25 s clips. Both five-second offline chart renders used local CPU and took 1.632 s and 1.434 s. Prior smoke calls had 50–60 s provider stalls. These timings are local smoke measurements with different scene inputs. Matched production latency and peak memory remain for independent validation. |
| TCP assembly replay | Before, scene 0 AAC was 16.171 s against the original 16.200 s input, and scene 2 was 15.829 s against 15.912 s. With cloned video tail, those AAC tracks were 16.213 s and 15.915 s, including codec rounding. Final video duration changed from 69.457682 s to 69.519010 s and audio from 69.528333 s to 69.589667 s. The final video stream starts at 41.992 ms in both cases, leaving a roughly 29 ms difference between stream end timestamps. The raw duration-column delta remains about −71 ms. The animated source segment had a +32 ms A/V duration delta. |

## Samples and reproduction

Use the backend virtual environment and the existing FFmpeg binaries. The three final live visual samples are under `backend/tools/phase3_7_samples/live/` as `Binary Search-1.mp4`, `Power BI-1.mp4` and `Cam follower-1.mp4`. Saved JSON files include the two static-only responses. Offline chart examples are `backend/tools/phase3_7_samples/gradient_descent_offline.mp4` and `backend/tools/phase3_7_samples/chart_series_offline.mp4`. The existing-input TCP assembly replay is `backend/tools/phase3_7_samples/assembly/probe.mp4`. The live clip outputs are visual segments with no synthesized narration.

```powershell
$phasePython = "backend/.venv/Scripts/python.exe"
& $phasePython -m pytest backend/tools/test_phase3_7.py backend/tools/test_semantic_animation_stabilization.py -q
& $phasePython -m pytest backend/tests --collect-only -q
& $phasePython backend/tools/phase3_7_smoke.py
& $phasePython backend/tools/phase3_7_smoke.py "Gradient Descent" "Supply and Demand"
& $phasePython backend/tools/semantic_animation_poc.py --topic "Gradient Descent" --narration "The point moves along the loss curve." --duration 5 --spec backend/tools/semantic_animation_fixtures/gradient_descent.json --output backend/tools/phase3_7_samples/gradient_descent_offline.mp4
ffprobe -v error -show_entries stream=codec_type,codec_name,width,height,r_frame_rate,start_time,duration -of json "backend/tools/phase3_7_samples/assembly/probe.mp4"
```

Each smoke script invocation contacts the configured Cerebras provider once per selected topic and writes fresh outputs to the live sample directory. Preserve the existing evidence before rerunning if comparing raw outputs. The local JSON Schema check uses the installed `jsonschema` package.

## Gemini verification

1. Run the original Phase 3.6 topic matrix with the feature flag set to `true`. Preserve raw storyboard JSON before validation. Count strict first-shot specs, successful animation renders and suitable scene routes against their original denominators. Record deterministic normalization and static fallback separately. Recheck the original eight invalid destination categories using declared alternatives and invalid cases. Include the chart, table, array and mechanical process examples.
2. Compare each non-null anchor against its own narration. Count exact chronological matches, ambiguous repeats, unmatched phrases, null steps and estimated alignments separately. Compare long sentence cues to short sentence cues and avoid treating interpolated cue timing as exact word timing.
3. Review chart and table content, readable math and musical labels, collisions, clipping and presenter space on sampled frames. Check requested animation scenes for meaningful state changes. Apply the original educational quality and routing gates.
4. Compare source audio and final output with ffprobe and playback. Account for stream start times and AAC padding. Confirm segment A/V delta ≤40 ms, narration tails, final MP4 decoding and the 90-second fallback bound.
5. Repeat the 12 recovery scenarios and matched cold and warm production comparisons, including CPU-only static presenter and the flag disabled. Capture provider attempts, logical storyboard calls, TTS calls, peak memory and wall time on identical input. Keep the flag default-off until all independent gates pass.
