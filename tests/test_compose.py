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
        self.assertTrue(all(obj["fill"] == "transparent" and obj["opacity"] == 0 for obj in surfaces))
        self.assertTrue(all(obj["height"] > 1080 * 0.5 for obj in surfaces))
        bottoms = [obj["top"] + obj["height"] for obj in surfaces]
        self.assertGreater(min(bottoms), 1080 * 0.82)
        self.assertLess(max(bottoms) - min(obj["top"] for obj in surfaces), 1080 * 0.7)

    def test_kicker_stays_inside_when_copy_box_is_near_the_edge(self) -> None:
        slide = compose.normalize_slide(
            {
                "layout": "stack",
                "groups": [
                    {
                        "id": "copy",
                        "box": {"x": 0.95, "y": 0.1, "w": 0.2, "h": 0.5},
                        "items": [
                            {"kind": "kicker", "text": "УРОВЕНЬ 04 / ПРОВЕРКА", "size": 22},
                            {"kind": "heading", "text": "Дай другу поиграть", "size": 56},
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
        width, height = compose.canvas_size("carousel")
        kicker = next(obj for obj in fabric["slides"][0]["objects"] if obj.get("id") == "s0-copy-0-kicker")
        self.assertGreaterEqual(kicker["left"], 0)
        self.assertGreaterEqual(kicker["top"], 0)
        self.assertLessEqual(kicker["left"] + kicker["width"], width)
        self.assertLessEqual(kicker["top"] + kicker["height"], height)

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
        self.assertGreaterEqual(heading["fontSize"], 72)
        bottom = max(obj["top"] + obj["height"] for obj in texts)
        self.assertGreater(bottom, 1080 * 0.42)
        self.assertGreater(heading["width"], 1920 * 0.7)

    def test_presentation_split_uses_full_height_photo(self) -> None:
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
        self.assertGreaterEqual(image["height"], 1080 * 0.7)
        self.assertGreater(heading["left"], image["left"] + image["width"])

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
        self.assertGreaterEqual(len(set(layouts)), 4)
        self.assertLessEqual(sum(layout in {"cards", "columns", "metrics"} for layout in layouts), 2)
        for left, right in zip(layouts, layouts[1:]):
            self.assertNotEqual(left, right)
            self.assertFalse(left in {"cards", "columns", "metrics"} and right in {"cards", "columns", "metrics"})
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
        self.assertLessEqual(card_slides, 2)

    def test_ad_is_a_poster_with_hero_and_offer(self) -> None:
        slide = compose.normalize_slide(
            {
                "layout": "cover",
                "groups": [
                    {"id": "media", "box": {"x": 0.08, "y": 0.4, "w": 0.84, "h": 0.4}, "items": [{"kind": "image", "src": "https://example.com/hero.png", "prompt": "badminton racket"}]},
                    {"id": "copy", "box": {"x": 0.08, "y": 0.08, "w": 0.84, "h": 0.28}, "items": [
                        {"kind": "kicker", "text": "WISH", "size": 18},
                        {"kind": "heading", "text": "Love for the Game", "size": 48},
                        {"kind": "cta", "text": "Play harder", "size": 22},
                    ]},
                ],
            },
            0,
            "ad",
        )
        fabric = compose.build_fabric(
            {
                "format": "ad",
                "palette": {"bg": "#1F4BFF", "text": "#F7FBFF", "secondary": "#D7EFFF", "accent": "#E9F056", "surface": "transparent"},
                "fonts": {"display": "Manrope", "body": "Manrope"},
                "brand": "WISH",
            },
            [slide],
        )
        objects = fabric["slides"][0]["objects"]
        image = next(obj for obj in objects if obj["type"] == "image")
        heading = next(obj for obj in objects if obj.get("text") == "Love for the Game")
        cta = next(obj for obj in objects if obj.get("text") == "Play harder")
        brand = next(obj for obj in objects if obj.get("infinityLayerRole") == "brand")
        self.assertEqual(heading["fontFamily"], "Unbounded")
        self.assertGreaterEqual(heading["fontSize"], 72)
        self.assertEqual(heading["textAlign"], "center")
        self.assertEqual(image["infinityFitMode"], "contain")
        self.assertGreaterEqual(image["width"], 1080 * 0.7)
        self.assertGreaterEqual(image["height"], 1080 * 0.4)
        self.assertGreaterEqual(image["top"], heading["top"] + heading["height"])
        self.assertGreaterEqual(cta["top"], image["top"] + image["height"])
        self.assertEqual(brand["text"], "WISH")
        self.assertFalse(any(obj.get("infinityLayerRole") == "page" for obj in objects))


if __name__ == "__main__":
    unittest.main()
