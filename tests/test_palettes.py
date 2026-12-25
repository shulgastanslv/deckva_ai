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
    def test_catalog_has_unique_bright_palettes(self) -> None:
        items = palettes.catalog()
        self.assertGreaterEqual(len(items), 20)
        self.assertEqual(len(items), len(palettes.PALETTES))
        self.assertEqual(len({item["id"] for item in items}), len(items))
        for item in items:
            self.assertEqual(item["surface"], "transparent")
            for key in ("bg", "text", "secondary", "accent"):
                self.assertRegex(item[key], r"^#[0-9A-Fa-f]{6}$")

    def test_pick_returns_catalog_palette(self) -> None:
        chosen = palettes.pick()
        self.assertIn(chosen["id"], {item["id"] for item in palettes.catalog()})
        self.assertEqual(chosen["surface"], "transparent")

    def test_palettes_keep_authored_designer_colors(self) -> None:
        source = next(item for item in palettes.PALETTES if item["id"] == "wasabi-persimmon")
        chosen = palettes.colors(source)
        self.assertEqual(chosen["bg"], "#E9F056")
        self.assertEqual(chosen["text"], "#1C1408")
        self.assertEqual(chosen["accent"], "#FF5C34")

    def test_catalog_has_no_burgundy_green_or_dark_blue(self) -> None:
        for item in palettes.PALETTES:
            self.assertTrue(palettes.allowed(item), item["id"])
        self.assertTrue(palettes.banned("#351E28"))
        self.assertTrue(palettes.banned("#3D6B3A"))
        self.assertTrue(palettes.banned("#0E1A33"))
        self.assertFalse(palettes.banned("#1F4BFF"))
        self.assertFalse(palettes.banned("#FF5C34"))

    def test_reference_palette_is_used_when_it_is_bright(self) -> None:
        chosen = palettes.from_reference({"bg": "#FF4FA3", "text": "#FFF4F8", "secondary": "#FFD0E4", "accent": "#FFE14A"})
        self.assertIsNotNone(chosen)
        self.assertEqual(chosen["bg"], "#FF4FA3")
        self.assertEqual(chosen["accent"], "#FFE14A")

    def test_green_reference_falls_back_to_a_bright_palette(self) -> None:
        chosen = palettes.from_reference({"bg": "#3D6B3A", "text": "#F4F7EE", "secondary": "#D5E2C8", "accent": "#E9F056"})
        self.assertIsNotNone(chosen)
        self.assertNotEqual(chosen["bg"], "#3D6B3A")
        self.assertTrue(palettes.allowed(chosen))

    def test_picked_colors_are_high_contrast(self) -> None:
        for item in palettes.catalog():
            self.assertGreaterEqual(abs(_luma(item["text"]) - _luma(item["bg"])), 90)
            self.assertGreaterEqual(abs(_luma(item["accent"]) - _luma(item["bg"])), 70)
            self.assertNotEqual(item["accent"], item["bg"])

    def test_most_palettes_use_a_color_field(self) -> None:
        fields = [item for item in palettes.catalog() if _luma(item["bg"]) < 230]
        self.assertGreaterEqual(len(fields), 16)

    def test_pick_family_stays_in_family(self) -> None:
        chosen = palettes.pick("purple")
        source = next(item for item in palettes.PALETTES if item["id"] == chosen["id"])
        self.assertIn("purple", source["tags"])

    def test_pick_cycles_through_the_catalog_before_repeating(self) -> None:
        palettes._BAGS.clear()
        chosen = [palettes.pick()["id"] for _ in range(len(palettes.PALETTES))]
        self.assertEqual(len(set(chosen)), len(palettes.PALETTES))


if __name__ == "__main__":
    unittest.main()
