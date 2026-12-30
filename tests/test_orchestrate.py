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
        last = f"{slides[-1]['heading']} {slides[-1]['about']}"
        self.assertTrue(orchestrate._CTA.search(last))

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


if __name__ == "__main__":
    unittest.main()
