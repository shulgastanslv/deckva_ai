import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

import compose
import orchestrate


def _slide(heading: str, about: str) -> dict:
    return {
        "heading": heading,
        "about": about,
        "groups": [
            {"id": "heading", "box": {"x": 0.08, "y": 0.12, "w": 0.8, "h": 0.24}, "items": [{"kind": "heading", "text": heading}]},
            {"id": "paragraph", "box": {"x": 0.08, "y": 0.42, "w": 0.8, "h": 0.28}, "items": [{"kind": "body", "text": about}]},
        ],
    }


class OrchestrateTests(unittest.TestCase):
    def test_strips_dashes_and_quotes(self) -> None:
        slides = orchestrate.run(
            [_slide("Кофе — у моря", "Это «летний» сезон"), _slide("Вкус", "Пьём медленно"), _slide("Финал", "Приходите")],
            fmt="carousel",
            language="ru",
            topic="кофе у моря",
            rewrite=False,
        )
        blob = " ".join(f"{slide['heading']} {slide['about']}" for slide in slides)
        self.assertNotIn("—", blob)
        self.assertNotIn("«", blob)
        self.assertNotIn('"', blob)
        self.assertEqual(compose.clean_copy("A — B «C»"), "A, B C")

    def test_turns_stupid_list_into_sentence(self) -> None:
        about = "• кофе\n• море\n• лето"
        slides = orchestrate.run(
            [_slide("Хук", "Открываем сезон у воды"), _slide("Список", about), _slide("Дальше", "Напишите нам")],
            fmt="carousel",
            language="ru",
            topic="кофейня у моря",
            rewrite=False,
        )
        self.assertNotIn("•", slides[1]["about"])
        self.assertIn("кофе", slides[1]["about"])

    def test_carousel_gets_hook_and_cta(self) -> None:
        slides = orchestrate.run(
            [_slide("Введение", "Кофейня открывается у пирса"), _slide("Меню", "Эспрессо и фильтр"), _slide("Итог", "Ждём вас летом")],
            fmt="carousel",
            language="ru",
            topic="открытие кофейни у моря",
            rewrite=False,
        )
        self.assertNotEqual(slides[0]["heading"].casefold(), "введение")
        self.assertNotEqual(slides[-1]["heading"].casefold(), "итог")
        self.assertTrue(slides[-1]["heading"])
        self.assertEqual(slides[-1]["about"], "Ждём вас летом")

    def test_keeps_ai_last_slide_copy(self) -> None:
        slides = orchestrate.run(
            [
                _slide("Кофе у моря", "Летнее открытие на пирсе"),
                _slide("Меню", "Эспрессо и фильтр"),
                _slide("Приходите на пирс", "Возьмите кружку и останьтесь до заката"),
            ],
            fmt="carousel",
            language="ru",
            topic="открытие кофейни у моря",
            rewrite=False,
        )
        self.assertEqual(slides[-1]["heading"], "Приходите на пирс")
        self.assertEqual(slides[-1]["about"], "Возьмите кружку и останьтесь до заката")

    def test_presentation_ends_with_thanks(self) -> None:
        slides = orchestrate.run(
            [_slide("Кофе у моря", "Летнее открытие на пирсе"), _slide("Команда", "Бариста с района"), _slide("Итог", "Конец")],
            fmt="presentation",
            language="ru",
            topic="открытие кофейни",
            rewrite=False,
        )
        self.assertEqual(slides[-1]["heading"], "Спасибо")

    def test_locked_copy_keeps_words(self) -> None:
        slides = orchestrate.run(
            [_slide("Свой хук", "Свой текст"), _slide("Середина", "Факт"), _slide("Свой финал", "Свой призыв")],
            fmt="carousel",
            language="ru",
            topic="кофе",
            locked={"slides": [{"index": 1, "heading": "Свой хук", "about": "Свой текст"}]},
            rewrite=False,
        )
        self.assertEqual(slides[0]["heading"], "Свой хук")
        self.assertEqual(slides[0]["about"], "Свой текст")

    def test_splits_long_heading(self) -> None:
        heading = "Кофейня открывается у самого пирса и собирает район на первый летний вечер"
        slides = orchestrate.run(
            [_slide(heading, ""), _slide("Меню", "Эспрессо"), _slide("Дальше", "Напишите нам")],
            fmt="carousel",
            language="ru",
            topic="кофейня",
            rewrite=False,
        )
        self.assertLessEqual(len(slides[0]["heading"]), 56)
        self.assertTrue(slides[0]["about"])

    def test_replaces_leaked_director_copy(self) -> None:
        leaked = "Concluding slide wrapping up the presentation with an encouraging thank you."
        slides = orchestrate.run(
            [
                _slide("Learn Rust in one week", "A short path into the language"),
                _slide("Master the core rules first", "Ownership comes before clever syntax"),
                _slide("Thanks", leaked),
            ],
            fmt="presentation",
            language="en",
            topic="Learn Rust in one week",
            rewrite=False,
        )
        blob = " ".join(f"{slide['heading']} {slide['about']}" for slide in slides).casefold()
        self.assertNotIn("concluding slide", blob)
        self.assertNotIn("wrapping up the presentation", blob)
        self.assertNotIn("encouraging thank you", blob)
        self.assertEqual(slides[-1]["heading"], "Thanks")
        self.assertTrue(slides[-1]["about"])
        self.assertNotEqual(slides[-1]["about"].casefold(), "thanks")
        self.assertIn("rust", slides[-1]["about"].casefold())

    def test_check_flags_meta_copy(self) -> None:
        issues = orchestrate.check(
            [
                _slide("Learn Rust in one week", "A short path into the language"),
                _slide("Thanks", "Concluding slide wrapping up the presentation with an encouraging thank you."),
            ],
            "presentation",
        )
        self.assertTrue(any(issue.startswith("meta") for issue in issues))

    def test_keeps_a_real_seven_day_plan(self) -> None:
        about = "\n".join(
            [
                "• Day 1 install the toolchain",
                "• Day 2 learn types",
                "• Day 3 practice ownership",
                "• Day 4 borrow values",
                "• Day 5 build structs",
                "• Day 6 use enums",
                "• Day 7 write a small program",
            ]
        )
        slides = orchestrate.run(
            [
                _slide("Learn Rust in one week", "A short path into the language"),
                _slide("Your seven day roadmap", about),
                _slide("Thanks", "Start with ownership, then write a small program"),
            ],
            fmt="presentation",
            language="en",
            topic="Learn Rust in one week",
            rewrite=False,
        )
        self.assertIn("Day 1", slides[1]["about"])
        self.assertIn("Day 7", slides[1]["about"])
        self.assertIn("•", slides[1]["about"])
        self.assertNotIn("Day 7", slides[0]["about"])
        self.assertNotIn("Day 7", slides[2]["about"])

    def test_keeps_topic_heading_when_it_is_already_a_hook(self) -> None:
        slides = orchestrate.run(
            [
                _slide("Learn Rust in one week", "A short path into the language"),
                _slide("Master the core rules first", "Ownership comes before clever syntax"),
                _slide("Thanks", "Start with ownership, then write a small program"),
            ],
            fmt="presentation",
            language="en",
            topic="Learn Rust in one week",
            rewrite=False,
        )
        self.assertEqual(slides[0]["heading"], "Learn Rust in one week")
        self.assertEqual(slides[-1]["heading"], "Thanks")
        about_items = [
            item.get("text")
            for group in slides[-1]["groups"]
            for item in group.get("items") or []
            if item.get("kind") in {"body", "list"}
        ]
        heading_items = [
            item.get("text")
            for group in slides[-1]["groups"]
            for item in group.get("items") or []
            if item.get("kind") == "heading"
        ]
        self.assertEqual(heading_items, ["Thanks"])
        self.assertEqual(about_items, ["Start with ownership, then write a small program"])

    def test_sources_become_a_readable_list(self) -> None:
        slides = orchestrate.shape_for_brief(
            [_slide("Источники", "Are.na; Pantone; Pinterest")],
            "источники по цвету",
            "carousel",
        )
        self.assertIn("•", slides[0]["about"])
        kinds = [item.get("kind") for group in slides[0]["groups"] for item in group.get("items") or []]
        self.assertIn("list", kinds)

    def test_drops_intro_labels_and_second_idea(self) -> None:
        slides = orchestrate.run(
            [{
                "heading": "Природа рядом",
                "about": "Короткий маршрут у воды собирает всех без спешки.",
                "groups": [
                    {"id": "kicker", "box": {"x": 0.08, "y": 0.08, "w": 0.40, "h": 0.06}, "items": [{"kind": "kicker", "text": "Вводная часть презентации о поездке"}]},
                    {"id": "heading", "box": {"x": 0.08, "y": 0.16, "w": 0.50, "h": 0.18}, "items": [{"kind": "heading", "text": "Природа рядом"}]},
                    {"id": "body", "box": {"x": 0.08, "y": 0.36, "w": 0.50, "h": 0.16}, "items": [{"kind": "body", "text": "Короткий маршрут у воды собирает всех без спешки."}]},
                    {"id": "idea", "box": {"x": 0.08, "y": 0.54, "w": 0.20, "h": 0.06}, "items": [{"kind": "label", "text": "Идея 02"}]},
                    {"id": "second", "box": {"x": 0.08, "y": 0.62, "w": 0.50, "h": 0.12}, "items": [{"kind": "heading", "text": "Поезд к морю"}]},
                    {"id": "second-body", "box": {"x": 0.08, "y": 0.76, "w": 0.50, "h": 0.12}, "items": [{"kind": "body", "text": "Окно в вагоне держит ритм поездки."}]},
                ],
            }, _slide("Меню", "Эспрессо и фильтр"), _slide("Дальше", "Напишите нам")],
            fmt="carousel",
            language="ru",
            topic="пять идей для семейного путешествия",
            rewrite=False,
        )
        texts = [str(item.get("text") or "") for group in slides[0]["groups"] for item in group.get("items") or []]
        blob = " ".join(texts + [slides[0]["heading"], slides[0]["about"]])
        self.assertIn("Природа рядом", blob)
        self.assertIn("Короткий маршрут у воды собирает всех без спешки.", blob)
        self.assertNotIn("Вводная часть", blob)
        self.assertNotIn("Идея 02", blob)
        self.assertNotIn("Поезд к морю", blob)
        self.assertNotIn("Окно в вагоне", blob)
        self.assertTrue(orchestrate.is_meta_copy("Вводная часть презентации о пяти идеях"))
        self.assertTrue(orchestrate.is_meta_copy("Первые две идеи включают природу и поезд"))
        self.assertTrue(orchestrate.is_meta_copy("Третья и четвертая идеи предлагают лагерь"))

    def test_keeps_chart_when_copy_is_rewritten(self) -> None:
        slides = orchestrate.run(
            [
                {
                    "heading": "Продажи выросли",
                    "about": "",
                    "groups": [
                        {"id": "heading", "box": {"x": 0.08, "y": 0.10, "w": 0.70, "h": 0.18}, "items": [{"kind": "heading", "text": "Продажи выросли"}]},
                        {"id": "chart", "box": {"x": 0.08, "y": 0.34, "w": 0.70, "h": 0.50}, "items": [{"kind": "chart", "chartType": "bar", "series": [{"label": "Весна", "value": 12}, {"label": "Лето", "value": 18}]}]},
                    ],
                },
                _slide("Каналы", "Сайт и магазин"),
                _slide("Спасибо", "Сверьте цифры с отчётом"),
            ],
            fmt="presentation",
            language="ru",
            topic="продажи 12 и 18",
            rewrite=False,
        )
        chart = next(item for group in slides[0]["groups"] for item in group.get("items") or [] if item.get("kind") == "chart")
        self.assertEqual([point["label"] for point in chart["series"]], ["Весна", "Лето"])
        self.assertEqual(slides[-1]["heading"], "Спасибо")

    def test_code_brief_keeps_code_kind(self) -> None:
        slides = orchestrate.shape_for_brief(
            [{
                "heading": "Пример",
                "about": "def start():\n    return 1",
                "groups": [
                    {"id": "heading", "box": {"x": 0.08, "y": 0.12, "w": 0.8, "h": 0.24}, "items": [{"kind": "heading", "text": "Пример"}]},
                    {"id": "paragraph", "box": {"x": 0.08, "y": 0.42, "w": 0.8, "h": 0.28}, "items": [{"kind": "body", "text": "def start():\n    return 1"}]},
                ],
            }],
            "пример кода на python",
            "presentation",
        )
        kinds = [item.get("kind") for group in slides[0]["groups"] for item in group.get("items") or []]
        self.assertIn("code", kinds)


if __name__ == "__main__":
    unittest.main()
