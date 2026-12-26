"""Static visual scene rendering and artifact manifest orchestration."""

import copy
import json
import os
import re
import subprocess
import time
import unicodedata
from statistics import median
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Optional

from functions.visual.visual_routing import semantic_slides_enabled
from functions.visual.visual_acceptance import AttemptBudget, Check, candidate_checks, evaluate_checks
from functions.visual.visual_artifacts import (
    ImageSource,
    VisualArtifact,
    VisualManifest,
    VisualSpecSummary,
    VisualValidation,
    atomic_output,
    file_sha256,
    load_visual_manifest,
    probe_visual_video,
    save_visual_manifest,
    visual_cache_key,
    visual_scene_fingerprint,
)

_VISUAL_STRATEGIES = {"web_image", "pillow", "hybrid_image", "hybrid_gif", "semantic_animation"}


def visual_worker_limit(value=None) -> int:
    """Parse the configured scene worker count and enforce the hard resource cap."""
    raw = value if value is not None else os.environ.get("VISUAL_RENDER_WORKERS", "2")
    try:
        return max(1, min(4, int(raw)))
    except (TypeError, ValueError):
        return 2


def validate_visual_spec_alignment(scenes, visual_specs):
    """Validate spec IDs and route choices before any renderer receives a scene."""
    from functions.visual.visual_spec import VisualSpec

    spec_by_id = {}
    for raw_spec in visual_specs or []:
        spec = VisualSpec.model_validate(raw_spec)
        if spec.scene_id in spec_by_id:
            raise ValueError(f"Duplicate visual specification for scene {spec.scene_id}")
        spec_by_id[spec.scene_id] = VisualSpecSummary.model_validate(spec.model_dump(mode="json"))
    if set(spec_by_id) != set(scenes):
        raise ValueError("Validated visual specs must match storyboard scene IDs")
    for scene_id, scene in scenes.items():
        if spec_by_id[scene_id].visual_type != scene.visual_type:
            raise ValueError(f"Visual spec strategy mismatch for scene {scene_id}")
    return spec_by_id


def _extract_concept_bullets(steps: List[str], narration: str = "") -> List[str]:
    """Filter synthetic node placeholders and return clean bullet statements."""
    cleaned = [str(s).strip() for s in (steps or []) if str(s).strip()]
    meaningful = [
        item for item in cleaned
        if len(item) > 2
        and not re.match(r"^(?:start at|visit|move to)\s+node\s+[A-Za-z0-9]+$", item, re.I)
    ]
    if meaningful:
        return meaningful[:6]
    if narration:
        sentences = [
            part.strip()
            for part in re.split(r"(?<=[.!?])\s+", narration.strip())
            if len(part.strip()) > 8
        ]
        if sentences:
            return sentences[:6]
    return ["Conceptual overview of the topic."]


def _render_scene_concept_slide(
    scene,
    output_image_path: str,
    steps: Optional[List[str]] = None,
    title_override: Optional[str] = None,
    spec=None,
) -> None:
    """Render a clean 1280x720 concept slide using the primary Pillow slide renderer."""
    from functions.image.get_image_function import SlideCanvasRenderer
    from slide_utils import slide_layout

    os.makedirs(os.path.dirname(output_image_path) or ".", exist_ok=True)
    spec = spec or {}
    titles = (spec.get("title"), title_override, getattr(scene, "on_screen_text", ""), getattr(scene, "key_concept", ""))
    title = next((v.strip() for v in titles if isinstance(v, str) and v.strip()), "Topic Overview")
    narration = getattr(scene, "narration", "") if scene is not None else ""
    visual_query = getattr(scene, "visual_query", "") if scene is not None else ""
    layout = slide_layout(spec.get("layout_type"))
    # An unordered list of required features cannot establish a chronology.
    defaults = getattr(scene, "must_show", None) or []
    nodes = spec.get("diagram_nodes")
    if not isinstance(nodes, list):
        nodes = defaults
        if nodes and layout in ("flowchart", "cycle", "concept_map", "triple", "semantic_triple", "process_steps", "timeline"):
            layout = "concept_cards"
    bullets = _extract_concept_bullets(steps or [], narration=narration)
    supplied = spec.get("bullets")
    if isinstance(supplied, list):
        bullets = [x.strip() for x in supplied if isinstance(x, str) and x.strip()] or bullets
    renderer = SlideCanvasRenderer()
    with atomic_output(output_image_path) as temporary:
        renderer.render_slide(
            title=title,
            category=spec.get("category", "KEY_CONCEPTS"),
            bullets=bullets,
            code_snippet=spec.get("code_snippet"),
            save_path=temporary,
            visual_query=visual_query,
            diagram_nodes=[x for x in nodes if isinstance(x, str)],
            layout_type=layout,
            semantic_visual=spec.get("semantic_visual"),
            table_rows=spec.get("table_rows") if isinstance(spec.get("table_rows"), list) else [],
            equation=spec.get("equation") if isinstance(spec.get("equation"), str) else "",
        )


def _slide_render_data(validated_spec, legacy_record, scene):
    data = dict(getattr(validated_spec, "input_data", {}) or {})
    if scene is not None and legacy_record and legacy_record.get("scene_fingerprint") == visual_scene_fingerprint(scene):
        for key, value in legacy_record.items():
            data.setdefault(key, value)
    visual = data.pop("semantic_visual", None)
    if visual and semantic_slides_enabled():
        from functions.image.semantic_visual import validated_visual
        if validated_visual(visual, data.get("layout_type"), data.get("diagram_nodes") or [],
                            data.get("category", "KEY_CONCEPTS")):
            data["semantic_visual"] = visual
    return data


def _render_semantic_scene(scene, audio_path, output_path):
    from functions.visual.semantic_animation import render_semantic_animation, validate_semantic_spec

    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", audio_path],
        capture_output=True, text=True, check=True, timeout=10,
    )
    duration = float(probe.stdout.strip())
    if not 1 <= duration <= 90:
        raise ValueError("Narration duration is outside the animation renderer's 1–90 second limit")
    spec = copy.deepcopy(validate_semantic_spec(scene.animation_spec, duration))
    subtitle_path = os.path.splitext(audio_path)[0] + ".srt"
    spec, alignment = _align_animation_timeline(spec, scene.narration, duration, subtitle_path)
    validate_semantic_spec(spec, duration)
    with atomic_output(output_path) as temporary_video:
        animation_path = os.path.join(os.path.dirname(temporary_video), "animation.mp4")
        render_seconds = render_semantic_animation(spec, animation_path, duration)
        mux_started = time.perf_counter()
        subprocess.run(
            ["ffmpeg", "-y", "-i", animation_path, "-i", audio_path,
             "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac",
             temporary_video],
            check=True, capture_output=True, timeout=min(120, max(60, duration + 30)),
        )
        alignment["render_seconds"] = render_seconds
        alignment["mux_seconds"] = round(time.perf_counter() - mux_started, 3)
    return alignment


def _words(text):
    normalized = unicodedata.normalize("NFKC", str(text)).casefold()
    return re.findall(r"[^\W_]+", normalized, flags=re.UNICODE)


def _edge_subtitle_words(path):
    if not os.path.isfile(path):
        return []
    try:
        with open(path, encoding="utf-8-sig") as stream:
            content = stream.read()
    except (OSError, UnicodeError):
        return []
    words = []
    timestamp = re.compile(r"(\d{2}:\d{2}:\d{2}[,.]\d{3})\s+-->\s+(\d{2}:\d{2}:\d{2}[,.]\d{3})")
    def seconds(value):
        hh, mm, rest = value.replace(",", ".").split(":")
        return int(hh) * 3600 + int(mm) * 60 + float(rest)
    for block in re.split(r"\n\s*\n", content.strip()):
        lines = block.splitlines()
        timing_index = next((i for i, line in enumerate(lines) if timestamp.search(line)), None)
        if timing_index is None:
            continue
        match = timestamp.search(lines[timing_index])
        cue_words = _words(" ".join(lines[timing_index + 1:]))
        start, end = seconds(match.group(1)), seconds(match.group(2))
        if end < start:
            continue
        for index, word in enumerate(cue_words):
            words.append((word, start + (end - start) * index / max(1, len(cue_words)), start + (end - start) * (index + 1) / max(1, len(cue_words)), len(cue_words) == 1))
    return words


def _align_animation_timeline(spec, narration, duration, subtitle_path):
    steps = sorted(spec["steps"], key=lambda step: float(step["t_start"]))
    spans = [float(step["t_end"]) - float(step["t_start"]) for step in steps]
    latest_start = max(0.0, duration - spans[-1])
    original_last_start = max(float(steps[-1]["t_start"]), 0.0)
    fallback_starts = [
        (float(step["t_start"]) / original_last_start * latest_start) if original_last_start else 0.0
        for step in steps
    ]
    boundary_words = _edge_subtitle_words(subtitle_path)
    spoken_words = _words(narration)
    boundary_tokens = [word for word, _, _, _ in boundary_words]
    spoken_cursor = boundary_cursor = 0
    matched, unmatched = {}, []
    for index, step in enumerate(steps):
        anchor = step.get("narration_anchor")
        phrase = _words(anchor) if isinstance(anchor, str) else []
        if not phrase:
            continue
        if "..." in anchor or "…" in anchor:
            unmatched.append(index)
            continue
        def find_phrase(tokens, cursor):
            hits = [at for at in range(cursor, len(tokens) - len(phrase) + 1) if tokens[at:at + len(phrase)] == phrase]
            if len(hits) > 1:
                remaining = sum(_words(s.get("narration_anchor") or "") == phrase for s in steps[index:])
                if len(hits) != remaining:
                    return None
            return hits[0] if hits else None
        spoken_at = find_phrase(spoken_words, spoken_cursor)
        boundary_at = find_phrase(boundary_tokens, boundary_cursor)
        if spoken_at is None or boundary_at is None:
            unmatched.append(index)
            continue
        spoken_cursor = spoken_at + len(phrase)
        boundary_cursor = boundary_at + len(phrase)
        matched[index] = (boundary_words[boundary_at][1], all(item[3] for item in boundary_words[boundary_at:boundary_at + len(phrase)]))

    scheduled, previous_end = [], 0.0
    for index, (step, span) in enumerate(zip(steps, spans)):
        target = matched[index][0] if index in matched else fallback_starts[index]
        remaining = sum(spans[index:])
        latest = max(previous_end, duration - remaining)
        start = max(previous_end, min(target, latest))
        step["t_start"], step["t_end"] = round(start, 3), round(start + span, 3)
        previous_end = start + span
        scheduled.append(start)
    exact = [index for index, (_, precise) in matched.items() if precise]
    errors = [abs(scheduled[index] - matched[index][0]) for index in exact]
    anchor_count = sum(bool(_words(s.get("narration_anchor") or "")) for s in steps)
    if matched and len(matched) == anchor_count and len(exact) == len(matched):
        mode = "timestamp_based"
    elif matched:
        mode = "mixed_estimated" if exact else "sentence_estimated"
    else:
        mode = "proportional_estimate"
    alignment = {
        "mode": mode,
        "timing_precision": "word-boundary" if mode == "timestamp_based" else ("sentence-level estimate" if matched else "proportional estimate"),
        "matched_anchors": len(matched),
        "unmatched_steps": unmatched,
        "median_anchor_error_seconds": round(median(errors), 3) if errors else None,
    }
    spec["steps"] = steps
    return spec, alignment


def render_all_visual_scenes(run_dir: str, storyboard=None, visual_specs=None) -> List[str]:
    """Render slide/media videos for visual scenes and record artifacts in visual_manifest.json."""
    from functions.video.create_image_videos_function import create_image_videos
    from functions.visual.visual_routing import route_storyboard

    if storyboard:
        route_storyboard(storyboard)
    has_animation = bool(storyboard and any(scene.visual_type == "semantic_animation" for scene in storyboard.scenes))
    max_workers = 1 if has_animation else visual_worker_limit()
    if storyboard and visual_specs is None:
        from functions.script.langgraph_pipeline import _validated_visual_specs
        visual_specs = _validated_visual_specs(storyboard)
    scenes = {scene.scene_id: scene for scene in storyboard.scenes} if storyboard else {}
    if storyboard and len(scenes) != len(storyboard.scenes):
        raise ValueError("Duplicate storyboard scene IDs")
    spec_by_id = validate_visual_spec_alignment(scenes, visual_specs) if storyboard else {}
    if not storyboard:
        for filename in os.listdir(os.path.join(run_dir, "audio")):
            stem, extension = os.path.splitext(filename)
            if extension.lower() in (".wav", ".mp3"):
                if not stem.startswith("seg_") or not stem[4:].isdigit():
                    raise ValueError(f"Unsupported audio chunk ID: {stem}")
                scenes[int(stem[4:])] = None
    try:
        previous_manifest = load_visual_manifest(run_dir)
    except (OSError, ValueError, TypeError):
        previous_manifest = None
    previous_by_id = {
        item.scene_id: item for item in previous_manifest.scenes
    } if previous_manifest else {}
    manifest = VisualManifest(scenes=[
        VisualArtifact(
            scene_id=scene_id,
            artifact_id=f"seg_{scene_id}",
            requested_strategy=(
                getattr(scenes[scene_id], "visual_type", "pillow")
                if getattr(scenes[scene_id], "visual_type", "pillow") in _VISUAL_STRATEGIES
                else "pillow"
            ),
            routing_rationale=getattr(scenes[scene_id], "visual_rationale", None),
            spec=spec_by_id.get(scene_id),
        )
        for scene_id in sorted(scenes)
    ])
    legacy_manifest_path = os.path.join(run_dir, "visual_manifest.json")
    legacy_records = {}
    if os.path.isfile(legacy_manifest_path):
        try:
            with open(legacy_manifest_path, encoding="utf-8") as stream:
                legacy_records = {f"seg_{record['scene_id']}": record for record in json.load(stream)}
            for artifact in manifest.scenes:
                record = legacy_records.get(artifact.artifact_id, {})
                scene = scenes.get(artifact.scene_id)
                image_path = os.path.join(run_dir, "images", f"{artifact.artifact_id}.jpg")
                provenance_matches = bool(
                    scene is not None
                    and record.get("scene_fingerprint") == visual_scene_fingerprint(scene)
                    and os.path.abspath(record.get("selected_image_path", "")) == os.path.abspath(image_path)
                    and os.path.isfile(image_path)
                    and record.get("slide_sha256") == file_sha256(image_path)
                    and record.get("image_search_used") is True
                )
                source_url = record.get("source_url")
                asset_url = record.get("asset_url")
                source_provider = record.get("selected_image_source")
                if (
                    provenance_matches and source_url and asset_url and record.get("creator")
                    and record.get("license_id") and record.get("attribution")
                    and source_provider in {"pixabay", "wikimedia_commons", "unsplash", "pexels"}
                    and artifact.requested_strategy in {"web_image", "hybrid_image", "hybrid_gif"}
                ):
                    artifact.source = ImageSource(
                        source_url=source_url,
                        asset_url=asset_url,
                        creator=record.get("creator"),
                        license_id=record.get("license_id"),
                        license_url=record.get("license_url"),
                        attribution=record.get("attribution"),
                        retrieved_at=record.get("retrieved_at"),
                        semantic_score=record.get("similarity_score"),
                        quality_score=record.get("quality_score"),
                        required_feature_scores=record.get("required_feature_scores", {}),
                        excluded_feature_scores=record.get("excluded_feature_scores", {}),
                    )
                    artifact.actual_strategy = artifact.requested_strategy
        except (OSError, ValueError, KeyError, TypeError):
            pass
    save_visual_manifest(run_dir, manifest)

    def render_one(artifact_index):
        artifact = manifest.scenes[artifact_index]
        chunk_id = artifact.artifact_id
        scene = scenes[artifact.scene_id]
        validated_spec = spec_by_id.get(artifact.scene_id)
        slide_spec = _slide_render_data(validated_spec, legacy_records.get(chunk_id, {}), scene)
        if artifact.source:
            artifact.actual_strategy = artifact.requested_strategy
        audio_path = os.path.join(run_dir, "audio", f"{chunk_id}.wav")
        image_path = os.path.join(run_dir, "images", f"{chunk_id}.jpg")
        scene_identity = scene if scene is not None else {"scene_id": artifact.scene_id}
        if artifact.requested_strategy == "semantic_animation":
            boundary_path = os.path.join(run_dir, "audio", f"{chunk_id}.srt")
            scene_identity = {
                **(scene.model_dump(mode="json") if hasattr(scene, "model_dump") else (scene or {})),
                "edge_boundary_sha256": file_sha256(boundary_path) if os.path.isfile(boundary_path) else None,
            }
        if artifact.spec:
            artifact.spec.input_data.pop("semantic_visual", None)
            if "semantic_visual" in slide_spec:
                artifact.spec.input_data["semantic_visual"] = slide_spec["semantic_visual"]
        artifact.cache_key = visual_cache_key(
            scene=scene_identity,
            audio_path=audio_path,
            image_path=image_path,
            image_identity=artifact.source.model_dump(mode="json") if artifact.source else None,
            strategy=artifact.requested_strategy,
            semantic_visual=slide_spec.get("semantic_visual"),
        )
        previous = previous_by_id.get(artifact.scene_id)
        cached_path = os.path.join(run_dir, previous.output_path or "") if previous else ""
        cache_valid = bool(
            artifact.cache_key and previous and previous.cache_key == artifact.cache_key
            and previous.status in {"rendered", "accepted"}
            and previous.validation.semantic == "passed"
            and previous.validation.acceptance is not None
            and previous.validation.acceptance.verdict.value == "accepted"
            and previous.output_path == f"image_videos/{chunk_id}.mp4"
            and previous.sha256 and os.path.isfile(cached_path)
        )
        if cache_valid:
            try:
                cache_valid = (
                    file_sha256(cached_path) == previous.sha256
                    and probe_visual_video(cached_path) == previous.media
                )
            except Exception:
                cache_valid = False
        if cache_valid:
            previous.cache_status = "hit"
            previous.elapsed_seconds = 0.0
            return previous, cached_path, None

        artifact.cache_status = "miss"
        render_started = time.perf_counter()
        budget = AttemptBudget(max_attempts=2)
        budget.begin()
        artifact.attempt_count = budget.attempts
        video_path = None
        try:
            scene_render_evidence = []
            artifact.actual_strategy = artifact.requested_strategy if artifact.requested_strategy == "semantic_animation" else (
                artifact.requested_strategy
                if (artifact.source and artifact.requested_strategy in {"web_image", "hybrid_image", "hybrid_gif"})
                else "pillow"
            )
            legacy_record = legacy_records.get(chunk_id, {})
            slide_is_current = bool(
                scene is not None
                and legacy_record.get("scene_fingerprint") == visual_scene_fingerprint(scene)
                and legacy_record.get("semantic_visual") == slide_spec.get("semantic_visual")
                and os.path.abspath(legacy_record.get("selected_image_path", "")) == os.path.abspath(image_path)
                and os.path.isfile(image_path)
                and legacy_record.get("slide_sha256") == file_sha256(image_path)
            )
            if artifact.requested_strategy in {"web_image", "hybrid_image", "hybrid_gif"} and not artifact.source:
                artifact.fallback_reason = "No media passed validation; Pillow selected."
                if not slide_is_current:
                    _render_scene_concept_slide(scene, image_path, spec=slide_spec)
                    scene_render_evidence.append("Pillow concept slide generated from the current storyboard scene")
                else:
                    scene_render_evidence.append("Pillow concept slide preserved from the current storyboard scene")
            elif artifact.requested_strategy in {"pillow", "hybrid_image", "hybrid_gif"}:
                if slide_is_current:
                    scene_render_evidence.append("Pillow slide provenance matches the current storyboard scene")
                else:
                    _render_scene_concept_slide(scene, image_path, spec=slide_spec)
                    artifact.fallback_reason = "Unverified or stale Pillow slide replaced with a scene-specific concept slide."
                    scene_render_evidence.append("Pillow fallback from current storyboard scene")
            relative_path = f"image_videos/{chunk_id}.mp4"
            video_path = os.path.join(run_dir, relative_path)
            if artifact.requested_strategy == "semantic_animation":
                try:
                    if not slide_is_current:
                        _render_scene_concept_slide(scene, image_path, spec=slide_spec)
                    sync = _render_semantic_scene(scene, audio_path, video_path)
                    probe_visual_video(video_path)
                    artifact.trace_events.append({"type": "narration_sync", **sync})
                    scene_render_evidence.append("Validated semantic animation rendered and muxed with scene narration")
                except Exception as animation_error:
                    artifact.actual_strategy = "pillow"
                    artifact.fallback_reason = f"Animation fallback: {type(animation_error).__name__}: {animation_error}"[:240]
                    print(f"[Visual fallback] {chunk_id} semantic animation failed; using Pillow slide: {animation_error}")
                    scene_render_evidence.append("Pillow slide used after semantic animation failure")
            if artifact.actual_strategy != "semantic_animation":
                while True:
                    try:
                        create_image_videos(run_dir, chunk_ids=[chunk_id])
                        break
                    except Exception as conversion_error:
                        retry_result = evaluate_checks([Check(
                            name="media",
                            passed=False,
                            reason_code="media_conversion_failed",
                            evidence=[str(conversion_error)],
                            retryable=True,
                        )], budget)
                        artifact.attempts.append(retry_result)
                        if not budget.can_attempt:
                            raise
                        budget.begin()
                        artifact.attempt_count = budget.attempts
            artifact.media = probe_visual_video(video_path)
            artifact.sha256 = file_sha256(video_path)
            artifact.output_path = relative_path
            semantic_pass = (
                artifact.actual_strategy == "semantic_animation"
                or (artifact.actual_strategy in {"web_image", "hybrid_image", "hybrid_gif"}
                and bool(
                    artifact.source and artifact.source.creator
                    and artifact.source.license_id and artifact.source.attribution
                ))
            )
            if (
                artifact.actual_strategy == "pillow" and scene is not None
                and (getattr(scene, "key_concept", "") or getattr(scene, "on_screen_text", ""))
                and os.path.isfile(image_path)
                and any("Pillow" in evidence for evidence in scene_render_evidence)
            ):
                semantic_pass = True
            acceptance = evaluate_checks(candidate_checks(
                spec_valid=(scene is None or bool(getattr(scene, "narration", "") and getattr(scene, "key_concept", ""))),
                media_valid=True,
                semantic_valid=True if semantic_pass else None,
                algorithm_valid=None,
                source_eligible=(
                    bool(
                        artifact.source and artifact.source.creator
                        and artifact.source.license_id and artifact.source.attribution
                    )
                    if artifact.actual_strategy in {"web_image", "hybrid_image", "hybrid_gif"}
                    else None
                ),
            ), budget)
            artifact.validation = VisualValidation(
                media="passed",
                semantic="passed" if semantic_pass else "uncertain",
                evaluator_version=acceptance.evaluator_version,
                evidence=[
                    "ffprobe media contract",
                    *scene_render_evidence,
                    f"acceptance decision: {acceptance.decision.value}",
                    "sha256 recorded",
                ],
                acceptance=acceptance,
            )
            artifact.attempts.append(acceptance)
            if acceptance.verdict.value == "accepted":
                artifact.status = "accepted"
            else:
                artifact.status = "failed"
                artifact.error = "Visual acceptance was uncertain or rejected; scene excluded from composition."
        except Exception as error:
            artifact.status = "failed"
            artifact.error = str(error)
            failure_result = evaluate_checks(candidate_checks(
                spec_valid=(scene is None or bool(getattr(scene, "narration", "") and getattr(scene, "key_concept", ""))),
                media_valid=False,
            ), budget, hard_failure=True)
            if artifact.attempts and artifact.attempts[-1].attempt == failure_result.attempt:
                artifact.attempts[-1] = failure_result
            else:
                artifact.attempts.append(failure_result)
            artifact.attempt_count = budget.attempts
            artifact.validation = VisualValidation(
                media="failed",
                semantic="uncertain",
                evaluator_version=failure_result.evaluator_version,
                evidence=[str(error), f"acceptance decision: {failure_result.decision.value}"],
                acceptance=failure_result,
            )
        artifact.elapsed_seconds = round(time.perf_counter() - render_started, 3)
        return (
            artifact,
            (video_path if artifact.status in {"accepted", "rendered"} else None),
            (chunk_id if artifact.status == "failed" else None),
        )

    indexed_results = {}
    with ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="visual-scene") as pool:
        futures = {pool.submit(render_one, index): index for index in range(len(manifest.scenes))}
        try:
            for future in as_completed(futures):
                index = futures[future]
                try:
                    indexed_results[index] = future.result()
                except Exception as error:
                    artifact = manifest.scenes[index]
                    artifact.status = "failed"
                    artifact.error = str(error)
                    indexed_results[index] = (artifact, None, artifact.artifact_id)
        except BaseException:
            for future in futures:
                future.cancel()
            raise

    rendered_files = []
    failures = []
    for index in range(len(manifest.scenes)):
        artifact, output, failure = indexed_results[index]
        manifest.scenes[index] = artifact
        if output:
            rendered_files.append(output)
        if failure:
            failures.append(failure)
        save_visual_manifest(run_dir, manifest)
    if failures:
        raise RuntimeError(f"Visual generation failed for {', '.join(failures)}; see visual_manifest.json")
    return rendered_files
