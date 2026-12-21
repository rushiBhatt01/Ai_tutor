"""
Pydantic v2 contracts for AI Lesson Storyboard planning.

Scene  – one pedagogical unit (narration + visual intent + timing).
Storyboard – validated ordered collection of scenes with contiguous IDs.

Used by create_storyboard_function.py to parse and validate LLM output
before it enters the audio/video pipeline.
"""

from pydantic import BaseModel, Field, model_validator
from typing import List, Optional, Dict, Any

STORYBOARD_ANIMATION_GUIDANCE = (
    'Choose visual_type="semantic_animation" when narration explains motion or an observable state change. '
    "Keep the narrated example together so its scene can show at least two educational states. "
    "Use plot layout with axes and curves for continuous numerical relationships, table/update_table for changing cells, hierarchy with edges "
    "for trees, connected nodes for processes, and individual cells with a moving pointer for arrays. Use only values "
    "grounded in narration. Keep definitions and summaries static. Include animation_spec only for animated scenes. "
    "Declare all IDs first, including later arrivals with visible=false. Copy existing IDs exactly. Edge src/dst and move.to "
    "require drawable objects, never edges, axes, curves or paths. Declare pointer p and cell c2 before move(target=p, to=c2). "
    "Never infer an index, suffix or direction (array:2, p_new, down). Move queue tokens to declared slots, "
    "use follow_path for a declared path. pulse_arrow.target is a declared edge or arrow ID, never its endpoint. "
    "Each narration_anchor is null or a distinct contiguous verbatim phrase from this scene, at most eight words "
    "and 120 characters. Prefer 2–4 words copied from scene.narration, in spoken order. No ellipses or paraphrase. "
    "Use short sentences for successive narrated events."
)


class Scene(BaseModel):
    """A single pedagogical scene in a video tutorial storyboard."""

    scene_id: int = Field(
        ge=0,
        description="Sequential 0-indexed scene ID. Must be contiguous across the storyboard."
    )
    key_concept: str = Field(
        min_length=2,
        max_length=160,
        description="Core educational takeaway for this scene."
    )
    learning_objective: str = Field(
        default="",
        max_length=160,
        description="What the learner should understand or be able to explain after this scene."
    )
    narration: str = Field(
        min_length=20,
        max_length=1200,
        description="Spoken narration text for Edge-TTS synthesis."
    )
    visual_query: str = Field(
        min_length=3,
        max_length=180,
        description="Visual description for image search and CLIP reranking."
    )
    must_show: List[str] = Field(
        default_factory=list,
        max_length=8,
        description="Required visual features that retrieved images must depict."
    )
    must_not_show: List[str] = Field(
        default_factory=list,
        max_length=8,
        description="Excluded visual features that retrieved images must not depict."
    )
    on_screen_text: str = Field(
        max_length=120,
        description="Brief slide headline or subtitle displayed on-screen."
    )
    estimated_seconds: int = Field(
        ge=3,
        le=90,
        description="Estimated spoken duration in seconds."
    )
    visual_type: str = Field(
        default="slide",
        description="Primary visual strategy: 'slide'/'pillow' for generated slides, 'web_image' for real-world photos, "
                    "'hybrid_image' for slide+photo overlay, 'hybrid_gif' for slide+animated GIF,"
    )
    visual_rationale: Optional[str] = Field(
        default=None,
        max_length=240,
        description="Short explanation for the selected visual strategy."
    )
    animation_spec: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Validated semantic animation timeline; only set when visual_type is semantic_animation."
    )


class Storyboard(BaseModel):
    """Validated ordered collection of scenes for a video tutorial."""

    title: str = Field(
        min_length=2,
        max_length=120,
        description="Tutorial title."
    )
    scenes: List[Scene] = Field(
        min_length=1,
        max_length=12,
        description="Ordered list of scenes (1–12)."
    )

    @model_validator(mode="after")
    def verify_contiguous_scene_ids(self):
        """Ensure scene_id values are strictly sequential starting from 0."""
        for idx, scene in enumerate(self.scenes):
            if scene.scene_id != idx:
                raise ValueError(
                    f"scene_id must be contiguous starting from 0, "
                    f"found {scene.scene_id} at index {idx}"
                )
        return self


def storyboard_response_format(include_animation=False):
    """Build a Cerebras strict schema from the storyboard contract."""
    schema = Storyboard.model_json_schema()
    if include_animation:
        from functions.visual.semantic_animation import _semantic_output_schema

        scene = schema["$defs"]["Scene"]
        scene["properties"]["visual_type"] = {
            "type": "string",
            "enum": ["slide", "pillow", "web_image", "hybrid_image", "hybrid_gif", "semantic_animation"],
        }
        scene["properties"]["animation_spec"] = {
            "anyOf": [_semantic_output_schema()["json_schema"]["schema"], {"type": "null"}],
        }

    def close_schema(node):
        if isinstance(node, dict):
            node.pop("minItems", None)
            node.pop("maxItems", None)
            node.pop("minLength", None)
            node.pop("maxLength", None)
            if node.get("type") == "object":
                node["additionalProperties"] = False
                node["required"] = list(node.get("properties", {}))
            for value in node.values():
                close_schema(value)
        elif isinstance(node, list):
            for value in node:
                close_schema(value)

    close_schema(schema)
    return {
        "type": "json_schema",
        "json_schema": {"name": "lesson_storyboard", "strict": True, "schema": schema},
    }
