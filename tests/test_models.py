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

    def test_ad_images_use_text_capable_model(self) -> None:
        self.assertEqual(models.image_for("ad"), models.for_task("image_text"))
        self.assertEqual(models.image_for("carousel"), models.for_task("image"))

    def test_explicit_model_wins(self) -> None:
        self.assertEqual(models.for_title("editorial-carousel", "custom/model"), "custom/model")


if __name__ == "__main__":
    unittest.main()
