import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

import config
import media


class ImageModelTests(unittest.TestCase):
    def test_defaults_are_flux_klein(self) -> None:
        self.assertEqual(config.ROUTES["image"], "black-forest-labs/flux-3-image-klein")
        self.assertEqual(config.ROUTES["image_fast"], "black-forest-labs/flux.2-klein-4b")
        self.assertNotIn("nano-banana", config.ROUTES["image"])
        self.assertNotIn("nano-banana", "".join(media.KNOWN_IMAGE_MODELS))

    def test_primary_request_uses_1k_png(self) -> None:
        captured: dict = {}

        def fake_post(body: dict) -> dict:
            captured.update(body)
            return {"data": [{"url": "https://example.com/a.png"}]}

        with patch.object(media, "_post_image", side_effect=fake_post):
            result = media.generate_image("ceramic cup", resolution="1K")
        self.assertEqual(result["model"], "black-forest-labs/flux-3-image-klein")
        self.assertEqual(captured["model"], "black-forest-labs/flux-3-image-klein")
        self.assertEqual(captured["resolution"], "1K")
        self.assertEqual(captured["output_format"], "png")

    def test_fallback_drops_unsupported_resolution(self) -> None:
        bodies: list[dict] = []

        def fake_post(body: dict) -> dict:
            bodies.append(dict(body))
            if len(bodies) == 1:
                raise HTTPException(status_code=502, detail="OpenRouter: not available in your region")
            return {"data": [{"b64_json": "abc"}]}

        with patch.object(media, "_post_image", side_effect=fake_post):
            result = media.generate_image("ceramic cup", resolution="1K")
        self.assertEqual(result["model"], "black-forest-labs/flux.2-klein-4b")
        self.assertEqual(bodies[1]["model"], "black-forest-labs/flux.2-klein-4b")
        self.assertNotIn("resolution", bodies[1])
        self.assertEqual(bodies[1]["output_format"], "png")


if __name__ == "__main__":
    unittest.main()
