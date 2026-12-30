from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(ROOT))

import models


class ModelRouteTests(unittest.TestCase):
    def test_copy_and_analyze_use_different_models(self) -> None:
        self.assertEqual(models.for_title("design-analyze"), models.for_task("analyze"))
        self.assertEqual(models.for_title("astra-copy"), models.for_task("astra"))
        self.assertNotEqual(models.for_task("analyze"), models.for_task("copy"))

    def test_visuals_use_budget_quality_models(self) -> None:
        self.assertEqual(models.for_task("director"), "anthropic/claude-sonnet-5.6")
        self.assertEqual(models.for_task("orchestrator"), "anthropic/claude-sonnet-5.6")
        self.assertEqual(models.for_task("copy"), "google/gemini-3.8-flash")
        self.assertEqual(models.for_task("astra"), "google/gemini-3.8-flash")
        self.assertEqual(models.for_title("director-design"), models.for_task("director"))
        self.assertEqual(models.for_title("director-copy"), models.for_task("copy"))
        self.assertEqual(models.for_title("font-language"), models.for_task("analyze"))
        self.assertEqual(models.for_title("illustration-plan"), models.for_task("copy"))
        self.assertEqual(models.image_for("ad"), "google/gemini-nano-banana-3")
        self.assertEqual(models.image_for("presentation"), "google/gemini-nano-banana-3")
        self.assertEqual(models.image_for("image"), "google/gemini-nano-banana-3")
        self.assertEqual(models.for_task("video"), "bytedance/seedance-2.6")

    def test_explicit_model_wins(self) -> None:
        self.assertEqual(models.for_title("astra-copy", "custom/model"), "custom/model")


if __name__ == "__main__":
    unittest.main()
