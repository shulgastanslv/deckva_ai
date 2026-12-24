from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(ROOT))

import palettes


class PaletteCatalogTests(unittest.TestCase):
    def test_catalog_has_fifty_unique_pinterest_palettes(self) -> None:
        items = palettes.catalog()
        self.assertEqual(len(items), 50)
        self.assertEqual(len({item["id"] for item in items}), 50)
        for item in items:
            self.assertEqual(item["surface"], "transparent")
            for key in ("bg", "text", "secondary", "accent"):
                self.assertRegex(item[key], r"^#[0-9A-Fa-f]{6}$")

    def test_pick_returns_catalog_palette(self) -> None:
        chosen = palettes.pick()
        self.assertIn(chosen["id"], {item["id"] for item in palettes.catalog()})
        self.assertEqual(chosen["surface"], "transparent")

    def test_pick_family_stays_in_family(self) -> None:
        chosen = palettes.pick("purple")
        source = next(item for item in palettes.PALETTES if item["id"] == chosen["id"])
        self.assertIn("purple", source["tags"])


if __name__ == "__main__":
    unittest.main()
