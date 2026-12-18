import unittest

import brand


class BrandApplyTests(unittest.TestCase):
    def test_normalize_and_apply(self):
        content = {
            "meta": {
                "title": "T",
                "category": "c",
                "brand": "",
                "theme": "t",
                "palette": {
                    "bg": "#FFFFFF",
                    "text": "#000000",
                    "secondary": "#333333",
                    "accent": "#FF0000",
                    "surface": "#EEEEEE",
                },
                "fonts": {"display": "Inter", "body": "Inter"},
                "sizes": {"heading": 64, "about": 36, "meta": 24, "arrow": 36},
                "arrow": "→",
            },
            "slides": [
                {"mode": "B", "heading": "Hi", "about": "About"},
            ],
        }
        updated, fabric = brand.apply_and_build_fabric(
            content,
            {
                "name": "My brand",
                "colors": {
                    "bg": "#0049ff",
                    "text": "#0B1220",
                    "accent": "#2F5BFF",
                    "surface": "#FFFFFF",
                },
                "fonts": {"display": "Manrope", "body": "Manrope"},
            },
        )
        meta = updated["meta"]
        self.assertEqual(meta["palette"]["bg"], "#0049FF")
        self.assertEqual(meta["fonts"]["display"], "Manrope")
        self.assertEqual(meta["brand"], "My brand")
        self.assertTrue(meta["showBrand"])
        self.assertNotIn("colors bg", str(meta["brand"]).lower())
        self.assertIn("slides", fabric)
        self.assertEqual(fabric["slides"][0]["background"], "#0049FF")

    def test_clean_strips_dump(self):
        import engine

        self.assertEqual(
            engine._clean_brand_handle(
                "My brand — colors bg #0049ff, text #0B1220 — fonts display Manrope"
            ),
            "My brand",
        )
        self.assertIsNone(
            engine._clean_brand_handle(
                "colors bg #0049ff — fonts display Manrope"
            )
        )
        self.assertEqual(engine._clean_brand_handle("@deckva"), "@deckva")


if __name__ == "__main__":
    unittest.main()
