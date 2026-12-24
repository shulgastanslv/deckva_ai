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

    def test_ad_is_a_marketplace_card(self) -> None:
        composed = overlay.compose(
            "ad",
            [{
                "text": "Ароматическая свеча",
                "about": "Лесной аромат",
                "url": "https://example.com/candle.png",
                "design": {
                    "kicker": "VEDARI",
                    "price": "1 290 ₽",
                    "oldPrice": "1 990 ₽",
                    "discount": "-35%",
                    "rating": "4,8",
                    "reviews": "126 оценок",
                },
            }],
            title="Свеча",
            language="ru",
            rng=random.Random(1),
        )
        page = composed["frames"][0]["html"]
        objects = composed["fabric"]["slides"][0]["objects"]
        image = next(item for item in objects if item.get("id") == "image")
        heading = next(item for item in objects if item.get("id") == "heading")
        self.assertIn("class=\"card\"", page)
        self.assertIn("VEDARI", page)
        self.assertIn("1 290 ₽", page)
        self.assertIn("-35%", page)
        self.assertNotIn("scrim", page)
        self.assertGreaterEqual(heading["top"], image["top"] + image["height"])
        self.assertEqual(composed["fabric"]["slides"][0]["height"], 1350)
        self.assertEqual(composed["meta"]["render"], "card")
        self.assertEqual(composed["meta"]["palette"]["accent"], "#CB11AB")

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
