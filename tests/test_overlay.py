from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(ROOT))

import overlay


class OverlayTests(unittest.TestCase):
    def test_html_keeps_copy_outside_the_image(self) -> None:
        page = overlay.frame_html(
            "ad",
            "Скидка <сегодня>",
            "Только до вечера",
            "https://example.com/bg.png",
            1080,
            1080,
        )
        self.assertIn("https://example.com/bg.png", page)
        self.assertIn("Скидка &lt;сегодня&gt;", page)
        self.assertIn("<h1>", page)
        self.assertNotIn("Скидка <сегодня>", page)

    def test_compose_builds_fabric_text_layers(self) -> None:
        composed = overlay.compose(
            "presentation",
            [{"text": "Первый слайд", "about": "Одна мысль", "url": "https://example.com/slide.png", "prompt": "photo"}],
            title="Кофе",
            language="ru",
        )
        objects = composed["fabric"]["slides"][0]["objects"]
        texts = [item.get("text") for item in objects if item.get("type") == "textbox"]
        self.assertIn("Первый слайд", texts)
        self.assertEqual(composed["slides"][0]["imageUrl"], "https://example.com/slide.png")
        self.assertTrue(composed["frames"][0]["html"].startswith("<!doctype html>"))


if __name__ == "__main__":
    unittest.main()
