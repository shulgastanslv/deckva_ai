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
import humanize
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
    def test_model_can_skip_questions(self) -> None:
        with patch("analyze.llm.chat_json", return_value={"ready_to_generate": True, "message": "ok"}):
            result = analyze.analyze("Кофе дома для новичков: хранение и помол", language="ru")
        self.assertTrue(result["ready_to_generate"])
        self.assertEqual(result["questions"], [])

    def test_does_not_stop_after_four_answers(self) -> None:
        answers = ["a1", "a2", "a3", "a4"]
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
            result = analyze.analyze("кофе", language="ru", answers=answers)
        self.assertFalse(result["ready_to_generate"])
        self.assertEqual(result["field"], "offer")

    def test_pasted_copy_skips_llm(self) -> None:
        with patch("analyze.llm.chat_json") as mocked:
            result = analyze.analyze("1. Первый слайд\n2. Второй слайд", language="ru")
        mocked.assert_not_called()
        self.assertTrue(result["ready_to_generate"])


class HumanizeTests(unittest.TestCase):
    def test_flags_ai_voice_and_review(self) -> None:
        report = humanize.scan_text(
            "В современном мире этот крем лучше чем у конкурентов и лечит кожу на 90%",
            source="крем для рук",
        )
        self.assertIn("ai_voice", report["flags"])
        self.assertIn("unverified_numbers", report["flags"])
        self.assertIn("medical", report["human_review"])
        self.assertIn("competitor", report["human_review"])

    def test_locked_copy_is_not_rewritten(self) -> None:
        content = {"meta": {}, "slides": [{"heading": "Мой текст", "about": "Как есть"}]}
        with patch("humanize.llm.chat_json") as mocked:
            result = humanize.humanize_content(
                content,
                source_text="Мой текст",
                language="ru",
                lock_copy=True,
            )
        mocked.assert_not_called()
        self.assertEqual(result["slides"][0]["heading"], "Мой текст")
        self.assertTrue(result["meta"]["humanize"]["locked_copy"])
        self.assertTrue(result["meta"]["humanize"]["slots"])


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
