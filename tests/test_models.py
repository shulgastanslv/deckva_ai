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
        self.assertEqual(models.for_title("threads-hook-copy"), models.for_task("copy"))
        self.assertNotEqual(models.for_task("analyze"), models.for_task("copy"))

    def test_visual_formats_use_gpt_image_and_photos_use_seedream(self) -> None:
        self.assertEqual(models.for_task("astra"), "openai/gpt-6.3-astra")
        self.assertEqual(models.image_for("ad"), "openai/gpt-image-2.6-sunburst")
        self.assertEqual(models.image_for("presentation"), models.for_task("image_text"))
        self.assertEqual(models.image_for("reel"), models.for_task("image_text"))
        self.assertEqual(models.image_for("image"), "bytedance-seed/seedream-5-5")
        self.assertEqual(models.for_task("video"), "bytedance/seedance-2.6")

    def test_explicit_model_wins(self) -> None:
        self.assertEqual(models.for_title("editorial-carousel", "custom/model"), "custom/model")


if __name__ == "__main__":
    unittest.main()
