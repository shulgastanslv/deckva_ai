from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(ROOT))

import compose
import orchestrator
import palettes
import styles


class StyleCatalogTests(unittest.TestCase):
    def test_catalog_has_many_unique_looks(self) -> None:
        ids = [item["id"] for item in styles.STYLES]
        self.assertGreaterEqual(len(ids), 24)
        self.assertEqual(len(ids), len(set(ids)))
        for needed in ("collage", "aesthetic", "brutalism", "minimalism"):
            self.assertIn(needed, ids)

    def test_model_choice_wins_for_carousel(self) -> None:
        chosen = styles.choose("brutalism", "carousel", "s_base")
        self.assertEqual(chosen["id"], "brutalism")
        self.assertEqual(chosen["fonts"]["display"], "Montserrat")

    def test_unknown_style_falls_back_to_catalog(self) -> None:
        chosen = styles.choose("not-a-style", "presentation")
        self.assertIn(chosen["id"], {item["id"] for item in styles.for_format("presentation")})

    def test_styles_use_only_cyrillic_fonts(self) -> None:
        allowed = set(compose.FONTS)
        self.assertNotIn("DM Sans", allowed)
        self.assertNotIn("Fraunces", allowed)
        self.assertNotIn("Unbounded", allowed)
        self.assertNotIn("Playfair Display", allowed)
        self.assertNotIn("Cormorant Garamond", allowed)
        for item in styles.STYLES:
            self.assertIn(item["fonts"]["display"], allowed)
            self.assertIn(item["fonts"]["body"], allowed)


class StyleApplyTests(unittest.TestCase):
    def test_plan_design_keeps_model_style(self) -> None:
        raw = {
            "title": "Кофе",
            "style": "minimalism",
            "direction": "quiet",
            "fonts": {"display": "Manrope", "body": "Manrope"},
            "slides": [{"layout": "cover", "groups": [{"id": "copy", "items": [{"kind": "heading", "text": "Кофе"}]}]}],
        }
        with patch("orchestrator.llm.chat_json", return_value=raw):
            design = orchestrator.plan_design(
                topic="Сделай карусель про кофе",
                answers=[],
                assets=[],
                language="ru",
                fmt="carousel",
                slides_count=1,
                style_name=None,
                brand=None,
            )
        self.assertEqual(design["style"], "minimalism")
        self.assertEqual(design["fonts"]["display"], "Manrope")

    def test_presentation_uses_one_free_palette_and_keeps_planned_crop(self) -> None:
        raw = {
            "title": "Кофе",
            "style": "aesthetic",
            "direction": "quiet",
            "fonts": {"display": "PT Serif", "body": "Manrope"},
            "slides": [
                {"layout": "cover", "groups": [{"id": "copy", "items": [{"kind": "heading", "text": "Кофе"}]}]},
                {"layout": "fullbleed", "groups": [{"id": "copy", "items": [{"kind": "heading", "text": "Зерно"}]}]},
                {"layout": "close", "groups": [{"id": "copy", "items": [{"kind": "heading", "text": "Итог"}]}]},
            ],
        }
        palette = {"id": "cool-blue-ink", "bg": "#D7EFFF", "text": "#102033", "secondary": "#34506A", "accent": "#1B4F8A", "surface": "transparent"}
        with patch("orchestrator.llm.chat_json", return_value=raw), patch("orchestrator.palettes.pick", return_value=palette) as pick:
            design = orchestrator.plan_design(
                topic="Сделай презентацию про кофе",
                answers=[],
                assets=[],
                language="ru",
                fmt="presentation",
                slides_count=3,
                style_name=None,
                brand=None,
            )
        pick.assert_called_once_with()
        self.assertEqual(design["palette"]["bg"], "#D7EFFF")
        self.assertIn(design["layer_direction"], {"photo-left", "photo-right", "stack", "bleed"})
        self.assertEqual(design["slides"][1]["layout"], "fullbleed")

    def test_requested_style_is_read_from_the_brief(self) -> None:
        self.assertEqual(styles.requested("Хочу презентацию в стиле брутализм", None, [], "presentation"), "brutalism")
        self.assertEqual(styles.requested("Сделай презентацию про кофе", "swiss", [], "presentation"), "swiss")
        self.assertEqual(styles.requested("Сделай презентацию про кофе", None, [], "presentation"), "")

    def test_reference_fonts_win_over_catalog_pair(self) -> None:
        raw = {
            "title": "Кофе",
            "style": "minimalism",
            "fonts": {"display": "Montserrat", "body": "Inter"},
            "slides": [{"layout": "fullbleed", "groups": [{"id": "copy", "items": [{"kind": "heading", "text": "Кофе"}]}]}],
        }
        with patch("orchestrator.llm.chat_json", return_value=raw):
            design = orchestrator.plan_design(
                topic="Сделай карусель про кофе",
                answers=[],
                assets=[],
                language="ru",
                fmt="carousel",
                slides_count=1,
                style_name=None,
                brand=None,
                references=["https://images.are.na/ref.jpg"],
                style_notes="huge type over a full photo",
                reference_palette={"bg": "#FF4FA3", "text": "#FFF4F8", "secondary": "#FFD0E4", "accent": "#FFE14A"},
            )
        self.assertEqual(design["fonts"]["display"], "Montserrat")
        self.assertEqual(design["slides"][0]["layout"], "fullbleed")
        self.assertIn(design["palette"]["bg"], {item["bg"] for item in palettes.catalog()})
        self.assertNotEqual(design["palette"]["bg"], "#FF4FA3")

    def test_carousel_picks_palette_like_presentation(self) -> None:
        raw = {
            "title": "Кролик",
            "style": "aesthetic",
            "slides": [{"layout": "cover", "groups": [{"id": "copy", "items": [{"kind": "heading", "text": "Кролик"}]}]}],
        }
        palette = {"id": "cool-blue-ink", "bg": "#D7EFFF", "text": "#102033", "secondary": "#34506A", "accent": "#1B4F8A", "surface": "transparent"}
        with patch("orchestrator.llm.chat_json", return_value=raw), patch("orchestrator.palettes.pick", return_value=palette) as pick:
            design = orchestrator.plan_design(
                topic="Сделай карусель про кролика",
                answers=[],
                assets=[],
                language="ru",
                fmt="carousel",
                slides_count=1,
                style_name=None,
                brand=None,
            )
        pick.assert_called_once_with()
        self.assertEqual(design["palette"]["bg"], "#D7EFFF")

    def test_brutalism_forces_unbounded_and_stays_on_canvas(self) -> None:
        slide = compose.normalize_slide(
            {
                "layout": "cover",
                "groups": [
                    {"id": "media", "box": {"x": 0.08, "y": 0.55, "w": 0.84, "h": 0.32}, "items": [{"kind": "image", "src": "https://example.com/photo.png", "prompt": "coffee"}]},
                    {"id": "copy", "box": {"x": 0.08, "y": 0.12, "w": 0.84, "h": 0.36}, "items": [{"kind": "kicker", "text": "ритуал", "size": 20}, {"kind": "heading", "text": "Кофе дома", "size": 56}, {"kind": "body", "text": "Свари чашку без спешки.", "size": 28}]},
                ],
            },
            0,
            "carousel",
        )
        fabric = compose.build_fabric(
            {
                "format": "carousel",
                "style": "brutalism",
                "palette": {"bg": "#F4F1EA", "text": "#171717", "secondary": "#6B6560", "accent": "#C4531A"},
                "fonts": {"display": "Manrope", "body": "Manrope"},
            },
            [slide],
        )
        heading = next(obj for obj in fabric["slides"][0]["objects"] if obj.get("text") == "Кофе дома")
        body = next(obj for obj in fabric["slides"][0]["objects"] if obj.get("infinityLayerRole") == "body")
        self.assertEqual(heading["fontFamily"], "Montserrat")
        self.assertFalse(any(obj.get("infinityLayerRole") == "kicker" for obj in fabric["slides"][0]["objects"]))
        self.assertGreaterEqual(body["fontSize"], 36)
        self.assertEqual(body["fontWeight"], "normal")
        width, height = compose.canvas_size("carousel")
        self.assertGreaterEqual(heading["left"], 0)
        self.assertLessEqual(heading["left"] + heading["width"], width)
        self.assertLessEqual(heading["top"] + heading["height"], height)

    def test_collage_keeps_two_overlapping_photos(self) -> None:
        slide = compose.normalize_slide(
            {
                "layout": "split",
                "groups": [
                    {"id": "media", "box": {"x": 0.08, "y": 0.1, "w": 0.7, "h": 0.4}, "items": [{"kind": "image", "src": "https://example.com/a.png", "prompt": "rabbit"}]},
                    {"id": "media-2", "box": {"x": 0.48, "y": 0.28, "w": 0.44, "h": 0.34}, "items": [{"kind": "image", "src": "https://example.com/b.png", "prompt": "fence"}]},
                    {"id": "copy", "box": {"x": 0.08, "y": 0.64, "w": 0.84, "h": 0.26}, "items": [{"kind": "heading", "text": "Прыжок", "size": 56}]},
                ],
            },
            0,
            "carousel",
        )
        fabric = compose.build_fabric(
            {
                "format": "carousel",
                "style": "collage",
                "palette": {"bg": "#F4F1EA", "text": "#171717", "secondary": "#6B6560", "accent": "#C4531A"},
                "fonts": {"display": "Manrope", "body": "Manrope"},
            },
            [slide],
        )
        images = [obj for obj in fabric["slides"][0]["objects"] if obj["type"] == "image"]
        self.assertEqual(len(images), 2)
        heading = next(obj for obj in fabric["slides"][0]["objects"] if obj.get("text") == "Прыжок")
        self.assertEqual(heading["fontFamily"], "PT Serif")
        for image in images:
            overlap = not (
                image["left"] + image["width"] <= heading["left"]
                or heading["left"] + heading["width"] <= image["left"]
                or image["top"] + image["height"] <= heading["top"]
                or heading["top"] + heading["height"] <= image["top"]
            )
            self.assertFalse(overlap)


if __name__ == "__main__":
    unittest.main()
