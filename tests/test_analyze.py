import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

import analyze


class AnalyzeBriefTests(unittest.TestCase):
    def test_ready_topic_asks_nothing(self):
        with patch.object(
            analyze.llm,
            "chat_json",
            return_value={
                "message": "Можно генерировать карусель.",
                "suggestions": [],
                "field": "",
                "questions": [],
                "ready_to_generate": True,
            },
        ) as chat:
            result = analyze.analyze("утренний свет на озере, 4 кадра", "ru")
        chat.assert_called_once()
        self.assertTrue(result["ready_to_generate"])
        self.assertEqual(result["questions"], [])
        self.assertIsNone(result["field"])

    def test_model_can_ask_one_question(self):
        with patch.object(
            analyze.llm,
            "chat_json",
            return_value={
                "message": "Для кого эта карусель?",
                "suggestions": ["для клиентов", "для команды"],
                "field": "audience",
                "questions": ["audience"],
                "ready_to_generate": False,
            },
        ):
            result = analyze.analyze("кофейня", "ru")
        self.assertFalse(result["ready_to_generate"])
        self.assertEqual(result["field"], "audience")
        self.assertEqual(result["message"], "Для кого эта карусель?")

    def test_stops_at_four_answers_without_calling_model(self):
        with patch.object(analyze.llm, "chat_json") as chat:
            result = analyze.analyze(
                "кофейня",
                "ru",
                answers=["a=1", "b=2", "c=3", "d=4"],
            )
        chat.assert_not_called()
        self.assertTrue(result["ready_to_generate"])

    def test_empty_question_payload_is_ready(self):
        with patch.object(
            analyze.llm,
            "chat_json",
            return_value={
                "message": "",
                "suggestions": [],
                "field": "",
                "questions": [],
                "ready_to_generate": False,
            },
        ):
            result = analyze.analyze("тишина у озера", "ru")
        self.assertTrue(result["ready_to_generate"])
