from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(ROOT))

import palettes


def _luma(value: str) -> float:
    raw = value.lstrip("#")
    r, g, b = int(raw[0:2], 16), int(raw[2:4], 16), int(raw[4:6], 16)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


class PaletteCatalogTests(unittest.TestCase):
    def test_catalog_has_fifty_unique_designer_palettes(self) -> None:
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

    def test_palettes_keep_authored_designer_colors(self) -> None:
        source = next(item for item in palettes.PALETTES if item["id"] == "wasabi-plum")
        chosen = palettes.colors(source)
        self.assertEqual(chosen["bg"], "#E9F056")
        self.assertEqual(chosen["text"], "#351E28")
        self.assertEqual(chosen["accent"], "#351E28")

    def test_picked_colors_are_high_contrast(self) -> None:
        for item in palettes.catalog():
            self.assertGreaterEqual(abs(_luma(item["text"]) - _luma(item["bg"])), 90)
            self.assertGreaterEqual(abs(_luma(item["accent"]) - _luma(item["bg"])), 70)
            self.assertNotEqual(item["accent"], item["bg"])

    def test_most_palettes_use_a_color_field(self) -> None:
        fields = [item for item in palettes.catalog() if _luma(item["bg"]) < 230]
        self.assertGreaterEqual(len(fields), 40)

    def test_pick_family_stays_in_family(self) -> None:
        chosen = palettes.pick("purple")
        source = next(item for item in palettes.PALETTES if item["id"] == chosen["id"])
        self.assertIn("purple", source["tags"])

    def test_ad_palette_uses_a_color_field(self) -> None:
        chosen = palettes.pick_ad()
        self.assertGreaterEqual(_luma(chosen["bg"]), 28)
        self.assertLessEqual(_luma(chosen["bg"]), 210)
        self.assertNotIn(chosen["id"], {"swiss-white", "gallery-cobalt", "glacier-cobalt"})


if __name__ == "__main__":
    unittest.main()
