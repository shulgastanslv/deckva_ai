import unittest

import brief


class BriefTests(unittest.TestCase):
    def test_first_question(self):
        out = brief.analyze("утренние ритуалы", language="ru", answers=[])
        self.assertFalse(out["ready_to_generate"])
        self.assertEqual(out["field"], "slides_count")
        self.assertIn("6", out["suggestions"])
        self.assertEqual(out["questions"][0], "slides_count")

    def test_full_flow(self):
        answers = ["6", "@studio", "нет", "→", "спокойный"]
        out = brief.analyze("тема", language="ru", answers=answers)
        self.assertTrue(out["ready_to_generate"])
        self.assertIsNone(out["field"])
        b = out["brief"]
        self.assertEqual(b["slides_count"], 6)
        self.assertEqual(b["brand"], "@studio")
        self.assertFalse(b["show_counter"])
        self.assertTrue(b["show_arrow"])
        self.assertEqual(b["arrow"], "→")

    def test_kv_answers(self):
        answers = [
            "slides_count=5",
            "brand=без brand",
            "counter=да",
            "next=без стрелки",
            "tone=дерзкий",
        ]
        out = brief.analyze("x", answers=answers)
        self.assertTrue(out["ready_to_generate"])
        b = out["brief"]
        self.assertEqual(b["slides_count"], 5)
        self.assertFalse(b["show_brand"])
        self.assertTrue(b["show_counter"])
        self.assertFalse(b["show_arrow"])
        self.assertEqual(b["tone"], "дерзкий")

    def test_apply_meta(self):
        meta = brief.apply_brief_to_meta(
            {"brand": "x", "arrow": "→"},
            {
                "slides_count": 5,
                "show_brand": False,
                "brand": None,
                "show_counter": True,
                "show_arrow": False,
                "arrow": "",
                "tone": "спокойный",
            },
        )
        self.assertEqual(meta["brand"], "")
        self.assertEqual(meta["arrow"], "")
        self.assertFalse(meta["showBrand"])
        self.assertFalse(meta["showArrow"])


if __name__ == "__main__":
    unittest.main()
