from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(ROOT))

import compose
import humanize
import pins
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

    def test_fill_objects_searches_then_generates_missing(self) -> None:
        slides = [
            compose.normalize_slide(
                {
                    "layout": "cover",
                    "heading": "Кролик",
                    "groups": [
                        {"id": "copy", "items": [{"kind": "heading", "text": "Кролик", "size": 64}]},
                        {"id": "media", "items": [{"kind": "image", "prompt": "rabbit", "src": ""}]},
                    ],
                },
                0,
                "carousel",
            )
        ]
        with patch("pins.config.optional_env", return_value="token"), patch(
            "pins.search_arena_for_images", return_value=[]
        ), patch(
            "pins.media.generate_image",
            return_value={"images": [{"url": "https://example.com/generated-object.png"}]},
        ) as image:
            found = pins.fill_objects(slides, topic="кролик", fmt="carousel")
        self.assertEqual(found[0]["imageUrl"], "https://example.com/generated-object.png")
        prompt = image.call_args.kwargs.get("prompt") or image.call_args.args[0]
        self.assertIn("No text", prompt)
        self.assertEqual(image.call_args.kwargs["resolution"], "1K")

    def test_fill_objects_prefers_search_over_generation(self) -> None:
        slides = [
            compose.normalize_slide(
                {"layout": "cover", "heading": f"Слайд {index + 1}", "groups": [{"id": "copy", "items": [{"kind": "heading", "text": f"Слайд {index + 1}", "size": 64}]}, {"id": "media", "items": [{"kind": "image", "prompt": "rabbit", "src": ""}]}]},
                index,
                "carousel",
            )
            for index in range(4)
        ]
        urls = [f"https://images.are.na/slide-{index}.jpg" for index in range(8)]

        def fake_search(topic: str, count: int = 1, **kwargs: object) -> list[str]:
            del topic, count
            exclude = kwargs.get("exclude_urls") or set()
            return [url for url in urls if url not in exclude]

        with patch("pins.config.optional_env", return_value="token"), patch(
            "pins.search_arena_for_images", side_effect=fake_search
        ), patch("pins.media.generate_image") as image:
            found = pins.fill_objects(slides, topic="кролик", fmt="carousel")
        image.assert_not_called()
        self.assertEqual(len(found), 4)
        self.assertEqual(len({slide["imageUrl"] for slide in found}), 4)

    def test_fill_objects_skips_slides_without_images(self) -> None:
        slides = [
            compose.normalize_slide(
                {"layout": "cover", "heading": "С фото", "groups": [{"id": "copy", "items": [{"kind": "heading", "text": "С фото", "size": 64}]}, {"id": "media", "items": [{"kind": "image", "prompt": "rabbit", "src": ""}]}]},
                0,
                "carousel",
            ),
            compose.normalize_slide(
                {"layout": "stack", "heading": "Без фото", "groups": [{"id": "copy", "items": [{"kind": "heading", "text": "Без фото", "size": 64}, {"kind": "body", "text": "Только мысль.", "size": 42}]}]},
                1,
                "carousel",
            ),
        ]
        with patch("pins.config.optional_env", return_value="token"), patch(
            "pins.search_arena_for_images", return_value=["https://images.are.na/rabbit.jpg"]
        ), patch("pins.media.generate_image") as image:
            found = pins.fill_objects(slides, topic="кролик", fmt="carousel")
        image.assert_not_called()
        self.assertEqual(found[0]["imageUrl"], "https://images.are.na/rabbit.jpg")
        self.assertFalse(found[1].get("imageUrl"))
        self.assertFalse(any(item.get("kind") == "image" for group in found[1].get("groups") or [] for item in group.get("items") or []))

    def test_fill_objects_generates_illustrations_without_photo_search(self) -> None:
        slides = [
            compose.normalize_slide(
                {
                    "layout": "cover",
                    "heading": "Кролик",
                    "groups": [
                        {"id": "copy", "items": [{"kind": "heading", "text": "Кролик", "size": 64}]},
                        {"id": "media", "items": [{"kind": "image", "prompt": "rabbit", "src": "https://images.are.na/rabbit.jpg"}]},
                        {"id": "illustration-1", "box": {"x": 0.74, "y": 0.08, "w": 0.18, "h": 0.12}, "items": [{"kind": "illustration", "prompt": "hand drawn arrow", "src": ""}]},
                    ],
                },
                0,
                "carousel",
            )
        ]
        with patch("pins.config.optional_env", return_value="token"), patch(
            "pins.search_arena_for_images"
        ) as search, patch(
            "pins.media.generate_image",
            return_value={"images": [{"url": "https://example.com/arrow.png"}]},
        ) as image:
            found = pins.fill_objects(slides, topic="кролик", fmt="carousel")
        search.assert_not_called()
        prompt = image.call_args.kwargs.get("prompt") or image.call_args.args[0]
        self.assertIn("filler object", prompt)
        self.assertEqual(image.call_args.kwargs["aspect_ratio"], "1:1")
        self.assertEqual(found[0]["imageUrl"], "https://images.are.na/rabbit.jpg")
        illustration = next(item for group in found[0]["groups"] for item in group.get("items") or [] if item.get("kind") == "illustration")
        self.assertEqual(illustration["src"], "https://example.com/arrow.png")

    def test_from_reference_keeps_director_boxes_and_tight_leading(self) -> None:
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
                "from_reference": True,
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

    def test_humanize_keeps_small_angles(self) -> None:
        slides = [
            compose.normalize_slide(
                {
                    "layout": "split",
                    "recipe": "split",
                    "groups": [
                        {"id": "media", "box": {"x": 0.1, "y": 0.1, "w": 0.4, "h": 0.4}, "items": [{"kind": "image", "src": "https://example.com/a.png", "prompt": "rabbit"}]},
                        {"id": "heading", "box": {"x": 0.1, "y": 0.6, "w": 0.8, "h": 0.2}, "items": [{"kind": "heading", "text": "Раз", "size": 56}]},
                    ],
                },
                0,
                "carousel",
            ),
            compose.normalize_slide(
                {
                    "layout": "split",
                    "recipe": "split",
                    "groups": [
                        {"id": "media", "box": {"x": 0.1, "y": 0.1, "w": 0.4, "h": 0.4}, "items": [{"kind": "image", "src": "https://example.com/b.png", "prompt": "fence"}]},
                        {"id": "heading", "box": {"x": 0.1, "y": 0.6, "w": 0.8, "h": 0.2}, "items": [{"kind": "heading", "text": "Два", "size": 56}]},
                    ],
                },
                1,
                "carousel",
            ),
        ]
        slides[0]["recipe"] = "split"
        slides[1]["recipe"] = "split"
        out = humanize.apply(slides, "carousel")
        image = next(item for group in out[1]["groups"] for item in group.get("items") or [] if item.get("kind") == "image")
        self.assertLessEqual(abs(float(image.get("angle") or 0)), 4)
        self.assertNotEqual(out[0]["groups"][0]["box"]["x"], out[1]["groups"][0]["box"]["x"])


if __name__ == "__main__":
    unittest.main()
