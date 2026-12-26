"""Unit tests for the Hybrid Visual Presentation Engine.

Covers:
- Physical tech cues regex pattern matching
- Motion and animation cues regex pattern matching
- Scene routing to hybrid_gif, hybrid_image, and graceful pillow degradation
- GiphyProvider search, query sanitization, and asset caching
"""

import os
import sys
from unittest.mock import MagicMock, patch

import pytest

# Ensure backend is on the path so `functions.*` imports resolve
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from functions.script.storyboard_schema import Scene, Storyboard
from functions.visual.visual_routing import (
    MOTION_ANIMATION_CUES,
    PHYSICAL_TECH_CUES,
    route_scene,
    route_storyboard,
)


# ─────────────────────────────────────────────────────────────────────────────
# 1. Regex Pattern Matching Tests
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("text,expected", [
    ("Virtual reality headsets allow 3D immersion", True),
    ("Modern VR displays and optics reduce latency", True),
    ("Robotics and autonomous drones use lidar sensors", True),
    ("Hardware acceleration using modern GPUs and circuits", True),
    ("Quantum computer architecture with superconducting qubits", True),
    ("Microcontroller programming with Arduino and Raspberry Pi", True),
    ("Relational database indexing and B-Trees", False),
    ("Python generator expressions and iterators", False),
    ("HTML semantic tags and CSS grid layout", False),
])
def test_physical_tech_cues(text, expected):
    assert bool(PHYSICAL_TECH_CUES.search(text)) == expected


@pytest.mark.parametrize("text,expected", [
    ("User interaction, gestures, and motion tracking in 3D space", True),
    ("Drones navigating, rotating, and flying through obstacles", True),
    ("Wearing the headset and demonstrating interactive gameplay", True),
    ("Overview of database primary keys and normalization", False),
    ("Understanding static types and interfaces in TypeScript", False),
])
def test_motion_animation_cues(text, expected):
    assert bool(MOTION_ANIMATION_CUES.search(text)) == expected


# ─────────────────────────────────────────────────────────────────────────────
# 2. Visual Router Hybrid Strategy Tests
# ─────────────────────────────────────────────────────────────────────────────

def test_route_scene_hybrid_image_when_tech_and_motion_cues():
    """Scene with physical tech + motion cues routes to hybrid_image when web images available."""
    scene = {
        "visual_type": "slide",
        "key_concept": "VR Headset Tracking",
        "learning_objective": "Understand 6DoF movement and spatial tracking in virtual reality",
        "narration": "As you move and rotate your head, sensors track your gestures and interaction.",
        "visual_query": "virtual reality headset tracking movement",
        "on_screen_text": "VR Headset Tracking and Motion",
    }
    route = route_scene(scene, capabilities={"web_image": True})
    assert route.strategy == "hybrid_image"


def test_route_scene_hybrid_image_when_tech_without_motion():
    """Scene with physical tech but no motion cues routes to hybrid_image."""
    scene = {
        "visual_type": "slide",
        "key_concept": "VR Hardware Components",
        "learning_objective": "Identify the lenses, display panels, and casing of a VR headset",
        "narration": "A VR headset contains dual high-resolution displays and specialized Fresnel lenses.",
        "visual_query": "virtual reality headset hardware display",
        "on_screen_text": "VR Headset Internal Architecture",
    }
    route = route_scene(scene, capabilities={"giphy": True, "web_image": True})
    assert route.strategy == "hybrid_image"
    assert "photo overlay" in route.rationale


def test_route_scene_falls_back_to_hybrid_image_when_giphy_disabled():
    """When giphy is disabled, tech scene with motion gracefully falls back to hybrid_image."""
    scene = {
        "visual_type": "slide",
        "key_concept": "VR Motion Tracking",
        "learning_objective": "Tracking gestures in virtual reality",
        "narration": "Sensors detect user movement and interaction in real time.",
        "visual_query": "virtual reality tracking",
        "on_screen_text": "Motion Tracking",
    }
    route = route_scene(scene, capabilities={"giphy": False, "web_image": True})
    assert route.strategy == "hybrid_image"


def test_route_scene_falls_back_to_pillow_when_all_image_search_disabled():
    """When image search and giphy are disabled, falls back to pillow."""
    scene = {
        "visual_type": "slide",
        "key_concept": "VR Hardware Components",
        "learning_objective": "Hardware of VR",
        "narration": "The headset contains optics and sensors.",
        "visual_query": "virtual reality headset",
        "on_screen_text": "VR Hardware",
    }
    route = route_scene(scene, capabilities={"giphy": False, "web_image": False})
    assert route.strategy == "pillow"


def test_route_scene_explicit_hybrid_requests():
    """Explicit requested visual_type of hybrid_image or legacy hybrid_gif routes safely to hybrid_image."""
    scene_gif = {"visual_type": "hybrid_gif", "key_concept": "Tech", "narration": "Tech"}
    route_gif = route_scene(scene_gif, capabilities={"web_image": True})
    assert route_gif.strategy == "hybrid_image"

    scene_img = {"visual_type": "hybrid_image", "key_concept": "Tech", "narration": "Tech"}
    route_img = route_scene(scene_img, capabilities={"web_image": True})
    assert route_img.strategy == "hybrid_image"


def test_route_storyboard_with_hybrid_scenes():
    """route_storyboard assigns hybrid strategies across scenes."""
    storyboard = Storyboard(
        title="Virtual Reality Fundamentals",
        scenes=[
            Scene(
                scene_id=0,
                key_concept="Introduction to Virtual Reality",
                learning_objective="Understand what VR is",
                narration="Virtual reality immerses users into computer generated 3D environments completely.",
                visual_query="virtual reality headset",
                on_screen_text="What is Virtual Reality?",
                estimated_seconds=15,
                visual_type="slide",
            ),
            Scene(
                scene_id=1,
                key_concept="Headset Motion Tracking",
                learning_objective="How 6DoF tracking detects movement and gestures",
                narration="Sensors track user walking, rotating, and gestures with sub-millimeter precision.",
                visual_query="virtual reality headset motion tracking",
                on_screen_text="6DoF Motion Tracking",
                estimated_seconds=20,
                visual_type="slide",
            ),
        ],
    )
    routed = route_storyboard(storyboard, capabilities={"web_image": True})
    assert routed.scenes[0].visual_type == "hybrid_image"
    assert routed.scenes[1].visual_type == "hybrid_image"
