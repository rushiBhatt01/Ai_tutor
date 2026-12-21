"""One first-shot Cerebras storyboard per case, using the production prompt and schema."""
import copy
import json
import sys
import time
from pathlib import Path

from jsonschema import Draft202012Validator

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from functions.script.create_storyboard_function import _PLANNER_PROMPT_TEMPLATE
from functions.script.storyboard_schema import STORYBOARD_ANIMATION_GUIDANCE, storyboard_response_format, Storyboard
from functions.script.cerebras_client import generate_cerebras_completion, CEREBRAS_DEFAULT_MODEL
from functions.script.llm_providers import storyboard_generation_options
from functions.visual.semantic_animation import (
    _validate_semantic_spec,
    render_semantic_animation,
    validate_semantic_spec,
)

cases = {
    "Gradient Descent": "Loss is the square of position. Starting at position four, the loss is sixteen. At two it is four. At one it is one. Each downhill update reduces the loss.",
    "Supply and Demand": "At price one, supply is two units and demand is six. At price two both equal four. At price three supply is six and demand is two. The two curves cross at the market clearing price.",
    "Power BI": "The input table has columns Name and Sales. Ana has sales of ten and Bo has sales of twenty. Rename Sales to Revenue, keeping both names and amounts in the output.",
    "Binary Search": "Search for seven in the ordered array one, three, five, seven, nine. Compare five at the midpoint. Seven is larger, so move the lower bound to seven. The next midpoint is seven and the search ends.",
    "Cam follower": "The cam rotates against a follower. As the raised lobe approaches the contact point, the follower rises toward its upper stop. As the lobe turns away, the spring returns the follower to its lower stop.",
}
if __name__ == "__main__":
    out = Path(__file__).with_name("phase3_7_samples") / "live"
    out.mkdir(parents=True, exist_ok=True)
    response_format = storyboard_response_format(True)
    validator = Draft202012Validator(response_format["json_schema"]["schema"])
    for topic in sys.argv[1:] or cases:
        script = cases[topic]
        try:
            started = time.perf_counter()
            raw = generate_cerebras_completion(
                prompt=_PLANNER_PROMPT_TEMPLATE.format(topic_name=topic, script=script) + "\n" + STORYBOARD_ANIMATION_GUIDANCE,
                system_prompt="You are an expert storyboard planner that outputs valid JSON matching the exact schema.",
                model=CEREBRAS_DEFAULT_MODEL,
                json_mode=True,
                response_format=response_format,
                **storyboard_generation_options(True),
            )
            (out / f"{topic}.json").write_text(raw, encoding="utf-8")
            print(topic, "provider seconds", round(time.perf_counter() - started, 2), flush=True)
            board = Storyboard.model_validate_json(raw)
            print("strict schema", validator.is_valid(json.loads(raw)), [s.visual_type for s in board.scenes], flush=True)
            for scene in board.scenes:
                if scene.visual_type != "semantic_animation":
                    continue
                try:
                    _validate_semantic_spec(copy.deepcopy(scene.animation_spec), scene.estimated_seconds)
                    print("raw semantic validation passed", flush=True)
                except (ValueError, TypeError, KeyError) as exc:
                    print("raw semantic validation failed", str(exc), flush=True)
                try:
                    spec = validate_semantic_spec(copy.deepcopy(scene.animation_spec), scene.estimated_seconds)
                    seconds = render_semantic_animation(
                        spec, str(out / f"{topic}-{scene.scene_id}.mp4"), scene.estimated_seconds,
                    )
                    print("rendered", scene.scene_id, [e["kind"] for e in spec["elements"]], seconds, flush=True)
                except ValueError as exc:
                    print("rejected", str(exc), flush=True)
        except Exception as exc:
            print(topic, type(exc).__name__, flush=True)
