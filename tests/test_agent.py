from __future__ import annotations

import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(ROOT))

import analyze
import brief
import intent
import jobs
import language


class LanguageTests(unittest.TestCase):
    def test_russian_query_stays_russian(self) -> None:
        self.assertEqual(language.resolve_language("Сделай карусель про кофе", "en"), "ru")

    def test_english_query_overrides_default(self) -> None:
        self.assertEqual(language.resolve_language("Make a carousel about coffee", "ru"), "en")

    def test_ukrainian_markers(self) -> None:
        self.assertEqual(language.detect_language("Зроби карусель про каву"), "uk")

    def test_answer_sets_generation_language(self) -> None:
        self.assertEqual(language.from_answers(["language=English"]), "en")
        self.assertEqual(language.explicit_in_text("Сделай карусель на английском"), "en")


class IntentTests(unittest.TestCase):
    def test_parse_numbered_slides(self) -> None:
        slides = intent.parse_user_copy("1. Хук про кофе\nЗерно лучше молоть утром\n2. Хранение\nДержи пачку закрытой")
        self.assertEqual(len(slides), 2)
        self.assertEqual(slides[0]["heading"], "Хук про кофе")
        self.assertIn("молоть", slides[0]["about"])

    def test_guess_reel(self) -> None:
        self.assertEqual(intent.guess_format("Сними рилс про обжарку"), "reel")

    def test_pasted_copy_is_complete(self) -> None:
        self.assertTrue(brief.can_skip_questions("Слайд 1: Хук\nСлайд 2: Вывод", [], None))


class AnalyzeTests(unittest.TestCase):
    def test_asks_language_first(self) -> None:
        with patch("analyze.llm.chat_json") as mocked:
            result = analyze.analyze("Сделай карусель про кофе", language="ru", fmt="carousel")
        mocked.assert_not_called()
        self.assertFalse(result["ready_to_generate"])
        self.assertEqual(result["field"], "language")
        self.assertIn("Русский", result["suggestions"])

    def test_asks_slide_count_for_carousel(self) -> None:
        with patch("analyze.llm.chat_json") as mocked:
            result = analyze.analyze(
                "Сделай карусель про кофе",
                language="ru",
                answers=["language=Русский"],
                fmt="carousel",
            )
        mocked.assert_not_called()
        self.assertEqual(result["field"], "slides_count")
        self.assertIn("4", result["suggestions"])
        self.assertIn("6", result["suggestions"])

    def test_asks_numbering_and_defaults_to_off(self) -> None:
        with patch("analyze.llm.chat_json") as mocked:
            asked = analyze.analyze(
                "Сделай презентацию про кофе",
                language="ru",
                answers=["language=Русский", "slides_count=8"],
                fmt="presentation",
            )
        mocked.assert_not_called()
        self.assertEqual(asked["field"], "numbering")
        self.assertIn("Да", asked["suggestions"])
        self.assertIsNone(analyze.parse_numbering(["language=Русский", "slides_count=8"]))
        self.assertFalse(analyze.parse_numbering(["numbering=Нет"]))
        self.assertTrue(analyze.parse_numbering(["numbering=Да"]))

    def test_model_can_skip_questions(self) -> None:
        with patch("analyze.llm.chat_json", return_value={"ready_to_generate": True, "message": "ok"}):
            result = analyze.analyze(
                "Кофе дома для новичков: хранение и помол",
                language="ru",
                answers=["language=Русский", "slides_count=6", "numbering=Нет"],
                fmt="carousel",
            )
        self.assertTrue(result["ready_to_generate"])
        self.assertEqual(result["questions"], [])

    def test_does_not_stop_after_four_answers(self) -> None:
        answers = ["language=Русский", "slides_count=6", "numbering=Нет", "a1", "a2", "a3", "a4"]
        with patch(
            "analyze.llm.chat_json",
            return_value={
                "ready_to_generate": False,
                "message": "Какой оффер?",
                "field": "offer",
                "suggestions": ["курс", "консультация"],
                "questions": ["offer"],
            },
        ):
            result = analyze.analyze("кофе", language="ru", answers=answers, fmt="carousel")
        self.assertFalse(result["ready_to_generate"])
        self.assertEqual(result["field"], "offer")

    def test_pasted_copy_asks_language_then_skips_llm(self) -> None:
        with patch("analyze.llm.chat_json") as mocked:
            first = analyze.analyze("1. Первый слайд\n2. Второй слайд", language="ru", fmt="carousel")
            numbering = analyze.analyze(
                "1. Первый слайд\n2. Второй слайд",
                language="ru",
                answers=["language=Русский"],
                fmt="carousel",
            )
            ready = analyze.analyze(
                "1. Первый слайд\n2. Второй слайд",
                language="ru",
                answers=["language=Русский", "numbering=Нет"],
                fmt="carousel",
            )
        mocked.assert_not_called()
        self.assertEqual(first["field"], "language")
        self.assertEqual(numbering["field"], "numbering")
        self.assertTrue(ready["ready_to_generate"])


class JobQueueTests(unittest.TestCase):
    def test_queue_runs_job(self) -> None:
        def runner(payload: dict) -> dict:
            return {"echo": payload.get("prompt")}

        accepted = jobs.submit("agent", {"prompt": "кофе"}, runner)
        self.assertIn(accepted["status"], {"queued", "running", "done"})
        deadline = time.time() + 3
        current = accepted
        while time.time() < deadline:
            current = jobs.get(accepted["id"]) or current
            if current["status"] in {"done", "error"}:
                break
            time.sleep(0.05)
        self.assertEqual(current["status"], "done")
        self.assertEqual(current["result"]["echo"], "кофе")


if __name__ == "__main__":
    unittest.main()
