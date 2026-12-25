from __future__ import annotations

import base64
import io
import sys
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(ROOT))

import compose


def _png_data_url(color: tuple[int, int, int]) -> str:
    image = Image.new("RGB", (80, 100), color)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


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
                "fonts": {"display": "Montserrat", "body": "Manrope"},
                "brand": "Deckva",
            },
            [slide],
        )
        objects = fabric["slides"][0]["objects"]
        kinds = [obj["type"] for obj in objects]
        self.assertIn("image", kinds)
        texts = [obj for obj in objects if obj["type"] == "textbox"]
        self.assertTrue(any(obj["text"] == "Домашний кофе" for obj in texts))
        self.assertFalse(any(obj.get("infinityLayerRole") == "brand" or obj.get("text") == "Deckva" for obj in objects))
        self.assertTrue(all(obj.get("selectable") is not False for obj in texts))
        heading = next(obj for obj in texts if obj["text"] == "Домашний кофе")
        self.assertEqual(heading["fontFamily"], "Montserrat")
        self.assertEqual(heading["infinityGroupId"], "s0-heading")
        image = next(obj for obj in objects if obj["type"] == "image")
        self.assertEqual(image["infinityGroupId"], "s0-media")
        self.assertLess(heading["left"], image["left"])
        self.assertGreater(image["left"], 1920 * 0.05)
        self.assertLess(image["left"] + image["width"], 1920 * 0.96)
        self.assertLess(image["height"], 1080 * 0.78)
        self.assertGreater(image["top"], 1080 * 0.08)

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

    def test_blocks_stay_transparent_even_if_palette_surface_is_tinted(self) -> None:
        slide = compose.normalize_slide(
            {
                "layout": "cards",
                "groups": [
                    {
                        "id": "copy",
                        "box": {"x": 0.06, "y": 0.1, "w": 0.88, "h": 0.2},
                        "items": [{"kind": "heading", "text": "Scratch, GDevelop или Godot", "size": 48}],
                    },
                    {
                        "id": "card-0",
                        "box": {"x": 0.06, "y": 0.34, "w": 0.27, "h": 0.52},
                        "items": [{"kind": "card", "text": "Scratch", "about": "Если хочешь собирать команды из цветных блоков."}],
                    },
                    {
                        "id": "card-1",
                        "box": {"x": 0.365, "y": 0.34, "w": 0.27, "h": 0.52},
                        "items": [{"kind": "card", "text": "GDevelop", "about": "Если хочешь задавать правила игры через события."}],
                    },
                    {
                        "id": "card-2",
                        "box": {"x": 0.67, "y": 0.34, "w": 0.27, "h": 0.52},
                        "items": [{"kind": "card", "text": "Godot", "about": "Если хочешь освоить программирование и писать код для игры."}],
                    },
                ],
            },
            1,
            "presentation",
        )
        fabric = compose.build_fabric(
            {
                "format": "presentation",
                "palette": {"bg": "#F4F1EA", "text": "#171717", "secondary": "#6B6560", "accent": "#C4531A", "surface": "#E8DFF2"},
                "fonts": {"display": "Manrope", "body": "Manrope"},
            },
            [slide],
        )
        objects = fabric["slides"][0]["objects"]
        surfaces = [obj for obj in objects if obj.get("infinityLayerRole") == "surface"]
        self.assertEqual(len(surfaces), 3)
        self.assertTrue(all(obj["fill"] == "transparent" and obj.get("stroke") for obj in surfaces))
        self.assertTrue(all(obj["height"] > 1080 * 0.5 for obj in surfaces))
        bottoms = [obj["top"] + obj["height"] for obj in surfaces]
        self.assertGreater(min(bottoms), 1080 * 0.82)
        self.assertLess(max(bottoms) - min(obj["top"] for obj in surfaces), 1080 * 0.7)

    def test_carousel_drops_word_kicker_and_keeps_heading_inside(self) -> None:
        slide = compose.normalize_slide(
            {
                "layout": "stack",
                "groups": [
                    {
                        "id": "copy",
                        "box": {"x": 0.95, "y": 0.1, "w": 0.2, "h": 0.5},
                        "items": [
                            {"kind": "kicker", "text": "ранних", "size": 22},
                            {"kind": "body", "text": "ранних", "size": 18},
                            {"kind": "heading", "text": "04 · Каждый расход на ИИ", "size": 56},
                            {"kind": "body", "text": "Польза должна быть видна сразу.", "size": 18},
                        ],
                    }
                ],
            },
            0,
            "carousel",
        )
        fabric = compose.build_fabric(
            {
                "format": "carousel",
                "palette": {"bg": "#FF5A2A", "text": "#FFFFFF", "secondary": "#FFD6C8", "accent": "#FFFFFF"},
                "fonts": {"display": "Manrope", "body": "Manrope"},
            },
            [slide],
        )
        width, height = compose.canvas_size("carousel")
        objects = fabric["slides"][0]["objects"]
        self.assertFalse(any(obj.get("text") == "ранних" for obj in objects))
        heading = next(obj for obj in objects if obj.get("infinityLayerRole") == "heading")
        body = next(obj for obj in objects if obj.get("infinityLayerRole") == "body")
        self.assertGreaterEqual(body["fontSize"], 36)
        self.assertEqual(body["fontWeight"], "normal")
        self.assertLess(body["fontSize"], heading["fontSize"])
        self.assertGreaterEqual(heading["left"], 0)
        self.assertGreaterEqual(heading["top"], 0)
        self.assertLessEqual(heading["left"] + heading["width"], width)
        self.assertLessEqual(heading["top"] + heading["height"], height)

    def test_presentation_text_slide_fills_the_canvas(self) -> None:
        slide = compose.normalize_slide(
            {
                "layout": "stack",
                "groups": [
                    {
                        "id": "copy",
                        "box": {"x": 0.08, "y": 0.12, "w": 0.5, "h": 0.24},
                        "items": [
                            {"kind": "kicker", "text": "07 / RULE", "size": 20},
                            {"kind": "heading", "text": "If it is hard to undo, a human approves it.", "size": 48},
                            {"kind": "body", "text": "Apply the same test to money, data, access and promises.", "size": 24},
                        ],
                    }
                ],
            },
            0,
            "presentation",
        )
        fabric = compose.build_fabric(
            {
                "format": "presentation",
                "palette": {"bg": "#D7EFFF", "text": "#171717", "secondary": "#6B6560", "accent": "#C4531A"},
                "fonts": {"display": "Manrope", "body": "Manrope"},
            },
            [slide],
        )
        texts = [obj for obj in fabric["slides"][0]["objects"] if obj["type"] == "textbox" and obj.get("infinityLayerRole") in {"heading", "body", "kicker"}]
        heading = next(obj for obj in texts if obj.get("infinityLayerRole") == "heading")
        body = next(obj for obj in texts if obj.get("infinityLayerRole") == "body")
        self.assertFalse(any(obj.get("infinityLayerRole") == "kicker" for obj in texts))
        self.assertGreaterEqual(heading["fontSize"], 96)
        self.assertGreaterEqual(body["fontSize"], 40)
        self.assertLessEqual(body["fontSize"], 48)
        self.assertEqual(body["fontWeight"], "normal")
        self.assertGreaterEqual(body["top"], heading["top"] + heading["height"])
        bottom = max(obj["top"] + obj["height"] for obj in texts)
        self.assertGreater(bottom, 1080 * 0.42)
        self.assertGreater(heading["width"], 1920 * 0.7)

    def test_presentation_split_keeps_inset_photo(self) -> None:
        slide = compose.normalize_slide(
            {
                "layout": "split",
                "groups": [
                    {"id": "media", "box": {"x": 0.05, "y": 0.14, "w": 0.44, "h": 0.4}, "items": [{"kind": "image", "src": "https://example.com/photo.png", "prompt": "workflow"}]},
                    {"id": "copy", "box": {"x": 0.53, "y": 0.18, "w": 0.42, "h": 0.3}, "items": [{"kind": "heading", "text": "Start with one workflow", "size": 56}]},
                ],
            },
            0,
            "presentation",
        )
        fabric = compose.build_fabric(
            {
                "format": "presentation",
                "palette": {"bg": "#D7EFFF", "text": "#171717", "secondary": "#6B6560", "accent": "#C4531A"},
                "fonts": {"display": "Manrope", "body": "Manrope"},
            },
            [slide],
        )
        image = next(obj for obj in fabric["slides"][0]["objects"] if obj["type"] == "image")
        heading = next(obj for obj in fabric["slides"][0]["objects"] if obj.get("text") == "Start with one workflow")
        self.assertLess(image["height"], 1080 * 0.78)
        self.assertGreater(image["top"], 1080 * 0.08)
        self.assertGreater(image["left"], heading["left"] + heading["width"] - 8)
        self.assertGreater(heading["left"], 1920 * 0.04)
        self.assertLess(image["left"] + image["width"], 1920 * 0.96)

    def test_columns_keep_image_off_the_text(self) -> None:
        slide = compose.normalize_slide(
            {
                "layout": "split",
                "groups": [
                    {"id": "media", "box": {"x": 0.0, "y": 0.0, "w": 0.55, "h": 1.0}, "items": [{"kind": "image", "src": "https://example.com/photo.png", "prompt": "rust"}]},
                    {"id": "copy", "box": {"x": 0.42, "y": 0.12, "w": 0.5, "h": 0.7}, "items": [{"kind": "heading", "text": "Пишите свой код", "size": 56}, {"kind": "body", "text": "Сделайте калькулятор и список дел.", "size": 28}]},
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
        objects = fabric["slides"][0]["objects"]
        image = next(obj for obj in objects if obj["type"] == "image")
        texts = [obj for obj in objects if obj["type"] == "textbox" and obj.get("infinityLayerRole") in {"heading", "body"}]
        for text in texts:
            overlap = not (
                image["left"] + image["width"] <= text["left"]
                or text["left"] + text["width"] <= image["left"]
                or image["top"] + image["height"] <= text["top"]
                or text["top"] + text["height"] <= image["top"]
            )
            self.assertFalse(overlap)
        heading, body = texts
        self.assertGreaterEqual(body["top"], heading["top"] + heading["height"])

    def test_code_renders_as_markdown_block(self) -> None:
        slide = compose.normalize_slide(
            {
                "layout": "stack",
                "groups": [
                    {
                        "id": "copy",
                        "box": {"x": 0.08, "y": 0.12, "w": 0.84, "h": 0.7},
                        "items": [
                            {"kind": "heading", "text": "Начните с rustup", "size": 56},
                            {"kind": "body", "text": "```\nrustc --version\ncargo --version\n```", "size": 24},
                        ],
                    }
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
        objects = fabric["slides"][0]["objects"]
        block = next(obj for obj in objects if obj.get("infinityLayerRole") == "code" and obj["type"] == "rect")
        code = next(obj for obj in objects if obj.get("infinityLayerRole") == "code" and obj["type"] == "textbox")
        self.assertEqual(block["fill"], "#141414")
        self.assertEqual(code["fontFamily"], "JetBrains Mono")
        self.assertIn("rustc --version", code["text"])
        self.assertGreaterEqual(code["left"], block["left"])
        self.assertGreaterEqual(code["top"], block["top"])
        self.assertGreater(block["height"], code["height"] + 40)
        self.assertGreaterEqual(block["top"] + block["height"], 1350 * 0.86)

    def test_palette_of_forbids_colored_blocks(self) -> None:
        palette = compose.palette_of({"bg": "#D7EFFF", "text": "#102033", "secondary": "#3D5A73", "accent": "#FF5C34", "surface": "#E8DFF2"})
        self.assertEqual(palette["surface"], "transparent")

    def test_presentation_deck_does_not_repeat_card_grids(self) -> None:
        slides = [
            compose.normalize_slide(
                {
                    "layout": "cards",
                    "groups": [
                        {"id": "copy", "items": [{"kind": "heading", "text": f"Слайд {index + 1}", "size": 48}]},
                        {"id": "card-0", "items": [{"kind": "card", "text": "Act", "about": "Сделать сразу."}]},
                        {"id": "card-1", "items": [{"kind": "card", "text": "Ask", "about": "Уточнить правило."}]},
                        {"id": "card-2", "items": [{"kind": "card", "text": "Stop", "about": "Не продолжать."}]},
                    ],
                },
                index,
                "presentation",
            )
            for index in range(6)
        ]
        varied = compose.vary_presentation_layouts(slides)
        layouts = [slide["layout"] for slide in varied]
        self.assertEqual(layouts[0], "cover")
        self.assertEqual(layouts[-1], "close")
        self.assertGreaterEqual(len(set(layouts)), 3)
        self.assertGreaterEqual(sum(layout in {"cards", "columns", "metrics", "steps"} for layout in layouts), 2)
        fabric = compose.build_fabric(
            {
                "format": "presentation",
                "palette": {"bg": "#D7EFFF", "text": "#171717", "secondary": "#6B6560", "accent": "#C4531A"},
                "fonts": {"display": "Manrope", "body": "Manrope"},
            },
            slides,
        )
        card_slides = 0
        for slide in fabric["slides"]:
            titles = [obj for obj in slide["objects"] if obj.get("infinityLayerRole") == "heading"]
            if sum(1 for obj in titles if obj.get("text") in {"Act", "Ask", "Stop"}) >= 3:
                card_slides += 1
        self.assertGreaterEqual(card_slides, 2)

    def test_presentation_deck_keeps_one_palette_and_can_bleed(self) -> None:
        slides = [
            compose.normalize_slide(
                {
                    "layout": "fullbleed" if index == 1 else "split",
                    "groups": [
                        {"id": "media", "box": {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0}, "items": [{"kind": "image", "src": "https://example.com/photo.png", "prompt": "coffee"}]},
                        {"id": "copy", "box": {"x": 0.08, "y": 0.6, "w": 0.8, "h": 0.3}, "items": [{"kind": "heading", "text": f"Слайд {index + 1}", "size": 56}]},
                    ],
                },
                index,
                "presentation",
            )
            for index in range(4)
        ]
        fabric = compose.build_fabric(
            {
                "format": "presentation",
                "layer_direction": "photo-right",
                "palette": {"bg": "#D7EFFF", "text": "#171717", "secondary": "#6B6560", "accent": "#C4531A"},
                "fonts": {"display": "Manrope", "body": "Manrope"},
            },
            slides,
        )
        self.assertEqual({slide["background"] for slide in fabric["slides"]}, {"#D7EFFF"})
        photo_slides = 0
        bled = False
        for slide in fabric["slides"]:
            images = [obj for obj in slide["objects"] if obj["type"] == "image"]
            if not images:
                continue
            photo_slides += 1
            image = images[0]
            if image["width"] >= 1920 * 0.95 and image["height"] >= 1080 * 0.95:
                bled = True
                continue
            self.assertLess(image["height"], 1080 * 0.78)
            self.assertGreater(image["top"], 1080 * 0.08)
        self.assertEqual(photo_slides, 4)
        self.assertTrue(bled)

    def test_slide_copy_drops_emoji_hashtags_and_ai_marks(self) -> None:
        slide = compose.normalize_slide(
            {
                "layout": "stack",
                "groups": [
                    {"id": "heading", "box": {"x": 0.08, "y": 0.16, "w": 0.84, "h": 0.28}, "items": [{"kind": "heading", "text": "Кофе дома ✨ #утро", "size": 72}]},
                    {"id": "paragraph", "box": {"x": 0.08, "y": 0.48, "w": 0.84, "h": 0.28}, "items": [{"kind": "body", "text": "Сгенерировано нейросетью. Зерно лежит в закрытой пачке.", "size": 28}]},
                ],
            },
            0,
            "carousel",
        )
        fabric = compose.build_fabric(
            {
                "format": "carousel",
                "follow_layout": True,
                "palette": {"bg": "#F4F1EA", "text": "#171717", "secondary": "#6B6560", "accent": "#C4531A"},
                "fonts": {"display": "Manrope", "body": "Manrope"},
            },
            [slide],
        )
        texts = " ".join(str(obj.get("text") or "") for obj in fabric["slides"][0]["objects"] if obj["type"] == "textbox")
        self.assertIn("Кофе дома", texts)
        self.assertIn("Зерно лежит", texts)
        self.assertNotIn("✨", texts)
        self.assertNotIn("#утро", texts)
        self.assertNotIn("нейросетью", texts)
        heading = next(obj for obj in fabric["slides"][0]["objects"] if obj.get("infinityLayerRole") == "heading")
        body = next(obj for obj in fabric["slides"][0]["objects"] if obj.get("infinityLayerRole") == "body")
        self.assertGreaterEqual(heading["fontSize"], 64)
        self.assertGreaterEqual(body["fontSize"], 36)

    def test_followed_layout_keeps_reference_fonts_and_split_boxes(self) -> None:
        slide = compose.normalize_slide(
            {
                "layout": "split",
                "groups": [
                    {"id": "media", "box": {"x": 0.06, "y": 0.12, "w": 0.40, "h": 0.74}, "items": [{"kind": "image", "src": "https://example.com/photo.png", "prompt": "coffee"}]},
                    {"id": "heading", "box": {"x": 0.52, "y": 0.14, "w": 0.40, "h": 0.28}, "items": [{"kind": "heading", "text": "Свой ритм", "size": 72}]},
                    {"id": "paragraph", "box": {"x": 0.52, "y": 0.62, "w": 0.40, "h": 0.22}, "items": [{"kind": "body", "text": "Текст стоит отдельно от заголовка.", "size": 28}]},
                ],
            },
            0,
            "presentation",
        )
        fabric = compose.build_fabric(
            {
                "format": "presentation",
                "follow_layout": True,
                "style": "brutalism",
                "palette": {"bg": "#F4F1EA", "text": "#171717", "secondary": "#6B6560", "accent": "#C4531A"},
                "fonts": {"display": "PT Serif", "body": "PT Sans"},
            },
            [slide],
        )
        heading = next(obj for obj in fabric["slides"][0]["objects"] if obj.get("text") == "Свой ритм")
        body = next(obj for obj in fabric["slides"][0]["objects"] if obj.get("infinityLayerRole") == "body")
        self.assertEqual(heading["fontFamily"], "PT Serif")
        self.assertEqual(body["fontFamily"], "PT Sans")
        self.assertGreater(heading["left"], 1920 * 0.45)
        self.assertGreater(body["top"], heading["top"] + heading["height"])
        self.assertGreater(body["top"], 1080 * 0.5)

    def test_followed_layout_keeps_photo_on_the_left(self) -> None:
        slide = compose.normalize_slide(
            {
                "layout": "split",
                "groups": [
                    {"id": "media", "box": {"x": 0.05, "y": 0.14, "w": 0.40, "h": 0.72}, "items": [{"kind": "image", "src": "https://example.com/photo.png", "prompt": "coffee"}]},
                    {"id": "copy", "box": {"x": 0.52, "y": 0.18, "w": 0.42, "h": 0.64}, "items": [{"kind": "heading", "text": "Слева кадр", "size": 72}]},
                ],
            },
            0,
            "presentation",
        )
        fabric = compose.build_fabric(
            {
                "format": "presentation",
                "follow_layout": True,
                "layer_direction": "photo-left",
                "palette": {"bg": "#F4F1EA", "text": "#171717", "secondary": "#6B6560", "accent": "#C4531A"},
                "fonts": {"display": "Manrope", "body": "Manrope"},
            },
            [slide],
        )
        image = next(obj for obj in fabric["slides"][0]["objects"] if obj["type"] == "image")
        heading = next(obj for obj in fabric["slides"][0]["objects"] if obj.get("text") == "Слева кадр")
        self.assertLess(image["left"], 1920 * 0.2)
        self.assertGreater(heading["left"], image["left"] + image["width"] - 8)

    def test_heading_paragraph_and_list_are_separate_groups(self) -> None:
        slide = compose.normalize_slide(
            {
                "layout": "split",
                "groups": [
                    {"id": "media", "box": {"x": 0.54, "y": 0.16, "w": 0.40, "h": 0.68}, "items": [{"kind": "image", "src": "https://example.com/photo.png", "prompt": "coffee"}]},
                    {
                        "id": "copy",
                        "box": {"x": 0.06, "y": 0.14, "w": 0.44, "h": 0.72},
                        "items": [
                            {"kind": "heading", "text": "Как хранить зерно", "size": 64},
                            {"kind": "body", "text": "Пачка остаётся закрытой и стоит в сухом шкафу.", "size": 48},
                            {"kind": "list", "text": "• Закрой пачку\n• Убери от света\n• Не храни у плиты", "size": 48},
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
                "layer_direction": "photo-right",
                "palette": {"bg": "#D7EFFF", "text": "#171717", "secondary": "#6B6560", "accent": "#C4531A"},
                "fonts": {"display": "Manrope", "body": "Manrope"},
            },
            [slide],
        )
        objects = fabric["slides"][0]["objects"]
        heading = next(obj for obj in objects if obj.get("text") == "Как хранить зерно")
        paragraph = next(obj for obj in objects if obj.get("text") == "Пачка остаётся закрытой и стоит в сухом шкафу.")
        blocks = [obj for obj in objects if obj.get("infinityLayerRole") == "surface" and obj.get("stroke")]
        self.assertNotEqual(heading["infinityGroupId"], paragraph["infinityGroupId"])
        self.assertGreaterEqual(len(blocks), 3)
        self.assertTrue(any("Закрой пачку" in str(obj.get("text") or "") for obj in objects))
        self.assertTrue(any(obj["type"] == "image" for obj in objects))

    def test_presentation_drops_tiny_kicker_and_keeps_text_apart(self) -> None:
        slide = compose.normalize_slide(
            {
                "layout": "split",
                "groups": [
                    {"id": "media", "box": {"x": 0.54, "y": 0.16, "w": 0.40, "h": 0.68}, "items": [{"kind": "image", "src": "https://example.com/photo.png", "prompt": "crowd"}]},
                    {
                        "id": "copy",
                        "box": {"x": 0.06, "y": 0.14, "w": 0.44, "h": 0.72},
                        "items": [
                            {"kind": "kicker", "text": "should", "size": 18},
                            {"kind": "heading", "text": "rewards in 2026", "size": 96},
                            {"kind": "body", "text": "A algorithm brand should post this week.", "size": 18},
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
                "layer_direction": "photo-right",
                "palette": {"bg": "#E31C3D", "text": "#FFFFFF", "secondary": "#FFD6DC", "accent": "#FFFFFF"},
                "fonts": {"display": "Manrope", "body": "Manrope"},
            },
            [slide],
        )
        objects = fabric["slides"][0]["objects"]
        texts = [obj for obj in objects if obj["type"] == "textbox"]
        self.assertFalse(any(obj.get("text") == "should" for obj in texts))
        self.assertFalse(any(obj.get("infinityLayerRole") == "page" for obj in objects))
        heading = next(obj for obj in texts if obj.get("infinityLayerRole") == "heading")
        body = next(obj for obj in texts if obj.get("infinityLayerRole") == "body")
        self.assertGreaterEqual(heading["fontSize"], 96)
        self.assertGreaterEqual(body["fontSize"], 40)
        self.assertEqual(body["fontWeight"], "normal")
        self.assertGreaterEqual(body["top"], heading["top"] + heading["height"])
        numbered = compose.build_fabric(
            {
                "format": "presentation",
                "showNumbers": True,
                "layer_direction": "photo-right",
                "palette": {"bg": "#E31C3D", "text": "#FFFFFF", "secondary": "#FFD6DC", "accent": "#FFFFFF"},
                "fonts": {"display": "Manrope", "body": "Manrope"},
            },
            [slide],
        )
        self.assertTrue(any(obj.get("infinityLayerRole") == "page" for obj in numbered["slides"][0]["objects"]))

    def test_empty_text_layers_are_dropped(self) -> None:
        slide = compose.normalize_slide(
            {
                "layout": "cover",
                "heading": "Стол",
                "about": "Тёплое дерево и спокойный свет.",
                "groups": [
                    {"id": "media", "box": {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0}, "items": [{"kind": "image", "src": "https://example.com/table.png", "prompt": "table"}]},
                    {"id": "heading", "box": {"x": 0.08, "y": 0.08, "w": 0.84, "h": 0.12}, "items": [{"kind": "heading", "text": "", "size": 40}]},
                    {"id": "paragraph", "box": {"x": 0.08, "y": 0.22, "w": 0.84, "h": 0.12}, "items": [{"kind": "body", "text": "   ", "size": 42}]},
                    {"id": "list", "box": {"x": 0.08, "y": 0.36, "w": 0.84, "h": 0.12}, "items": [{"kind": "list", "text": "", "size": 42}]},
                ],
            },
            0,
            "carousel",
        )
        fabric = compose.build_fabric(
            {
                "format": "carousel",
                "from_pins": True,
                "palette": {"bg": "#111111", "text": "#F7F5F0", "secondary": "#DDDDDD", "accent": "#FF00AA"},
                "fonts": {"display": "PT Serif", "body": "Manrope"},
            },
            [slide],
        )
        texts = [obj for obj in fabric["slides"][0]["objects"] if obj["type"] == "textbox"]
        self.assertTrue(texts)
        self.assertTrue(all(str(obj.get("text") or "").strip() for obj in texts))
        self.assertTrue(any(obj.get("text") == "Стол" for obj in texts))
        self.assertTrue(any("Тёплое дерево" in str(obj.get("text") or "") for obj in texts))

    def test_tight_copy_box_does_not_overlap_text(self) -> None:
        slide = compose.normalize_slide(
            {
                "layout": "cover",
                "groups": [
                    {"id": "media", "box": {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0}, "items": [{"kind": "image", "src": "https://example.com/bust.png", "prompt": "bust"}]},
                    {
                        "id": "copy",
                        "box": {"x": 0.42, "y": 0.18, "w": 0.46, "h": 0.16},
                        "items": [
                            {"kind": "heading", "text": "Spend shows cost", "size": 42},
                            {"kind": "body", "text": "Week 1 notes how a habit starts and what the finished tasks show.", "size": 42},
                            {"kind": "list", "text": "• value\n• a bill that grows\n• closer look", "size": 42},
                        ],
                    },
                ],
            },
            0,
            "carousel",
        )
        fabric = compose.build_fabric(
            {
                "format": "carousel",
                "from_pins": True,
                "palette": {"bg": "#3A2A22", "text": "#F7F5F0", "secondary": "#DDDDDD", "accent": "#FF00AA"},
                "fonts": {"display": "Manrope", "body": "Manrope"},
            },
            [slide],
        )
        texts = [obj for obj in fabric["slides"][0]["objects"] if obj["type"] == "textbox"]
        self.assertGreaterEqual(len(texts), 3)
        for index, current in enumerate(texts):
            for previous in texts[:index]:
                overlap = not (
                    previous["left"] + previous["width"] <= current["left"]
                    or current["left"] + current["width"] <= previous["left"]
                    or previous["top"] + previous["height"] <= current["top"]
                    or current["top"] + current["height"] <= previous["top"]
                )
                self.assertFalse(overlap)

        presentation = compose.normalize_slide(
            {
                "layout": "split",
                "groups": [
                    {"id": "media", "box": {"x": 0.54, "y": 0.16, "w": 0.40, "h": 0.68}, "items": [{"kind": "image", "src": "https://example.com/photo.png", "prompt": "coffee"}]},
                    {
                        "id": "copy",
                        "box": {"x": 0.06, "y": 0.14, "w": 0.44, "h": 0.18},
                        "items": [
                            {"kind": "heading", "text": "Spend shows cost", "size": 64},
                            {"kind": "body", "text": "A finished habit needs a closer look when the bill keeps growing.", "size": 48},
                        ],
                    },
                ],
            },
            0,
            "presentation",
        )
        deck = compose.build_fabric(
            {
                "format": "presentation",
                "layer_direction": "photo-right",
                "palette": {"bg": "#F4F1EA", "text": "#171717", "secondary": "#6B6560", "accent": "#C4531A"},
                "fonts": {"display": "Manrope", "body": "Manrope"},
            },
            [presentation],
        )
        blocks = [obj for obj in deck["slides"][0]["objects"] if obj["type"] == "textbox"]
        heading = next(obj for obj in blocks if obj.get("infinityLayerRole") == "heading")
        body = next(obj for obj in blocks if obj.get("infinityLayerRole") == "body")
        self.assertGreaterEqual(body["top"], heading["top"] + heading["height"])

    def test_list_becomes_blocks_and_carousel_gets_a_next_arrow(self) -> None:
        slide = compose.normalize_slide(
            {
                "layout": "stack",
                "groups": [
                    {"id": "heading", "box": {"x": 0.08, "y": 0.08, "w": 0.84, "h": 0.18}, "items": [{"kind": "heading", "text": "Три шага", "size": 64}]},
                    {"id": "list", "box": {"x": 0.08, "y": 0.30, "w": 0.84, "h": 0.40}, "items": [{"kind": "list", "text": "Выбери движок\nСобери сцену\nПроверь управление", "size": 36}]},
                ],
            },
            0,
            "carousel",
        )
        fabric = compose.build_fabric(
            {
                "format": "carousel",
                "palette": {"bg": "#FFFFFF", "text": "#111111", "secondary": "#777777", "accent": "#FF5C34"},
                "fonts": {"display": "Manrope", "body": "Manrope"},
            },
            [slide, slide],
        )
        objects = fabric["slides"][0]["objects"]
        texts = [obj.get("text") for obj in objects if obj.get("type") == "textbox"]
        self.assertTrue(any(text and "движок" in text for text in texts))
        self.assertTrue(any(obj.get("infinityLayerRole") == "surface" and obj.get("stroke") for obj in objects))
        self.assertTrue(any(obj.get("infinityLayerRole") == "arrow" for obj in objects))
        last = fabric["slides"][1]["objects"]
        self.assertFalse(any(obj.get("id") == "s1-next-shaft" for obj in last))

    def test_text_over_photo_gets_contrasting_fill(self) -> None:
        light = compose.build_fabric(
            {
                "format": "carousel",
                "from_pins": True,
                "palette": {"bg": "#111111", "text": "#F7F5F0", "secondary": "#DDDDDD", "accent": "#FF00AA"},
                "fonts": {"display": "PT Serif", "body": "Manrope"},
            },
            [
                compose.normalize_slide(
                    {
                        "layout": "cover",
                        "groups": [
                            {"id": "media", "box": {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0}, "items": [{"kind": "image", "src": _png_data_url((245, 242, 236)), "prompt": "table"}]},
                            {"id": "copy", "box": {"x": 0.08, "y": 0.08, "w": 0.84, "h": 0.24}, "items": [{"kind": "heading", "text": "Стол", "size": 64}]},
                        ],
                    },
                    0,
                    "carousel",
                )
            ],
        )
        heading = next(obj for obj in light["slides"][0]["objects"] if obj.get("text") == "Стол")
        self.assertEqual(heading["fill"], "#171717")

        dark = compose.build_fabric(
            {
                "format": "presentation",
                "layer_direction": "photo-right",
                "palette": {"bg": "#F4F1EA", "text": "#171717", "secondary": "#6B6560", "accent": "#C4531A"},
                "fonts": {"display": "Manrope", "body": "Manrope"},
            },
            [
                compose.normalize_slide(
                    {
                        "layout": "split",
                        "groups": [
                            {"id": "media", "box": {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0}, "items": [{"kind": "image", "src": _png_data_url((18, 18, 18)), "prompt": "night"}]},
                            {"id": "copy", "box": {"x": 0.08, "y": 0.2, "w": 0.4, "h": 0.4}, "items": [{"kind": "heading", "text": "Ночь", "size": 72}]},
                        ],
                    },
                    0,
                    "presentation",
                )
            ],
        )
        title = next(obj for obj in dark["slides"][0]["objects"] if obj.get("text") == "Ночь")
        image = next(obj for obj in dark["slides"][0]["objects"] if obj["type"] == "image")
        overlaps = not (
            title["left"] + title["width"] <= image["left"]
            or image["left"] + image["width"] <= title["left"]
            or title["top"] + title["height"] <= image["top"]
            or image["top"] + image["height"] <= title["top"]
        )
        if overlaps:
            self.assertEqual(title["fill"], "#F7F5F0")
        else:
            self.assertEqual(title["fill"], "#171717")


if __name__ == "__main__":
    unittest.main()
