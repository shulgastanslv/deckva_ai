from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(ROOT))

import files


class FileBriefTests(unittest.TestCase):
    def test_csv_facts_and_presentation_hint(self) -> None:
        digest = files.read_files([
            {"name": "sales.csv", "text": "month,leads\nJan,12\nFeb,18\nMar,9\n"}
        ])
        self.assertEqual(digest["files"][0]["kind"], "table")
        self.assertGreaterEqual(digest["files"][0]["rows"], 3)
        formats = files.suggest_formats(digest, "сделай дизайн по этим данным")
        self.assertEqual(formats[0]["format"], "presentation")

    def test_text_file_keeps_facts(self) -> None:
        digest = files.read_files([
            {"name": "offer.txt", "text": "Курс стартует в марте.\nЦена указана в анкете."}
        ])
        self.assertTrue(any("марте" in fact for fact in digest["facts"]))


if __name__ == "__main__":
    unittest.main()
