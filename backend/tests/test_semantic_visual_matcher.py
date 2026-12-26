"""Unit tests for CPU-only semantic visual matching and its safe fallback."""

import io
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import torch
from PIL import Image

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from functions import semantic_visual_matcher as matcher


class _Processor:
    def __call__(self, **_kwargs):
        return {
            "input_ids": torch.tensor([[1]]),
            "attention_mask": torch.tensor([[1]]),
            "pixel_values": torch.tensor([[[[1.0]]], [[[2.0]]]]),
        }


class _Model:
    def get_text_features(self, **_kwargs):
        return torch.tensor([[1.0, 0.0]])

    def get_image_features(self, **_kwargs):
        return torch.tensor([[1.0, 0.0], [0.0, 1.0]])


def test_rank_images_orders_images_and_keeps_model_on_cpu():
    with TemporaryDirectory() as directory:
        first = os.path.join(directory, "first.jpg")
        second = os.path.join(directory, "second.jpg")
        Image.new("RGB", (20, 20), "red").save(first)
        Image.new("RGB", (20, 20), "blue").save(second)

        with patch.object(matcher, "_load_model", return_value=(_Model(), _Processor())):
            ranked = matcher.rank_images("a red image", [second, first])

    assert matcher._device == "cpu"
    assert [path for path, _score in ranked] == [second, first]
    assert ranked[0][1] > ranked[1][1]


def test_one_image_encoding_for_all_prompts_and_paths(tmp_path, monkeypatch):
    photo = str(tmp_path / "photo.png")
    Image.new("RGB", (20, 20), "red").save(photo)
    inputs = []
    original_open = Image.open
    opened = []

    def open_image(path):
        opened.append(path)
        return original_open(path)

    def processor(text, images, **_kwargs):
        inputs.append((text, len(images)))
        return {"input_ids": torch.ones(len(text), 1), "pixel_values": torch.ones(len(images), 1)}

    class CountingModel:
        encodes = 0

        def get_text_features(self, input_ids):
            assert input_ids.device.type == "cpu"
            return input_ids

        def get_image_features(self, pixel_values):
            assert pixel_values.device.type == "cpu"
            self.encodes += 1
            return pixel_values

    model = CountingModel()
    monkeypatch.setattr(matcher, "_load_model", lambda: (model, processor))
    monkeypatch.setattr(matcher.Image, "open", open_image)
    query, topic, feature = matcher.score_image_candidates(
        [photo, photo], "lens", "microscopy", ["glass"],
    )
    assert inputs == [(["lens", "microscopy", "A clear educational image showing glass."], 1)]
    assert opened == [photo]
    assert model.encodes == 1
    assert query == topic == {photo: 1.0}
    assert feature == {photo: {"glass": 1.0}}
    assert matcher.rank_images("lens", [photo, photo]) == [(photo, 1.0), (photo, 1.0)]
    assert matcher.score_visual_features([Path(photo)], [" glass ", "glass"]) == feature

