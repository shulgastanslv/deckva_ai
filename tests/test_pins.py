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
                    "groups": [
                        {"id": "copy", "items": [{"kind": "heading", "text": "Кролик", "size": 64}]},
                        {"id": "media", "items": [{"kind": "image", "prompt": "rabbit", "src": ""}]},
                    ],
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

    def test_search_pins_fills_every_slide(self) -> None:
        slides = [
            compose.normalize_slide(
                {"layout": "cover", "heading": f"Слайд {index + 1}", "groups": [{"id": "copy", "items": [{"kind": "heading", "text": f"Слайд {index + 1}", "size": 64}]}, {"id": "media", "items": [{"kind": "image", "prompt": "rabbit", "src": ""}]}]},
                index,
                "carousel",
            )
            for index in range(4)
        ]
        urls = [f"https://images.are.na/slide-{index}.jpg" for index in range(4)]

        def fake_search(topic: str, count: int = 1, **kwargs: object) -> list[str]:
            del topic, count, kwargs
            return list(urls)

        with patch("pins.config.require_env", return_value="token"), patch(
            "pins.search.pick_photo_filter", return_value={"id": "street", "query": "street photography"}
        ), patch("pins.search_arena_for_images", side_effect=fake_search), patch(
            "pins.background_ok", return_value=True
        ), patch("pins.media.generate_image") as image:
            found, chosen = __import__("pins").search_pins(slides, topic="кролик")
        image.assert_not_called()
        self.assertEqual(chosen["id"], "street")
        self.assertEqual(len(found), 4)
        self.assertEqual({slide["imageUrl"] for slide in found}, set(urls))

    def test_search_pins_keeps_a_split_crop(self) -> None:
        slides = [
            compose.normalize_slide(
                {
                    "layout": "split",
                    "heading": "Кролик",
                    "groups": [
                        {"id": "media", "box": {"x": 0.08, "y": 0.12, "w": 0.84, "h": 0.4}, "items": [{"kind": "image", "prompt": "rabbit", "src": ""}]},
                        {"id": "copy", "box": {"x": 0.08, "y": 0.56, "w": 0.84, "h": 0.32}, "items": [{"kind": "heading", "text": "Кролик", "size": 64}]},
                    ],
                },
                0,
                "carousel",
            )
        ]
        with patch("pins.config.require_env", return_value="token"), patch(
            "pins.search.pick_photo_filter", return_value={"id": "street", "query": "street photography"}
        ), patch("pins.search_arena_for_images", return_value=["https://images.are.na/rabbit.jpg"]), patch(
            "pins.background_ok", return_value=True
        ):
            found, _chosen = __import__("pins").search_pins(slides, topic="кролик")
        media = next(group for group in found[0]["groups"] if group["id"] == "media")
        self.assertEqual(found[0]["imageUrl"], "https://images.are.na/rabbit.jpg")
        self.assertLess(media["box"]["h"], 0.6)
        self.assertFalse(__import__("pins").photo_led(found[0]))

    def test_search_pins_skips_slides_without_images(self) -> None:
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
        with patch("pins.config.require_env", return_value="token"), patch(
            "pins.search.pick_photo_filter", return_value={"id": "street", "query": "street photography"}
        ), patch("pins.search_arena_for_images", return_value=["https://images.are.na/rabbit.jpg"]), patch(
            "pins.background_ok", return_value=True
        ), patch("pins.media.generate_image") as image:
            found, _chosen = __import__("pins").search_pins(slides, topic="кролик")
        image.assert_not_called()
        self.assertEqual(found[0]["imageUrl"], "https://images.are.na/rabbit.jpg")
        self.assertFalse(found[1].get("imageUrl"))
        self.assertFalse(any(item.get("kind") == "image" for group in found[1].get("groups") or [] for item in group.get("items") or []))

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

    def test_convert_pin_restores_empty_copy(self) -> None:
        slide = compose.normalize_slide(
            {
                "layout": "cover",
                "heading": "Кролик у забора",
                "about": "Он смотрит спокойно и никуда не спешит.",
                "imageUrl": "https://example.com/pin.png",
                "groups": [
                    {"id": "media", "box": {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0}, "items": [{"kind": "image", "src": "https://example.com/pin.png", "prompt": "rabbit"}]},
                    {"id": "heading", "box": {"x": 0.08, "y": 0.1, "w": 0.84, "h": 0.16}, "items": [{"kind": "heading", "text": "Кролик у забора", "size": 64}]},
                    {"id": "paragraph", "box": {"x": 0.08, "y": 0.28, "w": 0.84, "h": 0.16}, "items": [{"kind": "body", "text": "Он смотрит спокойно и никуда не спешит.", "size": 42}]},
                ],
            },
            0,
            "carousel",
        )
        with patch(
            "pins.llm.chat_json",
            return_value={
                "layout": "cover",
                "groups": [
                    {"id": "media", "box": {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0}, "items": [{"kind": "image"}]},
                    {"id": "heading", "box": {"x": 0.08, "y": 0.08, "w": 0.84, "h": 0.12}, "items": [{"kind": "heading", "text": "", "size": 40}]},
                    {"id": "paragraph", "box": {"x": 0.08, "y": 0.22, "w": 0.84, "h": 0.12}, "items": [{"kind": "body", "text": "", "size": 42}]},
                ],
            },
        ):
            converted = __import__("pins").convert_pin(slide, language="ru", index=0, total=4)
        texts = [item.get("text") for group in converted["groups"] for item in group.get("items") or [] if item.get("kind") != "image"]
        self.assertIn("Кролик у забора", texts)
        self.assertIn("Он смотрит спокойно и никуда не спешит.", texts)


if __name__ == "__main__":
    unittest.main()
