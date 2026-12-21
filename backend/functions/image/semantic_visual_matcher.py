"""CPU-only CLIP utilities for selecting the most relevant scene image."""

from __future__ import annotations

from threading import Lock

import torch
from huggingface_hub import is_offline_mode
from PIL import Image
from transformers import CLIPModel, CLIPProcessor

_MODEL_NAME = "openai/clip-vit-base-patch32"
_device = "cpu"
_model: CLIPModel | None = None
_processor: CLIPProcessor | None = None


_load_lock = Lock()
_offline_error = None


class ClipUnavailable(RuntimeError):
    """No safely loadable local model is available for this process."""


def _load_model() -> tuple[CLIPModel, CLIPProcessor]:
    """Load CLIP once on CPU, leaving GPU memory available for Wav2Lip."""
    global _model, _processor, _offline_error
    with _load_lock:
        if _offline_error:
            raise ClipUnavailable(_offline_error)
        if _model is None or _processor is None:
            offline = is_offline_mode()
            try:
                processor = CLIPProcessor.from_pretrained(_MODEL_NAME, local_files_only=offline)
                model = CLIPModel.from_pretrained(
                    _MODEL_NAME, local_files_only=offline, weights_only=True,
                    use_safetensors=None if offline else True,
                ).to(_device)
            except (OSError, ValueError, RuntimeError) as error:
                if not offline:
                    raise
                _offline_error = f"Offline CLIP unavailable. Supply a trusted local safetensors snapshot. {error}"
                raise ClipUnavailable(_offline_error) from error
            _model, _processor = model.eval(), processor
    return _model, _processor


def _extract_tensor(features) -> torch.Tensor:
    """Normalize features output across transformers versions (Tensor or BaseModelOutputWithPooling)."""
    if hasattr(features, "pooler_output") and features.pooler_output is not None:
        return features.pooler_output
    if hasattr(features, "last_hidden_state") and features.last_hidden_state is not None:
        return features.last_hidden_state[:, 0]
    if isinstance(features, (tuple, list)):
        return features[0]
    return features


def _score_prompts(image_paths, prompts):
    """Decode and encode each readable candidate once for all text prompts."""
    valid_paths: list[str] = []
    images: list[Image.Image] = []
    for image_path in dict.fromkeys(image_paths):
        try:
            with Image.open(image_path) as image:
                images.append(image.convert("RGB"))
            valid_paths.append(image_path)
        except (OSError, ValueError):
            continue

    if not valid_paths:
        return {}

    model, processor = _load_model()
    inputs = processor(text=prompts, images=images, return_tensors="pt", padding=True)
    inputs = {name: value.to(_device) for name, value in inputs.items()}
    with torch.inference_mode():
        text_features = model.get_text_features(**{
            name: value for name, value in inputs.items() if name in {"input_ids", "attention_mask"}
        })
        image_features = model.get_image_features(**{
            name: value for name, value in inputs.items() if name == "pixel_values"
        })
        text_features = _extract_tensor(text_features)
        image_features = _extract_tensor(image_features)
        text_features = text_features / text_features.norm(dim=-1, keepdim=True)
        image_features = image_features / image_features.norm(dim=-1, keepdim=True)
        scores = (image_features @ text_features.T).cpu().tolist()

    return dict(zip(valid_paths, scores))


def rank_images(query: str, image_paths: list[str]) -> list[tuple[str, float]]:
    """Return readable images ordered by CLIP text-image cosine similarity."""
    scores = _score_prompts(image_paths, [query])
    return sorted(((path, scores[path][0]) for path in image_paths if path in scores),
                  key=lambda item: item[1], reverse=True)


def _feature_prompt(feature):
    return f"A clear educational image showing {feature}."


def score_image_candidates(image_paths, query, topic_prompt, features):
    """Return query, topic and feature score maps from one image batch."""
    prompts = [query]
    if topic_prompt:
        prompts.append(topic_prompt)
    feature_offset = len(prompts)
    prompts.extend(_feature_prompt(feature) for feature in features)
    scores = _score_prompts(image_paths, prompts)
    return (
        {path: row[0] for path, row in scores.items()},
        {path: row[1] for path, row in scores.items()} if topic_prompt else {},
        {path: dict(zip(features, row[feature_offset:])) for path, row in scores.items()},
    )


def score_visual_features(image_paths: list[str], features: list[str]) -> dict[str, dict[str, float]]:
    """Score each required/excluded visual feature against every downloaded image."""
    features = list(dict.fromkeys(str(feature).strip()[:160] for feature in features if str(feature).strip()))
    if not features:
        return {str(path): {} for path in image_paths}

    return {
        str(path): dict(zip(features, scores))
        for path, scores in _score_prompts(image_paths, [_feature_prompt(f) for f in features]).items()
    }
