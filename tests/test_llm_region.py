from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(ROOT))

import llm


class ChatRegionTests(unittest.TestCase):
    def test_region_block_retries_copy_model(self) -> None:
        blocked = Mock()
        blocked.status_code = 403
        blocked.reason = "Forbidden"
        blocked.json.return_value = {"error": {"message": "Country, region, or territory not supported"}}
        ok = Mock()
        ok.status_code = 200
        ok.json.return_value = {"choices": [{"message": {"content": '{"title":"ok"}'}}]}
        with patch("llm.config.openrouter_headers", return_value={}), patch(
            "llm.requests.post", side_effect=[blocked, ok]
        ) as posted:
            result = llm.chat_json(system="s", user="u", title="astra-copy", model="anthropic/claude-sonnet-5.6")
        self.assertEqual(result["title"], "ok")
        self.assertEqual(posted.call_args_list[1].kwargs["json"]["model"], "google/gemini-3.8-flash")

    def test_json_parser_keeps_first_object_when_model_adds_extra_data(self) -> None:
        payload = '{"title":"Кофе","slides":[{"layout":"cover"}]} leftover notes'
        parsed = llm._parse_json_object(payload)
        self.assertEqual(parsed["title"], "Кофе")
        self.assertEqual(parsed["slides"][0]["layout"], "cover")

    def test_json_parser_reads_object_after_prose(self) -> None:
        parsed = llm._parse_json_object('Here is the plan:\n{"title":"Deck","style":"swiss"}')
        self.assertEqual(parsed["style"], "swiss")


if __name__ == "__main__":
    unittest.main()
