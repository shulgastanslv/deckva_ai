from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(ROOT))

import compose


class ComposeTests(unittest.TestCase):
    def test_groups_become_editable_layers(self) -> None:
        slide = compose.normalize_slide(
            {
                "layout": "split",
                "groups": [
                    {
                        "id": "media",
                        "box": {"x": 0.05, "y": 0.14, "w": 0.44, "h": 0.72},
                        "items": [{"kind": "image", "src": "https://example.com/photo.png", "prompt": "coffee"}],
                    },
                    {
                        "id": "copy",
                        "box": {"x": 0.53, "y": 0.18, "w": 0.42, "h": 0.66},
                        "items": [
                            {"kind": "heading", "text": "Домашний кофе", "size": 84},
                            {"kind": "body", "text": "Мелите зерно утром", "size": 28},
                        ],
                    },
                ],
            },
            0,
            "presentation",
        )
        fabric = compose.build_fabric(
            {
                "format": "presentation",
                "palette": {"bg": "#F4F1EA", "text": "#171717", "secondary": "#6B6560", "accent": "#C4531A", "surface": "#E7E0D4"},
                "fonts": {"display": "Unbounded", "body": "Manrope"},
                "brand": "Deckva",
            },
            [slide],
        )
        objects = fabric["slides"][0]["objects"]
        kinds = [obj["type"] for obj in objects]
        self.assertIn("image", kinds)
        texts = [obj for obj in objects if obj["type"] == "textbox"]
        self.assertTrue(any(obj["text"] == "Домашний кофе" for obj in texts))
        self.assertTrue(all(obj.get("selectable") is not False for obj in texts))
        heading = next(obj for obj in texts if obj["text"] == "Домашний кофе")
        self.assertEqual(heading["fontFamily"], "Unbounded")
        self.assertEqual(heading["infinityGroupId"], "s0-copy")
        image = next(obj for obj in objects if obj["type"] == "image")
        self.assertEqual(image["infinityGroupId"], "s0-media")
        self.assertGreater(heading["left"], image["left"])

    def test_text_is_not_baked_into_the_picture_prompt_path(self) -> None:
        jobs = compose.image_jobs([
            compose.normalize_slide(
                {"groups": [{"id": "media", "items": [{"kind": "image", "prompt": "ceramic cup on oak table"}]}]},
                0,
                "carousel",
            )
        ])
        self.assertEqual(len(jobs), 1)
        self.assertNotIn("Домашний", jobs[0][3]["prompt"])


if __name__ == "__main__":
    unittest.main()
