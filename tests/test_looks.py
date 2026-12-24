from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(ROOT))

import engine
import theory


class StyleCatalogTests(unittest.TestCase):
    def test_styles_are_carousel_formats_only(self) -> None:
        styles = engine.discover_styles()
        self.assertTrue(styles)
        self.assertTrue(all(name.startswith(("s_", "g_")) for name in styles))
        self.assertFalse(any(name.startswith(("p_", "c_")) for name in styles))
        self.assertIn("s_base", styles)
        self.assertTrue(styles["s_base"]["html"])

    def test_theory_has_public_sources(self) -> None:
        catalog = theory.catalog()
        self.assertGreaterEqual(catalog["count"], 20)
        self.assertLessEqual(catalog["count"], 30)
        self.assertTrue(all(item.get("url") for item in catalog["sources"]))
        notes = theory.notes_for("presentation")
        self.assertIn("One idea", notes)


if __name__ == "__main__":
    unittest.main()
