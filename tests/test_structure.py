import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

import agent
import compose
import config


def _slot(kind: str, box: dict, **item: object) -> dict:
    payload = {"kind": kind, **item}
    if kind not in {"image", "illustration"} and "text" not in payload:
        payload["text"] = ""
    return {"id": kind, "box": box, "items": [payload]}


def _structure_deck() -> dict:
    return {
        "reference_index": 1,
        "title": "Семейная поездка",
        "direction": "split editorial",
        "palette": {"bg": "#3E5348", "text": "#F0EEE9", "secondary": "#C5D0C8", "accent": "#E7C56A"},
        "fonts": {"display": "Playfair Display", "body": "Manrope"},
        "motifs": ["window crop"],
        "slides": [
            {
                "groups": [
                    _slot("heading", {"x": 0.06, "y": 0.10, "w": 0.40, "h": 0.34}),
                    _slot("body", {"x": 0.06, "y": 0.48, "w": 0.38, "h": 0.22}),
                    _slot("image", {"x": 0.50, "y": 0.08, "w": 0.44, "h": 0.84}, prompt="family walking with luggage"),
                ]
            },
            {
                "groups": [
                    _slot("image", {"x": 0.00, "y": 0.00, "w": 0.58, "h": 1.00}, prompt="child looking out train window"),
                    _slot("heading", {"x": 0.62, "y": 0.22, "w": 0.32, "h": 0.28}),
                    _slot("body", {"x": 0.62, "y": 0.54, "w": 0.32, "h": 0.24}),
                ]
            },
            {
                "groups": [
                    _slot("heading", {"x": 0.08, "y": 0.08, "w": 0.84, "h": 0.20}),
                    _slot("image", {"x": 0.08, "y": 0.32, "w": 0.40, "h": 0.56}, prompt="campsite tent"),
                    _slot("image", {"x": 0.52, "y": 0.32, "w": 0.40, "h": 0.56}, prompt="farm morning"),
                ]
            },
            {
                "groups": [
                    _slot("heading", {"x": 0.10, "y": 0.36, "w": 0.80, "h": 0.28}),
                ]
            },
        ],
    }


class StructurePipelineTests(unittest.TestCase):
    def test_empty_copy_slots_survive_normalize(self) -> None:
        slide = compose.normalize_slide(_structure_deck()["slides"][0], 0, "presentation")
        kinds = [item.get("kind") for group in slide["groups"] for item in group.get("items") or []]
        self.assertIn("heading", kinds)
        self.assertIn("body", kinds)
        self.assertIn("image", kinds)
        heading = next(group for group in slide["groups"] if any(item.get("kind") == "heading" for item in group["items"]))
        self.assertEqual(heading["box"]["x"], 0.06)
        self.assertEqual(heading["box"]["w"], 0.40)

    def test_director_palette_is_kept(self) -> None:
        raw = {"bg": "#3E5348", "text": "#F0EEE9", "secondary": "#C5D0C8", "accent": "#E7C56A"}
        palette = compose.structure_palette(raw)
        self.assertEqual(palette["bg"], "#3E5348")
        self.assertEqual(palette["text"], "#F0EEE9")
        self.assertEqual(palette["accent"], "#E7C56A")

    def test_choose_design_keeps_reference_boxes_and_palette(self) -> None:
        with patch.object(agent.llm, "chat_json", return_value=_structure_deck()):
            design = agent.choose_design(
                topic="family trip ideas",
                answers=[],
                language="en",
                fmt="presentation",
                slides_count=4,
                style_name=None,
                brand=None,
                references=["https://img.example/a.jpg", "https://img.example/b.jpg"],
            )
        self.assertEqual(design["palette"]["bg"], "#3E5348")
        self.assertEqual(design["reference"], "https://img.example/b.jpg")
        first = design["slides"][0]["groups"]
        heading = next(group for group in first if any(item.get("kind") == "heading" for item in group["items"]))
        photo = next(group for group in first if any(item.get("kind") == "image" for item in group["items"]))
        self.assertEqual(heading["box"]["x"], 0.06)
        self.assertEqual(photo["box"]["x"], 0.50)
        second_photo = next(
            group
            for group in design["slides"][1]["groups"]
            if any(item.get("kind") == "image" for item in group["items"])
        )
        self.assertEqual(second_photo["box"]["w"], 0.58)

    def test_strong_model_writes_queries_and_selects_references(self) -> None:
        titles: list[str] = []

        def fake_chat(**kwargs: object) -> dict:
            titles.append(str(kwargs.get("title") or ""))
            if kwargs.get("title") == "design-reference-queries":
                return {"queries": ["designer family travel editorial layout", "magazine spread train journey"]}
            if kwargs.get("title") == "design-reference-select":
                return {"keep": [1, 0]}
            return {}

        found = [
            "https://img.example/photo.jpg",
            "https://img.example/spread.jpg",
            "https://img.example/poster.jpg",
            "https://img.example/board.jpg",
        ]
        with (
            patch.object(agent.llm, "chat_json", side_effect=fake_chat),
            patch.object(agent.search, "search_pinterest_references", return_value=found),
            patch.object(agent.search, "search_style_references", return_value=[]),
            patch.object(agent.config, "optional_env", return_value="token"),
        ):
            refs = agent.find_references(
                topic="family trip",
                fmt="presentation",
                style_hint=None,
                references=[],
            )
        self.assertEqual(refs[:2], ["https://img.example/spread.jpg", "https://img.example/photo.jpg"])
        self.assertIn("design-reference-queries", titles)
        self.assertIn("design-reference-select", titles)
        self.assertEqual(config.for_title("design-reference-queries"), config.for_task("director"))
        self.assertEqual(config.for_title("design-reference-select"), config.for_task("director"))
        self.assertEqual(config.for_title("director-design"), config.for_task("director"))

    def test_empty_director_keeps_proposed_style(self) -> None:
        proposal = {
            "name": "quiet workshop",
            "direction": "Large type and a clay palette.",
            "variation": "minimalism",
            "palette": {"bg": "#F4F1EA", "text": "#1A1A1A", "secondary": "#6B675F", "accent": "#C45A2A"},
            "fonts": {"display": "Yeseva One", "body": "Golos Text"},
            "motifs": ["thin rule"],
        }
        with patch.object(agent.llm, "chat_json", return_value={}):
            design = agent.choose_design(
                topic="ceramic workshop",
                answers=[],
                language="ru",
                fmt="carousel",
                slides_count=4,
                style_name=proposal["name"],
                brand=None,
                references=[],
                proposal=proposal,
            )
        self.assertEqual(design["style"], "quiet workshop")
        self.assertEqual(design["variation"], "minimalism")
        self.assertEqual(design["palette"]["bg"], "#F4F1EA")
        self.assertEqual(design["fonts"]["display"], "Yeseva One")
        photo = next(
            group
            for group in design["slides"][0]["groups"]
            if any(item.get("kind") == "image" for item in group["items"])
        )
        self.assertEqual(photo["box"]["w"], 0.36)

    def test_empty_director_answer_still_keeps_copy_slots(self) -> None:
        with patch.object(agent.llm, "chat_json", return_value={}):
            design = agent.choose_design(
                topic="family trip ideas",
                answers=[],
                language="en",
                fmt="presentation",
                slides_count=4,
                style_name=None,
                brand=None,
                references=[],
            )
        kinds = [
            item.get("kind")
            for group in design["slides"][0]["groups"]
            for item in group.get("items") or []
        ]
        self.assertIn("heading", kinds)
        self.assertIn("image", kinds)

    def test_carousel_keeps_director_variation_and_fonts(self) -> None:
        deck = {
            "reference_index": 0,
            "title": "Керамика",
            "direction": "quiet type",
            "variation": "minimalism",
            "palette": {"bg": "#F4F1EA", "text": "#1A1A1A", "secondary": "#6B675F", "accent": "#C45A2A"},
            "fonts": {"display": "Yeseva One", "body": "Golos Text"},
            "slides": [
                {
                    "groups": [
                        _slot("heading", {"x": 0.10, "y": 0.16, "w": 0.80, "h": 0.24}),
                        _slot("body", {"x": 0.10, "y": 0.44, "w": 0.62, "h": 0.18}),
                    ]
                }
            ] * 4,
        }
        with patch.object(agent.llm, "chat_json", return_value=deck):
            design = agent.choose_design(
                topic="мастерская керамики",
                answers=[],
                language="ru",
                fmt="carousel",
                slides_count=4,
                style_name=None,
                brand=None,
                references=["https://i.pinimg.com/originals/aa.jpg"],
            )
        self.assertEqual(design["variation"], "minimalism")
        self.assertEqual(design["fonts"]["display"], "Yeseva One")
        self.assertEqual(design["fonts"]["body"], "Golos Text")

    def test_carousel_fallback_structures_differ_by_variation(self) -> None:
        split = agent._fallback_structure(0, 4, "carousel", "split")
        stylistic = agent._fallback_structure(0, 4, "carousel", "stylistic")
        minimal = agent._fallback_structure(0, 4, "carousel", "minimalism")
        split_photo = next(group for group in split["groups"] if group["id"] == "image")
        style_photo = next(group for group in stylistic["groups"] if group["id"] == "image")
        min_photo = next(group for group in minimal["groups"] if group["id"] == "image")
        self.assertEqual(split_photo["box"]["x"], 0.52)
        self.assertEqual(style_photo["box"]["x"], 0.18)
        self.assertEqual(min_photo["box"]["w"], 0.36)

    def test_director_noise_slots_are_removed_before_copy(self) -> None:
        deck = _structure_deck()
        deck["slides"][0]["groups"] = [
            _slot("kicker", {"x": 0.06, "y": 0.06, "w": 0.30, "h": 0.06}, text="Идея 02"),
            _slot("heading", {"x": 0.06, "y": 0.10, "w": 0.40, "h": 0.34}),
            _slot("body", {"x": 0.06, "y": 0.48, "w": 0.38, "h": 0.22}),
            _slot("heading", {"x": 0.06, "y": 0.72, "w": 0.38, "h": 0.12}),
            _slot("image", {"x": 0.50, "y": 0.08, "w": 0.44, "h": 0.84}, prompt="family walking with luggage"),
        ]
        with patch.object(agent.llm, "chat_json", return_value=deck):
            design = agent.choose_design(
                topic="family trip ideas",
                answers=[],
                language="en",
                fmt="presentation",
                slides_count=4,
                style_name=None,
                brand=None,
                references=["https://img.example/a.jpg"],
            )
        kinds = [item.get("kind") for group in design["slides"][0]["groups"] for item in group.get("items") or []]
        self.assertEqual(kinds.count("heading"), 1)
        self.assertEqual(kinds.count("body"), 1)
        self.assertNotIn("kicker", kinds)
        self.assertIn("image", kinds)
        heading = next(group for group in design["slides"][0]["groups"] if any(item.get("kind") == "heading" for item in group["items"]))
        self.assertEqual(heading["box"]["x"], 0.06)

    def test_write_copy_keeps_one_thought_per_slide(self) -> None:
        design = {
            "title": "Семейная поездка",
            "slides": [
                compose.normalize_slide({
                    "groups": [
                        {**_slot("kicker", {"x": 0.06, "y": 0.04, "w": 0.30, "h": 0.06}), "id": "kicker"},
                        {**_slot("heading", {"x": 0.06, "y": 0.10, "w": 0.40, "h": 0.34}), "id": "heading"},
                        {**_slot("body", {"x": 0.06, "y": 0.48, "w": 0.38, "h": 0.22}), "id": "body"},
                        {**_slot("heading", {"x": 0.06, "y": 0.72, "w": 0.20, "h": 0.08}), "id": "idea"},
                        {**_slot("body", {"x": 0.06, "y": 0.82, "w": 0.38, "h": 0.12}), "id": "second"},
                    ]
                }, 0, "presentation"),
            ],
        }
        written = {
            "title": "Семейная поездка",
            "slides": [{
                "heading": "Природа рядом",
                "about": "Короткий маршрут у воды собирает всех без спешки.",
                "groups": [
                    {"id": "heading", "items": [{"kind": "heading", "text": "Природа рядом"}]},
                    {"id": "body", "items": [{"kind": "body", "text": "Короткий маршрут у воды собирает всех без спешки."}]},
                    {"id": "kicker", "items": [{"kind": "kicker", "text": "Вводная часть презентации о поездке"}]},
                    {"id": "idea", "items": [{"kind": "heading", "text": "Идея 02"}]},
                    {"id": "second", "items": [{"kind": "body", "text": "Поезд к морю"}]},
                ],
            }],
        }
        with patch.object(agent.llm, "chat_json", return_value=written):
            filled = agent.write_copy(
                design,
                topic="пять идей для семейного путешествия",
                answers=[],
                language="ru",
                fmt="presentation",
                brand=None,
            )
        texts = [str(item.get("text") or "") for group in filled["slides"][0]["groups"] for item in group.get("items") or []]
        blob = " ".join(texts + [filled["slides"][0]["heading"], filled["slides"][0]["about"]])
        self.assertIn("Природа рядом", blob)
        self.assertIn("Короткий маршрут у воды собирает всех без спешки.", blob)
        self.assertNotIn("Вводная часть", blob)
        self.assertNotIn("Идея 02", blob)
        self.assertNotIn("Поезд к морю", blob)

    def test_director_keeps_chart_table_compare_and_illustration(self) -> None:
        deck = {
            "title": "Отчёт",
            "direction": "quiet data",
            "palette": {"bg": "#F4F1EA", "text": "#1A1A1A", "secondary": "#6B675F", "accent": "#C45A2A"},
            "fonts": {"display": "Yeseva One", "body": "Golos Text"},
            "slides": [
                {
                    "groups": [
                        _slot("heading", {"x": 0.06, "y": 0.08, "w": 0.50, "h": 0.16}),
                        {
                            "id": "chart",
                            "box": {"x": 0.06, "y": 0.30, "w": 0.56, "h": 0.58},
                            "items": [{"kind": "chart", "chartType": "bar", "series": []}],
                        },
                        _slot("illustration", {"x": 0.70, "y": 0.12, "w": 0.20, "h": 0.18}, prompt="ceramic cup sticker"),
                    ]
                },
                {
                    "groups": [
                        _slot("heading", {"x": 0.06, "y": 0.08, "w": 0.80, "h": 0.14}),
                        {
                            "id": "table",
                            "box": {"x": 0.06, "y": 0.28, "w": 0.88, "h": 0.60},
                            "items": [{"kind": "table", "columns": [], "rows": []}],
                        },
                    ]
                },
                {
                    "groups": [
                        _slot("heading", {"x": 0.06, "y": 0.08, "w": 0.80, "h": 0.14}),
                        {"id": "left", "box": {"x": 0.06, "y": 0.30, "w": 0.42, "h": 0.50}, "items": [{"kind": "card", "text": "", "about": ""}]},
                        {"id": "right", "box": {"x": 0.52, "y": 0.30, "w": 0.42, "h": 0.50}, "items": [{"kind": "card", "text": "", "about": ""}]},
                    ]
                },
                {
                    "groups": [
                        _slot("heading", {"x": 0.10, "y": 0.36, "w": 0.80, "h": 0.28}),
                    ]
                },
            ],
        }
        with patch.object(agent.llm, "chat_json", return_value=deck):
            design = agent.choose_design(
                topic="сравни продажи 12 и 18, таблица каналов",
                answers=[],
                language="ru",
                fmt="presentation",
                slides_count=4,
                style_name=None,
                brand=None,
                references=["https://img.example/a.jpg"],
            )
        kinds = [
            [item.get("kind") for group in slide["groups"] for item in group.get("items") or []]
            for slide in design["slides"]
        ]
        self.assertIn("chart", kinds[0])
        self.assertIn("illustration", kinds[0])
        self.assertIn("table", kinds[1])
        self.assertEqual(kinds[2].count("card"), 2)
        self.assertIn("chart", agent._DIRECTOR_SYSTEM)
        self.assertIn("table", agent._DIRECTOR_SYSTEM)
        self.assertIn("illustration", agent._DIRECTOR_SYSTEM)

    def test_write_copy_fills_chart_table_and_compare(self) -> None:
        design = {
            "title": "Отчёт",
            "slides": [
                compose.without_extra_copy(compose.normalize_slide({
                    "groups": [
                        {**_slot("heading", {"x": 0.06, "y": 0.08, "w": 0.50, "h": 0.16}), "id": "heading"},
                        {"id": "chart", "box": {"x": 0.06, "y": 0.30, "w": 0.56, "h": 0.58}, "items": [{"kind": "chart", "chartType": "bar", "series": []}]},
                    ]
                }, 0, "presentation")),
                compose.without_extra_copy(compose.normalize_slide({
                    "groups": [
                        {**_slot("heading", {"x": 0.06, "y": 0.08, "w": 0.80, "h": 0.14}), "id": "heading"},
                        {"id": "table", "box": {"x": 0.06, "y": 0.28, "w": 0.88, "h": 0.60}, "items": [{"kind": "table", "columns": [], "rows": []}]},
                    ]
                }, 1, "presentation")),
                compose.without_extra_copy(compose.normalize_slide({
                    "groups": [
                        {**_slot("heading", {"x": 0.06, "y": 0.08, "w": 0.80, "h": 0.14}), "id": "heading"},
                        {"id": "left", "box": {"x": 0.06, "y": 0.30, "w": 0.42, "h": 0.50}, "items": [{"kind": "card", "text": "", "about": ""}]},
                        {"id": "right", "box": {"x": 0.52, "y": 0.30, "w": 0.42, "h": 0.50}, "items": [{"kind": "card", "text": "", "about": ""}]},
                    ]
                }, 2, "presentation")),
            ],
        }
        written = {
            "title": "Отчёт",
            "slides": [
                {
                    "heading": "Продажи выросли",
                    "about": "",
                    "groups": [
                        {"id": "heading", "items": [{"kind": "heading", "text": "Продажи выросли"}]},
                        {"id": "chart", "items": [{"kind": "chart", "series": [{"label": "Весна", "value": 12}, {"label": "Лето", "value": 18}]}]},
                    ],
                },
                {
                    "heading": "Каналы",
                    "about": "",
                    "groups": [
                        {"id": "heading", "items": [{"kind": "heading", "text": "Каналы"}]},
                        {"id": "table", "items": [{"kind": "table", "columns": ["Канал", "Доля"], "rows": [["Сайт", "40"], ["Магазин", "60"]]}]},
                    ],
                },
                {
                    "heading": "До и после",
                    "about": "",
                    "groups": [
                        {"id": "heading", "items": [{"kind": "heading", "text": "До и после"}]},
                        {"id": "left", "items": [{"kind": "card", "text": "До", "about": "Ручной учёт"}]},
                        {"id": "right", "items": [{"kind": "card", "text": "После", "about": "Одна таблица"}]},
                    ],
                },
            ],
        }
        with patch.object(agent.llm, "chat_json", return_value=written):
            filled = agent.write_copy(
                design,
                topic="продажи 12 и 18, каналы сайт и магазин",
                answers=[],
                language="ru",
                fmt="presentation",
                brand=None,
            )
        chart = next(item for group in filled["slides"][0]["groups"] for item in group["items"] if item.get("kind") == "chart")
        table = next(item for group in filled["slides"][1]["groups"] for item in group["items"] if item.get("kind") == "table")
        cards = [item for group in filled["slides"][2]["groups"] for item in group["items"] if item.get("kind") == "card"]
        self.assertEqual([point["value"] for point in chart["series"]], [12.0, 18.0])
        self.assertEqual(table["columns"], ["Канал", "Доля"])
        self.assertEqual(table["rows"][1], ["Магазин", "60"])
        self.assertEqual([card["text"] for card in cards], ["До", "После"])

    def test_fabric_keeps_structure_positions(self) -> None:
        fabric = compose.build_fabric(
            {
                "format": "presentation",
                "palette": {"bg": "#3E5348", "text": "#F0EEE9", "secondary": "#C5D0C8", "accent": "#E7C56A"},
            },
            [{
                "heading": "The Scenic Railway",
                "about": "A window seat keeps the ride quiet.",
                "groups": [
                    {"id": "image", "box": {"x": 0.00, "y": 0.00, "w": 0.58, "h": 1.00}, "items": [{"kind": "image", "src": "https://img.example/train.jpg", "prompt": "train window"}]},
                    {"id": "heading", "box": {"x": 0.62, "y": 0.22, "w": 0.32, "h": 0.28}, "items": [{"kind": "heading", "text": "The Scenic Railway"}]},
                    {"id": "body", "box": {"x": 0.62, "y": 0.54, "w": 0.32, "h": 0.24}, "items": [{"kind": "body", "text": "A window seat keeps the ride quiet."}]},
                ],
            }],
        )
        self.assertEqual(fabric["slides"][0]["background"], "#3E5348")
        heading = next(obj for obj in fabric["slides"][0]["objects"] if obj.get("infinityLayerRole") == "heading")
        body = next(obj for obj in fabric["slides"][0]["objects"] if obj.get("infinityLayerRole") == "body")
        photo = next(obj for obj in fabric["slides"][0]["objects"] if obj.get("type") == "image")
        width, height = compose.canvas_size("presentation")
        gap = float(body["top"]) - (float(heading["top"]) + float(heading["height"]))
        self.assertAlmostEqual(float(heading["left"]) / width, 0.62, places=2)
        self.assertAlmostEqual(float(photo["width"]) / width, 0.58, places=2)
        self.assertAlmostEqual(float(photo["height"]) / height, 1.00, places=2)
        self.assertGreaterEqual(gap, 16)
        self.assertLessEqual(gap, 28)


if __name__ == "__main__":
    unittest.main()
