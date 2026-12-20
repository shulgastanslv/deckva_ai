import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

import engine
import orchestrator


class OrchestratorTests(unittest.TestCase):
    def test_empty_references_skip_vision(self):
        plan = orchestrator.orchestrate(
            topic="кофе",
            references=[],
            styles={"s_mood": {}},
            style_name=None,
            language="ru",
        )
        self.assertEqual(plan["rules"], [])
        self.assertIsNone(plan["style_name"])
        self.assertFalse(plan["vision"])
        self.assertEqual(plan["route"], "auto")

    def test_known_style_skips_vision_and_references(self):
        from unittest.mock import patch

        with patch.object(orchestrator, "analyze_references") as vision:
            plan = orchestrator.orchestrate(
                topic="кофе",
                references=["data:image/png;base64,aaaa"],
                styles={"s_faq": {}, "s_base": {}},
                style_name="s_faq",
                language="ru",
            )
        vision.assert_not_called()
        self.assertEqual(plan["route"], "catalog")
        self.assertEqual(plan["style_name"], "s_faq")
        self.assertFalse(plan["vision"])
        self.assertIsNone(plan["visual"])
        self.assertEqual(plan["rules"], [])

    def test_brief_rules_keep_style_without_screenshot_backgrounds(self):
        rules = orchestrator.brief_rules(
            {"visual": {"palette": {"bg": "#1B4D3E", "text": "#F4EFE6"}}}
        )
        joined = " ".join(rules)
        self.assertIn("backgrounds", joined.lower())
        self.assertIn("#1B4D3E", joined)
        self.assertNotIn("screenshot as background", joined.lower())

    def test_unknown_style_uses_vision_palette_without_copying_slides(self):
        from unittest.mock import patch
        from PIL import Image, ImageDraw
        import base64
        import io

        image = Image.new("RGB", (120, 160), "#1B4D3E")
        draw = ImageDraw.Draw(image)
        draw.rectangle((16, 24, 104, 52), fill="#F4EFE6")
        draw.rectangle((16, 120, 48, 140), fill="#E07A3D")
        buf = io.BytesIO()
        image.save(buf, "PNG")
        encoded = base64.b64encode(buf.getvalue()).decode("ascii")
        vision = {
            "match": "custom",
            "style": None,
            "photo_kind": "aesthetic",
            "photo_queries": ["linen wardrobe"],
            "brief": "Large photo on top, short heading below.",
            "visual": {
                "palette": {
                    "bg": "#1B4D3E",
                    "text": "#F4EFE6",
                    "accent": "#E07A3D",
                },
                "fonts": {"display": "Manrope", "body": "Manrope"},
            },
        }
        with patch.object(orchestrator, "analyze_references", return_value=vision) as called:
            plan = orchestrator.orchestrate(
                topic="гардероб",
                references=[f"data:image/png;base64,{encoded}"],
                styles={"s_aesthetic": {}, "s_base": {}, "s_mood": {}},
                style_name=None,
                language="ru",
            )
        called.assert_called_once()
        self.assertTrue(plan["vision"])
        self.assertEqual(plan["route"], "vision")
        self.assertTrue(plan["custom"])
        self.assertEqual(plan["style_name"], "s_base")
        self.assertEqual(plan["visual"]["palette"]["bg"], "#1B4D3E")
        self.assertTrue(any("backgrounds" in rule for rule in plan["rules"]))
        self.assertEqual(plan["analysis"]["photo_queries"], ["linen wardrobe"])

    def test_palette_keeps_exact_slide_colors(self):
        from PIL import Image, ImageDraw

        image = Image.new("RGB", (120, 160), "#1B4D3E")
        draw = ImageDraw.Draw(image)
        draw.rectangle((16, 24, 104, 52), fill="#F4EFE6")
        draw.rectangle((16, 120, 48, 140), fill="#E07A3D")
        palette = orchestrator.palette_from_pil([image])
        self.assertEqual(palette["bg"], "#1B4D3E")
        locked = orchestrator.lock_palette(
            {"bg": "#1C4E3F", "text": "#F3EEE5", "accent": "#DF793C"},
            palette,
        )
        self.assertEqual(locked["bg"], "#1B4D3E")
        self.assertEqual(locked["text"], "#F4EFE6")
        self.assertEqual(locked["accent"], "#E07A3D")

    def test_lighter_revision_changes_palette_each_time(self):
        visual = {"palette": {"bg": "#C8B8A4", "text": "#1A1A1A", "accent": "#C45C26", "surface": "#E7D7C1"}}
        first, _ = engine.apply_revisions(visual, ["refine=Сделать светлее", "revise=aaa"])
        second, _ = engine.apply_revisions(visual, ["refine=Сделать светлее", "revise=bbb"])
        self.assertNotEqual(first["palette"]["bg"], visual["palette"]["bg"])
        self.assertNotEqual(first["palette"]["bg"], second["palette"]["bg"])

    def test_color_revision_changes_accent(self):
        visual = {"palette": {"bg": "#F7F5F0", "text": "#171717", "accent": "#D9652B", "surface": "#EFEBE3"}}
        changed, rules = engine.apply_revisions(visual, ["refine=поменяй цвет", "revise=c1"])
        self.assertNotEqual(changed["palette"]["accent"], visual["palette"]["accent"])
        self.assertTrue(any("поменяй цвет" in rule for rule in rules))

    def test_object_selection_keeps_palette_for_copy_edits(self):
        visual = {"palette": {"bg": "#F7F5F0", "text": "#171717", "accent": "#D9652B", "surface": "#EFEBE3"}}
        changed, rules = engine.apply_revisions(
            visual,
            ["refine=сделай короче", "revise=c2"],
            "scope=objects. Change only the selected objects.",
        )
        self.assertEqual(changed["palette"]["bg"], visual["palette"]["bg"])
        self.assertTrue(any("selected objects" in rule for rule in rules))
        self.assertEqual(
            engine.selection_rules("scope=objects. heading"),
            [
                "scope=objects. heading",
                "Change only what the selection lists. Keep every other object, slide, and unselected copy unchanged.",
            ],
        )
        self.assertTrue(
            engine.selection_skips_photos(
                "scope=objects. object 1: role=heading",
                ["refine=сделай короче"],
            )
        )
        self.assertFalse(
            engine.selection_skips_photos(
                "scope=objects. object 1: role=image",
                ["refine=замени фото"],
            )
        )
        self.assertFalse(engine.selection_skips_photos("scope=slides. Edit only these 1 selected slide(s)."))


if __name__ == "__main__":
    unittest.main()
