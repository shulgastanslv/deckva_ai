import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

import agent
import search


def _group(kind: str, box: dict, text: str = "") -> dict:
    item = {"kind": kind, "text": text} if text else {"kind": kind, "prompt": "photo"}
    return {"id": kind, "box": box, "items": [item]}


def _same_stack() -> dict:
    return {
        "groups": [
            _group("image", {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0}),
            _group("heading", {"x": 0.08, "y": 0.10, "w": 0.84, "h": 0.28}, "Хук"),
        ]
    }


def _varied_deck() -> dict:
    return {
        "reference_index": 0,
        "title": "Каяки",
        "direction": "editorial collage",
        "palette": {"bg": "#D7EFFF", "text": "#102033", "secondary": "#3E5A73", "accent": "#FF5C34"},
        "fonts": {"display": "Manrope", "body": "Manrope"},
        "slides": [
            {
                "groups": [
                    _group("heading", {"x": 0.08, "y": 0.08, "w": 0.84, "h": 0.22}, "Хук"),
                    _group("image", {"x": 0.08, "y": 0.36, "w": 0.84, "h": 0.54}),
                ]
            },
            {
                "groups": [
                    _group("image", {"x": 0.00, "y": 0.00, "w": 0.52, "h": 1.00}),
                    _group("heading", {"x": 0.56, "y": 0.18, "w": 0.38, "h": 0.28}, "Середина"),
                    _group("body", {"x": 0.56, "y": 0.50, "w": 0.38, "h": 0.30}, "Текст"),
                ]
            },
            {
                "groups": [
                    _group("heading", {"x": 0.10, "y": 0.34, "w": 0.80, "h": 0.28}, "Финал"),
                ]
            },
            {
                "groups": [
                    _group("image", {"x": 0.08, "y": 0.08, "w": 0.40, "h": 0.40}),
                    _group("image", {"x": 0.52, "y": 0.18, "w": 0.40, "h": 0.46}),
                    _group("heading", {"x": 0.08, "y": 0.70, "w": 0.84, "h": 0.20}, "Ещё"),
                ]
            },
        ],
    }


class DesignVarietyTests(unittest.TestCase):
    def test_design_queries_look_for_designer_layouts(self) -> None:
        queries = " ".join(search.build_design_queries("керамика", "carousel")).casefold()
        self.assertIn("designer", queries)
        self.assertIn("editorial layout", queries)
        self.assertIn("graphic design", queries)

    def test_brief_form_detects_guide_sources_and_code(self) -> None:
        self.assertEqual(agent.brief_form("гайд по керамике"), "guide")
        self.assertEqual(agent.brief_form("источники по цвету"), "sources")
        self.assertEqual(agent.brief_form("пример кода на python"), "code")

    def test_repeated_stack_is_not_varied(self) -> None:
        slides = [_same_stack(), _same_stack(), _same_stack(), _same_stack()]
        self.assertFalse(agent.design_is_varied(slides))

    def test_distinct_compositions_are_varied(self) -> None:
        self.assertTrue(agent.design_is_varied(_varied_deck()["slides"]))

    def test_director_retries_when_slides_repeat(self) -> None:
        calls: list[str] = []

        def fake_chat(**kwargs: object) -> dict:
            user = kwargs.get("user")
            text = user if isinstance(user, str) else str(user)
            calls.append(text)
            if len(calls) == 1:
                repeated = _varied_deck()
                repeated["slides"] = [_same_stack(), _same_stack(), _same_stack(), _same_stack()]
                return repeated
            return _varied_deck()

        with patch.object(agent.llm, "chat_json", side_effect=fake_chat):
            design = agent.choose_design(
                topic="каяки на озере",
                answers=[],
                language="ru",
                fmt="carousel",
                slides_count=4,
                style_name=None,
                brand=None,
                references=[],
            )
        self.assertEqual(len(calls), 2)
        self.assertIn("too similar", calls[1].casefold())
        self.assertTrue(agent.design_is_varied(design["slides"]))
        first = design["slides"][0]["groups"][0]["box"]
        second = design["slides"][1]["groups"][0]["box"]
        self.assertNotEqual(first, second)

    def test_readable_varied_deck_passes(self) -> None:
        self.assertTrue(agent.layout_is_readable(_varied_deck()["slides"]))

    def test_scattered_micro_labels_are_not_readable(self) -> None:
        slide = {
            "groups": [
                _group("heading", {"x": 0.08, "y": 0.10, "w": 0.80, "h": 0.20}, "Your seven day roadmap"),
                *[
                    _group("body", {"x": 0.08 + (index % 3) * 0.28, "y": 0.58, "w": 0.18, "h": 0.06}, f"Day {index}")
                    for index in range(1, 8)
                ],
            ]
        }
        self.assertFalse(agent.layout_is_readable([slide, slide, slide, slide]))

    def test_director_retries_when_copy_boxes_are_tiny(self) -> None:
        calls: list[str] = []

        def fake_chat(**kwargs: object) -> dict:
            user = kwargs.get("user")
            text = user if isinstance(user, str) else str(user)
            calls.append(text)
            if len(calls) == 1:
                broken = _varied_deck()
                broken["slides"][1]["groups"][2]["box"] = {"x": 0.56, "y": 0.50, "w": 0.18, "h": 0.06}
                return broken
            return _varied_deck()

        with patch.object(agent.llm, "chat_json", side_effect=fake_chat):
            design = agent.choose_design(
                topic="каяки на озере",
                answers=[],
                language="ru",
                fmt="carousel",
                slides_count=4,
                style_name=None,
                brand=None,
                references=[],
            )
        self.assertEqual(len(calls), 2)
        self.assertIn("readable", calls[1].casefold())
        self.assertTrue(agent.layout_is_readable(design["slides"]))


if __name__ == "__main__":
    unittest.main()
