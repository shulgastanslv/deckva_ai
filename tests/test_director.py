from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(ROOT))

import director
import search


class DirectorTests(unittest.TestCase):
    def test_design_queries_follow_the_topic(self) -> None:
        queries = search.build_design_queries("карусель про керамику", "carousel")
        self.assertTrue(any("керамику" in query or "carousel" in query for query in queries))
        self.assertTrue(any("presentation" in query for query in search.build_design_queries("кофейня", "presentation")))
        self.assertTrue(all("pinterest" in query for query in queries))

    def test_director_keeps_chosen_reference_palette(self) -> None:
        raw = {
            "reference_index": 1,
            "title": "Керамика",
            "direction": "paper collage",
            "style": "collage",
            "palette": {"bg": "#EFE4C8", "text": "#2A2622", "secondary": "#6B6560", "accent": "#1F7472"},
            "fonts": {"display": "Playfair Display", "body": "Manrope"},
            "motifs": ["tape"],
            "slides": [
                {"recipe": "cover", "layout": "cover", "groups": [{"id": "heading", "box": {"x": 0.08, "y": 0.1, "w": 0.84, "h": 0.2}, "items": [{"kind": "heading", "text": "Хук", "size": 56}]}]},
                {"recipe": "collage", "layout": "split", "groups": [{"id": "media", "box": {"x": 0.1, "y": 0.12, "w": 0.5, "h": 0.4}, "items": [{"kind": "image", "prompt": "ceramic cup"}]}]},
                {"recipe": "statement", "layout": "quote", "groups": [{"id": "heading", "box": {"x": 0.1, "y": 0.3, "w": 0.8, "h": 0.3}, "items": [{"kind": "heading", "text": "Мысль", "size": 56}]}]},
                {"recipe": "close", "layout": "close", "groups": [{"id": "heading", "box": {"x": 0.1, "y": 0.3, "w": 0.8, "h": 0.3}, "items": [{"kind": "heading", "text": "Финал", "size": 56}]}]},
            ],
        }
        refs = ["https://images.are.na/a.jpg", "https://images.are.na/b.jpg"]
        with patch("director.llm.chat_json", return_value=raw):
            design = director.choose_design(
                topic="Сделай карусель про керамику",
                answers=[],
                language="ru",
                fmt="carousel",
                slides_count=4,
                style_name=None,
                brand=None,
                references=refs,
            )
        self.assertEqual(design["reference"], "https://images.are.na/b.jpg")
        self.assertEqual(design["style"], "pinterest")
        self.assertEqual(design["palette"]["bg"], "#EFE4C8")
        self.assertEqual(design["fonts"]["display"], "Playfair Display")
        self.assertEqual(len(design["slides"]), 4)
        self.assertEqual(design["slides"][1]["groups"][0]["box"]["w"], 0.5)

    def test_director_replaces_fonts_that_do_not_fit_the_language(self) -> None:
        raw = {
            "title": "Керамика",
            "fonts": {"display": "Fraunces", "body": "DM Sans"},
            "slides": [
                {"recipe": "cover", "layout": "cover", "groups": [{"id": "heading", "items": [{"kind": "heading", "text": "Хук"}]}]},
            ],
        }
        with patch("director.llm.chat_json", return_value=raw):
            design = director.choose_design(
                topic="Сделай карусель про керамику",
                answers=[],
                language="ru",
                fmt="carousel",
                slides_count=1,
                style_name=None,
                brand=None,
                references=[],
            )
        self.assertEqual(design["fonts"]["display"], "Playfair Display")
        self.assertEqual(design["fonts"]["body"], "Manrope")

    def test_copy_uses_cheap_model_and_keeps_boxes(self) -> None:
        design = {
            "title": "Кофе",
            "style": "reference",
            "palette": {"bg": "#F4F1EA", "text": "#171717", "secondary": "#6B6560", "accent": "#C4531A"},
            "fonts": {"display": "Manrope", "body": "Manrope"},
            "references": [],
            "slides": [{
                "layout": "cover",
                "recipe": "cover",
                "groups": [
                    {"id": "media", "box": {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0}, "items": [{"kind": "image", "prompt": "coffee beans"}]},
                    {"id": "heading", "box": {"x": 0.08, "y": 0.1, "w": 0.84, "h": 0.2}, "items": [{"kind": "heading", "text": "", "size": 56}]},
                ],
            }],
        }
        written = {"slides": [{"heading": "Домашний кофе", "about": "Мелите зерно утром.", "groups": [{"id": "heading", "items": [{"kind": "heading", "text": "Домашний кофе"}]}]}]}
        with patch("director.llm.chat_json", return_value=written) as chat:
            filled = director.write_copy(design, topic="кофе", answers=[], language="ru", fmt="carousel", brand=None)
        self.assertEqual(chat.call_args.kwargs["title"], "director-copy")
        self.assertEqual(filled["slides"][0]["groups"][0]["box"]["w"], 1.0)
        texts = [item.get("text") for group in filled["slides"][0]["groups"] for item in group.get("items") or []]
        self.assertIn("Домашний кофе", texts)


if __name__ == "__main__":
    unittest.main()
