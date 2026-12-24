from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from fastapi import HTTPException

ROOT = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(ROOT))

import media


class ImageErrorTests(unittest.TestCase):
    def test_forbidden_response_keeps_openrouter_message(self) -> None:
        response = Mock()
        response.status_code = 403
        response.reason = "Forbidden"
        response.json.return_value = {
            "error": {
                "code": 403,
                "message": "Key limit exceeded",
                "metadata": {"limit_source": "openrouter_key_limit"},
            }
        }
        with patch("media.config.openrouter_headers", return_value={}), patch(
            "media.requests.post", return_value=response
        ):
            with self.assertRaises(HTTPException) as raised:
                media.generate_image("coffee cup", model="bytedance-seed/seedream-5-5")
        self.assertIn("Key limit exceeded", str(raised.exception.detail))
        self.assertIn("openrouter_key_limit", str(raised.exception.detail))
        self.assertNotIn("403 Client Error", str(raised.exception.detail))


if __name__ == "__main__":
    unittest.main()
