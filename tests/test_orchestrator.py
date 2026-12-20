import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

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

    def test_brief_rules_keep_style_without_screenshot_backgrounds(self):
        rules = orchestrator.brief_rules(
            {
                "brief": "warm film stills",
                "photo_queries": ["coffee cup", "cafe morning"],
                "photo_kind": "aesthetic",
            }
        )
        joined = " ".join(rules)
        self.assertIn("reference", joined.lower())
        self.assertIn("coffee cup", joined)
        self.assertNotIn("screenshot as background", joined.lower())

    @patch("orchestrator.encode_references", return_value=["aaa"])
    @patch("orchestrator.analyze_references")
    def test_picks_style_from_vision(self, analyze, _encode):
        analyze.return_value = {
            "style": "s_aesthetic",
            "photo_kind": "style",
            "photo_queries": ["linen shirt"],
            "brief": "soft daylight",
            "images": ["aaa"],
        }
        plan = orchestrator.orchestrate(
            topic="гардероб",
            references=["data:image/jpeg;base64,xx"],
            styles={"s_aesthetic": {}, "s_mood": {}},
            style_name=None,
            language="ru",
        )
        self.assertEqual(plan["style_name"], "s_aesthetic")
        self.assertTrue(plan["rules"])
        self.assertFalse(plan["custom"])

    @patch("orchestrator.encode_references", return_value=["aaa"])
    @patch("orchestrator.analyze_references")
    def test_handmade_reference_keeps_custom_look(self, analyze, _encode):
        analyze.return_value = {
            "match": "custom",
            "style": None,
            "photo_kind": "aesthetic",
            "photo_queries": ["linen shirt"],
            "brief": "hand-built editorial grid",
            "images": ["aaa"],
            "visual": {
                "palette": {
                    "bg": "#112233",
                    "text": "#F4F1EA",
                    "secondary": "#F4F1EA",
                    "accent": "#D95D39",
                    "surface": "#1C2A3A",
                },
                "fonts": {"display": "Literata", "body": "Manrope"},
                "fontUrls": {"display": "x", "body": "y"},
            },
        }
        plan = orchestrator.orchestrate(
            topic="гардероб",
            references=["data:image/jpeg;base64,xx"],
            styles={"s_aesthetic": {}, "s_base": {}, "s_mood": {}},
            style_name=None,
            language="ru",
        )
        self.assertTrue(plan["custom"])
        self.assertEqual(plan["style_name"], "s_base")
        self.assertEqual(plan["public_style"], "custom")
        self.assertEqual(plan["visual"]["palette"]["bg"], "#112233")
        self.assertTrue(any("by hand" in rule for rule in plan["rules"]))
        self.assertTrue(any("#112233" in rule for rule in plan["rules"]))

    def test_palette_keeps_exact_slide_colors(self):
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
        palette = orchestrator.palette_from_pil([image])
        self.assertEqual(palette["bg"], "#1B4D3E")
        locked = orchestrator.lock_palette(
            {"bg": "#1C4E3F", "text": "#F3EEE5", "accent": "#DF793C"},
            palette,
        )
        self.assertEqual(locked["bg"], "#1B4D3E")
        self.assertEqual(locked["text"], "#F4EFE6")
        self.assertEqual(locked["accent"], "#E07A3D")
        self.assertTrue(encoded)
