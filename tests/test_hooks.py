from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(ROOT))

import hooks
import humanize


class HookScoreTests(unittest.TestCase):
    def test_label_is_not_a_hook(self) -> None:
        report = hooks.score_hook("Советы")
        self.assertFalse(report["ok"])
        self.assertIn("label_not_hook", report["issues"])

    def test_specific_problem_hook_passes(self) -> None:
        report = hooks.score_hook("Если крем перестает работать к обеду, проверь эти 3 шага")
        self.assertTrue(report["ok"])

    def test_choose_checklist_from_brief(self) -> None:
        self.assertEqual(hooks.choose_archetype("Перед публикацией проверь эти пункты"), "checklist")


class PlainMeaningTests(unittest.TestCase):
    def test_plainify_keeps_a_full_sentence(self) -> None:
        source = "If your cream stops working by lunch, check the layer under it before you buy a new one."
        text = humanize.plainify(source, "en")
        self.assertIn("check the layer", text)
        self.assertGreater(len(text.split()), 12)


class HookRewriteTests(unittest.TestCase):
    def test_weak_hook_is_rewritten(self) -> None:
        content = {
            "meta": {},
            "slides": [
                {"heading": "Советы", "about": "Про кофе"},
                {"heading": "Шаг", "about": "Сделай так"},
            ],
        }
        with patch(
            "hooks.llm.chat_json",
            return_value={
                "slides": [
                    {"heading": "Если кофе горчит к обеду, проверь помол", "about": "Слишком мелкий помол дает горечь."},
                    {"heading": "Сначала помол", "about": "Мели чуть крупнее и сравни вкус."},
                ]
            },
        ):
            result = hooks.apply_copy(
                content,
                topic="кофе горчит",
                language="ru",
                fmt="carousel",
                lock_copy=False,
            )
        self.assertEqual(result["slides"][0]["heading"], "Если кофе горчит к обеду, проверь помол")
        self.assertTrue(result["meta"]["hook"]["rewritten"])


if __name__ == "__main__":
    unittest.main()
