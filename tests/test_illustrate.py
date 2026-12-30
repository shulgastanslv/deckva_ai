from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(ROOT))

import compose
import illustrate


def _slide(index: int, recipe: str) -> dict:
    return compose.normalize_slide(
        {
            "layout": "cover" if recipe == "cover" else "split",
            "recipe": recipe,
            "heading": f"Слайд {index + 1}",
            "groups": [
                {"id": "media", "box": {"x": 0.08, "y": 0.12, "w": 0.84, "h": 0.4}, "items": [{"kind": "image", "prompt": "coffee", "src": "https://example.com/coffee.png"}]},
                {"id": "heading", "box": {"x": 0.08, "y": 0.56, "w": 0.84, "h": 0.16}, "items": [{"kind": "heading", "text": f"Слайд {index + 1}", "size": 56}]},
            ],
        },
        index,
        "carousel",
    ) | {"recipe": recipe}


class IllustrateTests(unittest.TestCase):
    def test_model_plan_adds_small_fillers(self) -> None:
        slides = [_slide(0, "cover"), _slide(1, "split"), _slide(2, "close")]
        planned = {
            "slides": [
                {"index": 0, "items": [{"kind": "arrow", "prompt": "thin ink arrow pointing down", "box": {"x": 0.74, "y": 0.1, "w": 0.16, "h": 0.1}, "angle": -8}]},
                {"index": 2, "items": [{"kind": "sticker", "prompt": "round paper sticker", "box": {"x": 0.08, "y": 0.08, "w": 0.14, "h": 0.12}}]},
            ]
        }
        with patch("illustrate.llm.chat_json", return_value=planned) as chat:
            out = illustrate.plan(slides, topic="кофе", language="ru", fmt="carousel", motifs=["tape"])
        self.assertEqual(chat.call_args.kwargs["title"], "illustration-plan")
        fillers = [item for group in out[0]["groups"] for item in group.get("items") or [] if item.get("kind") == "illustration"]
        self.assertEqual(len(fillers), 1)
        self.assertEqual(fillers[0]["prompt"], "thin ink arrow pointing down")
        self.assertFalse(any(item.get("kind") == "illustration" for group in out[1]["groups"] for item in group.get("items") or []))

    def test_failed_model_does_not_stamp_template_fillers(self) -> None:
        slides = [_slide(index, recipe) for index, recipe in enumerate(("cover", "statement", "collage", "split"))]
        with patch("illustrate.llm.chat_json", side_effect=RuntimeError("offline")):
            out = illustrate.plan(slides, topic="кофе", language="ru", fmt="carousel")
        fillers = [
            item
            for slide in out
            for group in slide.get("groups") or []
            for item in group.get("items") or []
            if item.get("kind") == "illustration"
        ]
        self.assertEqual(fillers, [])

    def test_illustration_renders_as_fabric_image(self) -> None:
        slide = compose.normalize_slide(
            {
                "layout": "cover",
                "groups": [
                    {"id": "media", "box": {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0}, "items": [{"kind": "image", "src": "https://example.com/pin.png", "prompt": "rabbit"}]},
                    {"id": "illustration-1", "box": {"x": 0.74, "y": 0.08, "w": 0.18, "h": 0.12}, "items": [{"kind": "arrow", "src": "https://example.com/arrow.png", "prompt": "arrow", "angle": -6}]},
                    {"id": "heading", "box": {"x": 0.08, "y": 0.12, "w": 0.7, "h": 0.2}, "items": [{"kind": "heading", "text": "Кролик", "size": 56}]},
                ],
            },
            0,
            "carousel",
        )
        fabric = compose.build_fabric(
            {
                "format": "carousel",
                "from_reference": True,
                "palette": {"bg": "#F4F1EA", "text": "#171717", "secondary": "#6B6560", "accent": "#C4531A"},
                "fonts": {"display": "Playfair Display", "body": "Manrope"},
            },
            [slide],
        )
        images = [obj for obj in fabric["slides"][0]["objects"] if obj["type"] == "image"]
        self.assertEqual(len(images), 2)
        arrow = next(obj for obj in images if obj["src"] == "https://example.com/arrow.png")
        self.assertEqual(arrow.get("angle"), -6)
        self.assertEqual(slide["imageUrl"], "https://example.com/pin.png")


if __name__ == "__main__":
    unittest.main()
