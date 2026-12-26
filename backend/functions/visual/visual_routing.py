"""Deterministic, per-scene visual strategy selection."""

import os
import re
from dataclasses import dataclass
from typing import Literal


VisualStrategy = Literal["web_image", "pillow", "hybrid_image", "hybrid_gif", "semantic_animation"]
REAL_WORLD_CUES = re.compile(
    r"\b(?:photosynthesis|cell(?:s| division)?|organism|ecosystem|plant|animal|"
    r"human body|heart|lung|brain|bacteria|microbe|mountain|ocean|river|volcano|"
    r"planet|moon|solar system|weather|cloud|rock formation|fossil|microscope)\b",
    re.IGNORECASE,
)
RESTRICTED_VISUAL_CUES = re.compile(
    r"\b(?:photosynthesis|mitosis|meiosis|cell(?:ular)? (?:structure|division|biology)|plant cell|animal cell|"
    r"chromosomes?|microscop(?:e|ic|y)|scientific process|(?:biological|chemical|molecular) (?:process|reaction)|reaction|division|"
    r"(?:oxygen|carbon dioxide|glucose) (?:production|release|uptake)|anatom(?:y|ical)|human heart|heart chambers|"
    r"internal organs?|organ system|tissues?|arter(?:y|ies)|veins?|wafer(?:[- ]level)?|semiconductor fabrication|photolithograph(?:y|ic)|sub[- ]micron|"
    r"(?:abstract|conceptual|modular)\s+(?:(?:system|systems|software|cloud|data[- ]center)\s+)?architecture|"
    r"(?:cloud|software|systems?) scalability|"
    r"source code|code snippet|pseudocode|syntax)\b",
    re.IGNORECASE,
)
PHYSICAL_TECH_CUES = re.compile(
    r"\b(?:virtual reality|vr|augmented reality|ar|mixed reality|mr|xr|headset|"
    r"oculus|hmd|hololens|robot(?:ics|ic)?|drone|uav|autonomous vehicle|"
    r"self[- ]driving|sensor|lidar|camera|display|hardware|gpu|server rack|"
    r"quantum comput(?:er|ing)|circuit|microcontroller|arduino|raspberry pi|"
    r"wearable|controller|3d tracking|spatial audio|optics|holograph(?:y|ic)|"
    r"3d print(?:er|ing)|iot|internet of things|smart (?:home|device|watch)|"
    r"fpga|chip|semiconductor|radar)\b",
    re.IGNORECASE,
)
MOTION_ANIMATION_CUES = re.compile(
    r"\b(?:movement|immersion|tracking|interaction|gameplay|simulation|"
    r"rotating|navigating|walking|demonstration|wearing|gestures|locomotion|"
    r"haptic|hand[- ]tracking|eye[- ]tracking|motion capture|flying|"
    r"teleoperation|assembly|manufacturing|swarming)\b",
    re.IGNORECASE,
)
TECHNICAL_DIAGRAM_CUES = re.compile(
    r"\b(?:architecture|pipeline|diagram|knowledge graph|graph|database|"
    r"schema|triples?|rdf|sparql|system design|data model|api|network|protocol|"
    r"cloud|framework|microservices?|ontology|entity)\b",
    re.IGNORECASE,
)
MATH_PLOT_CUES = re.compile(
    r"\b(?:(?:loss|cost|objective|mathematical|quadratic|linear|exponential|logarithmic)\s+(?:function|curve|plot|graph)"
    r"|function\s+(?:graph|plot)|(?:plot|graph)\s+(?:of\s+)?(?:a\s+)?(?:function|equation)"
    r"|coordinate\s+(?:plot|graph|plane)|optimization\s+curve|supply\s+and\s+demand\s+(?:curve|plot|graph))\b",
    re.IGNORECASE,
)
EXTERNAL_CHART_CUES = re.compile(
    r"\b(?:published|archival|historical|official|reference|screenshot|dataset|observed data|measurements)\b",
    re.IGNORECASE,
)
KNOWN_REQUESTS = {"slide", "pillow", "web_image", "hybrid_image", "hybrid_gif", "semantic_animation"}


@dataclass(frozen=True)
class VisualRoute:
    strategy: VisualStrategy
    rationale: str


def _value(scene, name, default=None):
    if isinstance(scene, dict):
        return scene.get(name, default)
    return getattr(scene, name, default)


def _enabled(name, default=True):
    return os.environ.get(name, str(default)).strip().casefold() not in {"0", "false", "no", "off"}


def semantic_slides_enabled():
    return _enabled("SEMANTIC_SLIDES_ENABLED", False)


def semantic_animation_enabled():
    return _enabled("SEMANTIC_ANIMATION_ENABLED", False)


def route_scene(scene, capabilities=None) -> VisualRoute:
    """Choose one primary strategy from lesson intent and declared capabilities."""
    capabilities = capabilities or {}
    requested = str(_value(scene, "visual_type", "slide") or "slide").strip().casefold()[:80]
    narration = str(_value(scene, "narration", "") or "")
    concept = str(_value(scene, "key_concept", "") or "")
    objective = str(_value(scene, "learning_objective", "") or "")
    query = str(_value(scene, "visual_query", "") or "")
    headline = str(_value(scene, "on_screen_text", "") or "")
    lesson_text = " ".join((
        str(_value(scene, "topic", "") or ""), objective, concept, narration, query, headline,
        str(_value(scene, "must_show", "") or ""),
    ))
    has_real_world_subject = bool(REAL_WORLD_CUES.search(lesson_text))
    has_physical_tech = bool(PHYSICAL_TECH_CUES.search(lesson_text))
    has_technical_diagram = bool(TECHNICAL_DIAGRAM_CUES.search(lesson_text))
    has_motion_cues = bool(MOTION_ANIMATION_CUES.search(lesson_text))
    web_images_available = capabilities.get("web_image", _enabled("IMAGE_SEARCH_ENABLED"))

    analogy_pair = bool(re.search(r"\b(?:analogy|metaphor)\b", query, re.I)) or (
        "," in query and re.search(r"\b(?:analogy|metaphor)\b", concept, re.I)
    )
    if (RESTRICTED_VISUAL_CUES.search(lesson_text) or analogy_pair
            or (MATH_PLOT_CUES.search(lesson_text) and not EXTERNAL_CHART_CUES.search(lesson_text))):
        return VisualRoute("pillow", "This process, abstract, code, or mathematical visual is safer as a Pillow slide.")
    if requested == "semantic_animation":
        if semantic_animation_enabled() and isinstance(_value(scene, "animation_spec"), dict):
            return VisualRoute("semantic_animation", "Storyboard supplied a semantic timeline and animation is enabled.")
        return VisualRoute("pillow", "Semantic animation is disabled or missing a specification; using Pillow.")

    if requested not in KNOWN_REQUESTS:
        return VisualRoute("pillow", f"Unrecognized requested strategy '{requested}'; using Pillow.")

    if requested == "web_image" and not web_images_available:
        return VisualRoute("pillow", "Web image retrieval is disabled; using Pillow.")
    if requested == "web_image":
        subject = query.strip() or concept.strip()
        analogy_pair = "," in query and re.search(r"\b(?:analogy|metaphor)\b", concept.strip(), re.I)
        if not subject or analogy_pair or re.search(
            r"\b(?:source code|code (?:snippet|example)|pseudocode|syntax|abstract concept|"
            r"metaphor|definition|theorem|logical expression)\b", subject, re.I,
        ):
            return VisualRoute("pillow", "The requested subject is better explained on a text slide.")
        return VisualRoute("web_image", "Storyboard requested an external image for this subject.")
    if has_real_world_subject and web_images_available:
        return VisualRoute("web_image", "A real-world subject benefits from a relevant educational image.")

    # ── Hybrid visual routing for physical/tech topics ──
    if requested in {"hybrid_gif", "hybrid_image"}:
        if web_images_available:
            return VisualRoute("hybrid_image", "Storyboard requested hybrid image visual for this tech scene.")
        return VisualRoute("pillow", "Hybrid visual requested but image retrieval is disabled; using Pillow.")

    if (has_physical_tech or has_motion_cues) and web_images_available:
        return VisualRoute("hybrid_image", "Physical technology scene benefits from a contextual diagram or photo overlay on the slide.")
    if has_technical_diagram and web_images_available:
        return VisualRoute("hybrid_image", "Technical architecture scene benefits from a relevant diagram on the slide.")

    return VisualRoute("pillow", "A readable Pillow slide is the best fit for this scene.")


def route_storyboard(storyboard, capabilities=None):
    """Apply routing to every scene; a router error degrades only that scene."""
    for scene in getattr(storyboard, "scenes", []) or []:
        try:
            route = route_scene(scene, capabilities)
        except Exception:
            route = VisualRoute("pillow", "Visual routing failed; using the safe Pillow fallback.")
        if isinstance(scene, dict):
            scene["visual_type"] = route.strategy
            scene["visual_rationale"] = route.rationale
        else:
            scene.visual_type = route.strategy
            scene.visual_rationale = route.rationale
    return storyboard
