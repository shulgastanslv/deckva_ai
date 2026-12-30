from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(ROOT))

import compose
import config
import fonts


class FontLanguageTests(unittest.TestCase):
    def test_cyrillic_rejects_latin_only_fonts(self) -> None:
        self.assertFalse(fonts.supports("Fraunces", "ru"))
        self.assertFalse(fonts.supports("DM Sans", "uk"))
        pair = fonts.fit("ru", {"display": "Fraunces", "body": "Outfit"})
        self.assertEqual(pair, {"display": "Playfair Display", "body": "Manrope"})

    def test_latin_keeps_editorial_pair(self) -> None:
        pair = fonts.fit("en", {"display": "Fraunces", "body": "DM Sans"})
        self.assertEqual(pair, {"display": "Fraunces", "body": "DM Sans"})

    def test_japanese_uses_noto_pair(self) -> None:
        pair = fonts.fit("ja", {"display": "Playfair Display", "body": "Manrope"})
        self.assertEqual(pair, {"display": "Noto Serif JP", "body": "Noto Sans JP"})
        self.assertIn("japanese", config.google_font_url(pair["display"]))

    def test_choose_fits_model_answer_to_language(self) -> None:
        with patch("fonts.llm.chat_json", return_value={"display": "Unbounded", "body": "Onest"}) as chat:
            pair = fonts.choose(language="ru", current={"display": "Manrope", "body": "Manrope"}, topic="кофе")
        self.assertEqual(chat.call_args.kwargs["title"], "font-language")
        self.assertEqual(pair, {"display": "Unbounded", "body": "Onest"})

    def test_choose_falls_back_when_model_fails(self) -> None:
        with patch("fonts.llm.chat_json", side_effect=RuntimeError("offline")):
            pair = fonts.choose(language="ru", current={"display": "Fraunces", "body": "Manrope"})
        self.assertEqual(pair["display"], "Playfair Display")
        self.assertEqual(pair["body"], "Manrope")

    def test_union_covers_compose_catalog(self) -> None:
        self.assertTrue(set(fonts.union()).issubset(set(compose.FONTS)))
        self.assertIn("Noto Sans Arabic", fonts.allowed("ar"))


if __name__ == "__main__":
    unittest.main()
