import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

import agent
import search


class DesignReferenceTests(unittest.TestCase):
    def test_design_queries_look_for_designer_layouts(self) -> None:
        queries = " ".join(search.build_design_queries("керамика", "carousel")).casefold()
        self.assertIn("designer", queries)
        self.assertIn("layout", queries)
        self.assertNotIn("editorial layout", queries)
        self.assertIn("graphic design", queries)
        self.assertIn("pinterest", queries)
        self.assertIn("split", queries)
        self.assertIn("stylistic", queries)
        self.assertIn("minimalism", queries)

    def test_allowed_fonts_are_varied_for_russian(self) -> None:
        fonts = agent.allowed("ru")
        self.assertGreaterEqual(len(fonts), 30)
        self.assertIn("Yeseva One", fonts)
        self.assertIn("Golos Text", fonts)
        self.assertIn("Oswald", fonts)
        self.assertEqual(agent.fit("ru", {"display": "Prata", "body": "IBM Plex Sans"})["display"], "Prata")

    def test_pinterest_search_reads_pin_images(self) -> None:
        payload = {
            "resource_response": {
                "data": {
                    "results": [
                        {"type": "pin", "images": {"orig": {"url": "https://i.pinimg.com/originals/aa/bb/cc/aabbcc.jpg"}}},
                        {"type": "story", "images": {"orig": {"url": "https://i.pinimg.com/originals/skip.jpg"}}},
                    ]
                }
            }
        }

        class _Resp:
            def raise_for_status(self) -> None:
                return None

            def json(self) -> dict:
                return payload

        with patch.object(search.requests, "get", return_value=_Resp()):
            urls = search.search_pinterest_references(["pinterest carousel split layout"], 4)
        self.assertEqual(urls, ["https://i.pinimg.com/originals/aa/bb/cc/aabbcc.jpg"])

    def test_ai_proposes_style_before_pinterest_mood(self) -> None:
        proposal = {
            "name": "тихий цех",
            "direction": "Крупный заголовок и спокойная керамическая палитра.",
            "variation": "minimalism",
            "palette": {"bg": "#F4F1EA", "text": "#1A1A1A", "secondary": "#6B675F", "accent": "#C45A2A"},
            "fonts": {"display": "Yeseva One", "body": "Golos Text"},
            "motifs": ["тонкая линия"],
            "queries": ["pinterest minimal ceramic carousel", "pinterest quiet type poster"],
        }
        with patch.object(agent.llm, "chat_json", return_value=proposal):
            style = agent.propose_style(
                topic="мастерская керамики",
                fmt="carousel",
                language="ru",
                style_hint=None,
            )
        self.assertEqual(style["name"], "тихий цех")
        self.assertEqual(style["variation"], "minimalism")
        self.assertEqual(style["fonts"]["display"], "Yeseva One")
        self.assertEqual(style["palette"]["bg"], "#F4F1EA")
        self.assertIn("pinterest minimal ceramic carousel", style["queries"])
        self.assertEqual(agent.config.for_title("design-style-propose"), agent.config.for_task("director"))

    def test_brief_form_detects_guide_sources_and_code(self) -> None:
        self.assertEqual(agent.brief_form("гайд по керамике"), "guide")
        self.assertEqual(agent.brief_form("источники по цвету"), "sources")
        self.assertEqual(agent.brief_form("пример кода на python"), "code")
        self.assertEqual(agent.brief_form("сравни продажи по каналам"), "compare")
        self.assertEqual(agent.brief_form("таблица метрик за квартал"), "data")


if __name__ == "__main__":
    unittest.main()
