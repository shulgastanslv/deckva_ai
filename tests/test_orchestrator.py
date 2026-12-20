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
