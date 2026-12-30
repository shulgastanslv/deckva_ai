from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(ROOT))

import compose
import director


class DesignOwnershipTests(unittest.TestCase):
    def test_director_keeps_model_palette_and_boxes(self) -> None:
        raw = {
            "title": "Кофе",
            "direction": "quiet",
            "palette": {"bg": "#F4F1EA", "text": "#171717", "secondary": "#6B6560", "accent": "#C4531A"},
            "fonts": {"display": "Manrope", "body": "Manrope"},
            "slides": [{
                "groups": [
                    {"id": "media", "box": {"x": 0.08, "y": 0.55, "w": 0.84, "h": 0.32}, "items": [{"kind": "image", "src": "https://example.com/photo.png", "prompt": "coffee"}]},
                    {"id": "copy", "box": {"x": 0.08, "y": 0.12, "w": 0.84, "h": 0.36}, "items": [{"kind": "heading", "text": "Кофе дома", "size": 56}]},
                ],
            }],
        }
        with patch("director.llm.chat_json", return_value=raw):
            design = director.choose_design(
                topic="Сделай карусель про кофе",
                answers=[],
                language="ru",
                fmt="carousel",
                slides_count=1,
                style_name=None,
                brand=None,
                references=[],
            )
        self.assertEqual(design["style"], "pinterest")
        self.assertEqual(design["fonts"]["display"], "Manrope")
        self.assertEqual(design["palette"]["bg"], "#F4F1EA")
        self.assertEqual(design["slides"][0]["groups"][0]["box"]["y"], 0.55)

    def test_compose_keeps_director_boxes_without_restyling(self) -> None:
        slide = compose.normalize_slide(
            {
                "groups": [
                    {"id": "media", "box": {"x": 0.08, "y": 0.55, "w": 0.84, "h": 0.32}, "items": [{"kind": "image", "src": "https://example.com/photo.png", "prompt": "coffee"}]},
                    {"id": "copy", "box": {"x": 0.08, "y": 0.12, "w": 0.84, "h": 0.36}, "items": [{"kind": "kicker", "text": "ритуал", "size": 20}, {"kind": "heading", "text": "Кофе дома", "size": 56}, {"kind": "body", "text": "Свари чашку без спешки.", "size": 28}]},
                ],
            },
            0,
            "carousel",
        )
        fabric = compose.build_fabric(
            {
                "format": "carousel",
                "palette": {"bg": "#F4F1EA", "text": "#171717", "secondary": "#6B6560", "accent": "#C4531A"},
                "fonts": {"display": "Manrope", "body": "Manrope"},
            },
            [slide],
        )
        heading = next(obj for obj in fabric["slides"][0]["objects"] if obj.get("text") == "Кофе дома")
        body = next(obj for obj in fabric["slides"][0]["objects"] if obj.get("infinityLayerRole") == "body")
        image = next(obj for obj in fabric["slides"][0]["objects"] if obj["type"] == "image")
        self.assertEqual(heading["fontFamily"], "Manrope")
        self.assertFalse(any(obj.get("infinityLayerRole") == "kicker" for obj in fabric["slides"][0]["objects"]))
        self.assertGreaterEqual(body["fontSize"], 28)
        self.assertEqual(body["fontWeight"], "normal")
        self.assertGreater(image["top"], heading["top"])
        width, height = compose.canvas_size("carousel")
        self.assertGreaterEqual(heading["left"], 0)
        self.assertLessEqual(heading["left"] + heading["width"], width)
        self.assertLessEqual(heading["top"] + heading["height"], height)

    def test_collage_keeps_two_overlapping_photos(self) -> None:
        slide = compose.normalize_slide(
            {
                "groups": [
                    {"id": "media", "box": {"x": 0.08, "y": 0.1, "w": 0.7, "h": 0.4}, "items": [{"kind": "image", "src": "https://example.com/a.png", "prompt": "rabbit"}]},
                    {"id": "media-2", "box": {"x": 0.48, "y": 0.28, "w": 0.44, "h": 0.34}, "items": [{"kind": "image", "src": "https://example.com/b.png", "prompt": "fence"}]},
                    {"id": "copy", "box": {"x": 0.08, "y": 0.64, "w": 0.84, "h": 0.26}, "items": [{"kind": "heading", "text": "Прыжок", "size": 56}]},
                ],
            },
            0,
            "carousel",
        )
        fabric = compose.build_fabric(
            {
                "format": "carousel",
                "palette": {"bg": "#F4F1EA", "text": "#171717", "secondary": "#6B6560", "accent": "#C4531A"},
                "fonts": {"display": "Manrope", "body": "Manrope"},
            },
            [slide],
        )
        images = [obj for obj in fabric["slides"][0]["objects"] if obj["type"] == "image"]
        self.assertEqual(len(images), 2)
        heading = next(obj for obj in fabric["slides"][0]["objects"] if obj.get("text") == "Прыжок")
        self.assertEqual(heading["fontFamily"], "Manrope")
        for image in images:
            overlap = not (
                image["left"] + image["width"] <= heading["left"]
                or heading["left"] + heading["width"] <= image["left"]
                or image["top"] + image["height"] <= heading["top"]
                or heading["top"] + heading["height"] <= image["top"]
            )
            self.assertFalse(overlap)


if __name__ == "__main__":
    unittest.main()
