from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(ROOT))

import engine
import looks
import theory


class LooksTests(unittest.TestCase):
    def test_fifteen_presentation_and_creative_styles(self) -> None:
        looks.ensure()
        self.assertEqual(len(looks.PRESENTATIONS), 15)
        self.assertEqual(len(looks.CREATIVES), 15)
        styles = engine.discover_styles()
        for style_id in looks.ids("presentation") + looks.ids("creative"):
            self.assertIn(style_id, styles)
            paths = styles[style_id]
            self.assertTrue(paths["html"].exists())
            self.assertTrue(paths["css"].exists())
            self.assertTrue(paths["js"].exists())
            self.assertTrue(paths["md"].exists())
            self.assertTrue(paths["sample"].exists())

    def test_choose_pitch_and_sale(self) -> None:
        self.assertEqual(looks.choose("presentation", "сделай питч для инвесторов")["id"], "p_pitch")
        self.assertEqual(looks.choose("creative", "креатив со скидкой на выходные")["id"], "c_sale")

    def test_theory_has_public_sources(self) -> None:
        catalog = theory.catalog()
        self.assertGreaterEqual(catalog["count"], 20)
        self.assertLessEqual(catalog["count"], 30)
        self.assertTrue(all(item.get("url") for item in catalog["sources"]))
        notes = theory.notes_for("presentation")
        self.assertIn("One idea", notes)


if __name__ == "__main__":
    unittest.main()
