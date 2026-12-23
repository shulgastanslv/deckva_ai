from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(ROOT))

import brief


BRIEF = """сделай 6 слайдов и с текстом на каждом слайде
на 1 - Первый текст
на 2 - Второй текст
без ста
"""


class BriefLockTests(unittest.TestCase):
    def test_reads_slide_lines_count_and_no_stats(self) -> None:
        locked = brief.lock(BRIEF)
        self.assertEqual(locked["slides_count"], 6)
        self.assertEqual(locked["slides"][0]["heading"], "Первый текст")
        self.assertEqual(locked["slides"][1]["heading"], "Второй текст")
        self.assertTrue(locked["no_stats"])
        self.assertTrue(locked["text_on_every_slide"])

    def test_apply_keeps_user_text_and_fills_six_slides(self) -> None:
        locked = brief.lock(BRIEF)
        data = {
            "slides": [
                {"heading": "Другой хук", "about": "Рост на 40%"},
                {"heading": "Чужой текст", "about": "Ещё"},
                {"heading": "Третий", "about": "Смысл"},
            ]
        }
        fixed = brief.apply(data, locked)
        self.assertEqual(len(fixed["slides"]), 6)
        self.assertEqual(fixed["slides"][0]["heading"], "Первый текст")
        self.assertEqual(fixed["slides"][1]["heading"], "Второй текст")
        self.assertTrue(all(str(slide.get("heading") or slide.get("about") or "").strip() for slide in fixed["slides"]))
        self.assertNotIn("%", fixed["slides"][2]["about"])
        report = brief.check(fixed, locked)
        self.assertTrue(report["ok"])


if __name__ == "__main__":
    unittest.main()
