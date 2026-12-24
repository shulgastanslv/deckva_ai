from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(ROOT))

import compose
import search


class PinFilterTests(unittest.TestCase):
    def test_catalog_has_twenty_photo_filters(self) -> None:
        self.assertEqual(len(search.PHOTO_FILTERS), 20)
        ids = [item["id"] for item in search.PHOTO_FILTERS]
        self.assertEqual(len(ids), len(set(ids)))
        for needed in ("black_white", "style", "aesthetic", "street"):
            self.assertIn(needed, ids)

    def test_filter_is_appended_to_search_queries(self) -> None:
        queries = search.build_arena_queries(
            "кролик у забора",
            heading="Кто там у забора?",
            image_prompt="rabbit by wooden fence",
            photo_kind="black_white",
        )
        self.assertTrue(queries)
        self.assertTrue(all("black and white photography" in query for query in queries))

    def test_unsuitable_search_hit_is_replaced_by_generated_background(self) -> None:
        slides = [
            compose.normalize_slide(
                {
                    "layout": "cover",
                    "heading": "Кролик",
                    "groups": [{"id": "copy", "items": [{"kind": "heading", "text": "Кролик", "size": 64}]}],
                },
                0,
                "carousel",
            )
        ]
        with patch("pins.config.require_env", return_value="token"), patch(
            "pins.search.pick_photo_filter", return_value={"id": "aesthetic", "query": "aesthetic photo"}
        ), patch(
            "pins.search_arena_for_images", return_value=["https://images.are.na/book-page.jpg"]
        ), patch("pins.background_ok", return_value=False), patch(
            "pins.media.generate_image",
            return_value={"images": [{"url": "https://example.com/generated-bg.png"}]},
        ) as image:
            found, chosen = __import__("pins").search_pins(slides, topic="кролик")
        self.assertEqual(chosen["id"], "aesthetic")
        self.assertEqual(found[0]["imageUrl"], "https://example.com/generated-bg.png")
        prompt = image.call_args.kwargs.get("prompt") or image.call_args.args[0]
        self.assertIn("No text", prompt)
        self.assertIn("aesthetic photo", prompt)

    def test_from_pins_keeps_vision_boxes_and_tight_leading(self) -> None:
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
        self.assertEqual(heading["lineHeight"], 1)
        self.assertLess(heading["top"], 1080 * 0.2)
        self.assertGreaterEqual(image["width"], 1080 * 0.95)
        self.assertGreaterEqual(image["height"], 1350 * 0.95)


if __name__ == "__main__":
    unittest.main()
