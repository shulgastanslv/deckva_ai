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
                media.generate_image("coffee cup", model="google/gemini-nano-banana-3")
        self.assertIn("Key limit exceeded", str(raised.exception.detail))
        self.assertIn("openrouter_key_limit", str(raised.exception.detail))
        self.assertNotIn("403 Client Error", str(raised.exception.detail))

    def test_region_block_retries_nano_banana_fast(self) -> None:
        blocked = Mock()
        blocked.status_code = 403
        blocked.reason = "Forbidden"
        blocked.json.return_value = {"error": {"message": "Country, region, or territory not supported"}}
        ok = Mock()
        ok.status_code = 200
        ok.json.return_value = {"data": [{"url": "https://example.com/frame.png"}]}
        with patch("media.config.openrouter_headers", return_value={}), patch(
            "media.requests.post", side_effect=[blocked, ok]
        ) as posted:
            result = media.generate_image("ad frame", model="google/gemini-nano-banana-3", quality="high")
        self.assertEqual(result["model"], "google/gemini-nano-banana-2.1")
        self.assertEqual(posted.call_args_list[1].kwargs["json"]["model"], "google/gemini-nano-banana-2.1")
        self.assertNotIn("quality", posted.call_args_list[1].kwargs["json"])


if __name__ == "__main__":
    unittest.main()
