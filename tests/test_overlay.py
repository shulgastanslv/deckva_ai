from __future__ import annotations

import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(ROOT))

import overlay


class OverlayTests(unittest.TestCase):
    def test_html_keeps_copy_outside_the_image(self) -> None:
        design = overlay.normalize_design(
            {"textX": 0.1, "textY": 0.7, "textW": 0.7, "headingSize": 56, "aboutSize": 28},
            "ru",
            random.Random(1),
        )
        page = overlay.frame_html("Скидка <сегодня>", "Только до вечера", "https://example.com/bg.png", 1080, 1080, design)
        self.assertIn("https://example.com/bg.png", page)
        self.assertIn("Скидка &lt;сегодня&gt;", page)
        self.assertIn("<h1>", page)
        self.assertIn("gap: 8px", page)
        self.assertNotIn("Скидка <сегодня>", page)

    def test_compose_uses_the_generated_design(self) -> None:
        composed = overlay.compose(
            "presentation",
            [{
                "text": "Первый слайд",
                "about": "Одна мысль",
                "url": "https://example.com/slide.png",
                "prompt": "photo",
                "design": {
                    "palette": {"bg": "#102018", "text": "#F4F7F2", "secondary": "#C9D5CC", "accent": "#E8B86D", "surface": "#1C2C24"},
                    "displayFont": "Literata",
                    "bodyFont": "Manrope",
                    "textX": 0.52,
                    "textY": 0.28,
                    "textW": 0.4,
                    "image": {"x": 0, "y": 0, "w": 0.46, "h": 1},
                    "panel": {"show": True, "x": 0.48, "y": 0, "w": 0.52, "h": 1, "opacity": 0.9},
                    "scrim": 0,
                    "accentBar": True,
                    "headingSize": 48,
                    "aboutSize": 24,
                },
            }],
            title="Кофе",
            language="ru",
            rng=random.Random(1),
        )
        objects = composed["fabric"]["slides"][0]["objects"]
        heading = next(item for item in objects if item.get("id") == "heading")
        about = next(item for item in objects if item.get("id") == "about")
        self.assertEqual(heading["fontFamily"], "Literata")
        self.assertEqual(heading["fill"], "#F4F7F2")
        self.assertGreater(heading["left"], 900)
        self.assertLessEqual(about["top"] - (heading["top"] + heading["height"]), 16)
        self.assertIn("Literata", composed["frames"][0]["html"])
        self.assertEqual(len(overlay.RU_FONTS), 10)
        self.assertEqual(len(overlay.EN_FONTS), 10)

    def test_unknown_font_falls_back_to_the_language_list(self) -> None:
        design = overlay.normalize_design({"displayFont": "Comic Sans", "bodyFont": "Papyrus"}, "en", random.Random(2))
        self.assertIn(design["fonts"]["display"], overlay.EN_FONTS)
        self.assertIn(design["fonts"]["body"], overlay.EN_FONTS)

    def test_ad_without_copy_is_the_image_alone(self) -> None:
        composed = overlay.compose(
            "ad",
            [{"text": "", "about": "", "url": "https://example.com/ad.png", "design": {"mode": "visual"}}],
            title="Свеча",
            language="ru",
            rng=random.Random(1),
        )
        page = composed["frames"][0]["html"]
        self.assertIn("https://example.com/ad.png", page)
        self.assertNotIn("<h1>", page)
        self.assertNotIn("scrim", page)
        ids = [item.get("id") for item in composed["fabric"]["slides"][0]["objects"]]
        self.assertEqual(ids, ["bg", "image"])
        self.assertEqual(composed["meta"]["render"], "image")

    def test_ad_with_copy_is_a_poster_beside_the_picture(self) -> None:
        composed = overlay.compose(
            "ad",
            [{
                "text": "Экономьте\n37%\nна рекламе",
                "about": "Подключите кабинет",
                "url": "https://example.com/person.png",
                "design": {
                    "mode": "poster",
                    "kicker": "click.ru",
                    "cta": "Подключиться",
                    "accentLine": 1,
                    "textX": 0.06,
                    "textY": 0.08,
                    "textW": 0.48,
                    "image": {"x": 0, "y": 0, "w": 1, "h": 1},
                    "headingSize": 108,
                    "palette": {"bg": "#E31C3D", "text": "#FFFFFF", "secondary": "#FFE4E8", "accent": "#FFFFFF", "surface": "#C41432"},
                    "displayFont": "Unbounded",
                    "bodyFont": "Manrope",
                },
            }],
            title="Реклама",
            language="ru",
            rng=random.Random(3),
        )
        page = composed["frames"][0]["html"]
        objects = composed["fabric"]["slides"][0]["objects"]
        image = next(item for item in objects if item.get("id") == "image")
        heading = next(item for item in objects if item.get("id") == "heading")
        self.assertIn("click.ru", page)
        self.assertIn("37%", page)
        self.assertIn("Подключиться", page)
        self.assertIn("white-space: nowrap", page)
        self.assertRegex(page, r"font: 800 \d+px")
        self.assertNotIn("scrim", page)
        self.assertLessEqual(heading["fontSize"], 108)
        self.assertGreaterEqual(heading["fontSize"], 72)
        overlaps = (
            image["left"] < heading["left"] + heading["width"]
            and image["left"] + image["width"] > heading["left"]
            and image["top"] < heading["top"] + heading["height"]
            and image["top"] + image["height"] > heading["top"]
        )
        self.assertFalse(overlaps)
        self.assertEqual(composed["meta"]["render"], "poster")

    def test_presentation_type_is_big(self) -> None:
        design = overlay.normalize_design({"headingSize": 48, "aboutSize": 18}, "ru", random.Random(1), "presentation")
        self.assertGreaterEqual(design["headingSize"], 96)
        self.assertGreaterEqual(design["aboutSize"], 28)
        composed = overlay.compose(
            "presentation",
            [{"text": "Большая мысль", "about": "Одна строка", "url": "https://example.com/slide.png", "design": {"headingSize": 128}}],
            title="Слайд",
            language="ru",
            rng=random.Random(1),
        )
        heading = next(item for item in composed["fabric"]["slides"][0]["objects"] if item.get("id") == "heading")
        self.assertGreaterEqual(heading["fontSize"], 96)
        self.assertIn("Большая мысль", composed["frames"][0]["html"])
        self.assertIn("128px", composed["frames"][0]["html"])


if __name__ == "__main__":
    unittest.main()
