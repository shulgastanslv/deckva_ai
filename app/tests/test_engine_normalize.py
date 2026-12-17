# -*- coding: utf-8 -*-
from __future__ import annotations

import unittest

import engine


class NormalizeTests(unittest.TestCase):
    def test_font_dict_and_floors(self) -> None:
        data = {
            "meta": {
                "title": "t",
                "category": "c",
                "brand": "@x",
                "theme": "th",
                "palette": {
                    "bg": "#000000",
                    "text": "#ffffff",
                    "secondary": "#aaaaaa",
                    "accent": "#ff0000",
                    "surface": "#111111",
                },
                "fonts": {
                    "display": {"family": "Outfit", "weight": 700},
                    "body": "Libre Baskerville",
                },
                "sizes": {"heading": 40, "about": 20, "meta": 12, "arrow": 10},
                "arrow": "→",
            },
            "slides": [
                {"mode": "B", "heading": "h", "about": "a", "imagePrompt": "nope"},
                {"mode": "A", "heading": "h2", "about": "a2"},
            ],
        }
        out = engine.normalize(data)
        self.assertEqual(out["meta"]["fonts"]["display"], "Onest")
        self.assertEqual(out["meta"]["fonts"]["body"], "Literata")
        self.assertGreaterEqual(out["meta"]["sizes"]["heading"], 56)
        self.assertGreaterEqual(out["meta"]["sizes"]["about"], 32)
        self.assertNotIn("imagePrompt", out["slides"][0])
        self.assertTrue(out["slides"][1]["imagePrompt"])
        self.assertIn("fontUrls", out["meta"])
        self.assertEqual(engine.validate(out), [])


if __name__ == "__main__":
    unittest.main()
