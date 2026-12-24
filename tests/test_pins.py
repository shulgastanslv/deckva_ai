from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(ROOT))

import compose
import pins


class PinPromptTests(unittest.TestCase):
    def test_each_slide_asks_for_a_different_quiet_area(self) -> None:
        slide = {"heading": "Кролик", "about": "Прыжок", "imagePrompt": "rabbit jumping"}
        first = pins.pin_prompt(slide, topic="кролик", index=0, total=4)
        second = pins.pin_prompt(slide, topic="кролик", index=1, total=4)
        self.assertIn("Pinterest pin", first)
        self.assertIn("No text", first)
        self.assertNotEqual(first, second)
        self.assertIn("lower third", first)
        self.assertIn("top band", second)

    def test_from_pins_keeps_vision_boxes(self) -> None:
        slide = compose.normalize_slide(
            {
                "layout": "cover",
                "groups": [
                    {"id": "media", "box": {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0}, "items": [{"kind": "image", "src": "https://example.com/pin.png", "prompt": "rabbit"}]},
                    {"id": "copy", "box": {"x": 0.08, "y": 0.08, "w": 0.84, "h": 0.28}, "items": [{"kind": "heading", "text": "Кролик", "size": 64}]},
                ],
            },
            0,
            "carousel",
        )
        fabric = compose.build_fabric(
            {
                "format": "carousel",
                "from_pins": True,
                "palette": {"bg": "#F4F1EA", "text": "#171717", "secondary": "#6B6560", "accent": "#C4531A"},
                "fonts": {"display": "Playfair Display", "body": "Manrope"},
            },
            [slide],
        )
        heading = next(obj for obj in fabric["slides"][0]["objects"] if obj.get("text") == "Кролик")
        image = next(obj for obj in fabric["slides"][0]["objects"] if obj["type"] == "image")
        self.assertEqual(heading["fontFamily"], "Playfair Display")
        self.assertLess(heading["top"], 1080 * 0.2)
        self.assertGreaterEqual(image["width"], 1080 * 0.95)
        self.assertGreaterEqual(image["height"], 1350 * 0.95)


if __name__ == "__main__":
    unittest.main()
