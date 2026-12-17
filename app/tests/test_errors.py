# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import unittest
from unittest.mock import MagicMock

from errors import AppError, bad_request, from_http_error


class AppErrorTests(unittest.TestCase):
    def test_to_dict_shape(self) -> None:
        err = bad_request(
            "TOPIC_EMPTY",
            "topic не задан.",
            stage="generate.validate",
            hint="Передайте topic.",
            field="topic",
        )
        payload = err.to_dict(request_id="abc123")
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"]["code"], "TOPIC_EMPTY")
        self.assertEqual(payload["error"]["stage"], "generate.validate")
        self.assertEqual(payload["error"]["request_id"], "abc123")
        self.assertEqual(payload["error"]["hint"], "Передайте topic.")
        self.assertEqual(payload["error"]["details"]["field"], "topic")

    def test_from_http_timeout(self) -> None:
        import requests

        exc = requests.Timeout("timed out")
        err = from_http_error(exc, stage="generate.llm", service="openrouter")
        self.assertEqual(err.code, "OPENROUTER_TIMEOUT")
        self.assertEqual(err.status_code, 504)
        self.assertEqual(err.stage, "generate.llm")

    def test_from_http_status(self) -> None:
        import requests

        resp = MagicMock()
        resp.status_code = 401
        resp.text = "invalid key"
        resp.json.side_effect = ValueError("not json")
        exc = requests.HTTPError("401", response=resp)
        err = from_http_error(exc, stage="generate.llm", service="openrouter")
        self.assertEqual(err.code, "OPENROUTER_HTTP_401")
        self.assertIn("токен", (err.hint or "").lower())
        self.assertEqual(err.details.get("upstream_body"), "invalid key")

    def test_from_http_openrouter_provider_location(self) -> None:
        import requests

        body = {
            "error": {
                "message": "Provider returned error",
                "code": 400,
                "metadata": {
                    "raw": (
                        "{\n  'error': {\n    'code': 400,\n"
                        "    'message': 'User location is not supported for the API use.',\n"
                        "    'status': 'FAILED_PRECONDITION'\n  }\n}\n"
                    ),
                    "provider_name": "Google AI Studio",
                },
            }
        }
        resp = MagicMock()
        resp.status_code = 400
        resp.text = json.dumps(body)
        resp.json.return_value = body
        exc = requests.HTTPError("400", response=resp)
        err = from_http_error(exc, stage="llm.chat", service="openrouter")
        self.assertEqual(err.code, "OPENROUTER_HTTP_400")
        self.assertIn("location is not supported", err.message.lower())
        self.assertIn("регион", (err.hint or "").lower())
        self.assertEqual(err.details.get("provider"), "Google AI Studio")

    def test_log_fields_json_serializable(self) -> None:
        err = AppError(
            "X",
            "msg",
            stage="s",
            status_code=500,
            cause=ValueError("boom"),
            details={"n": 1},
        )
        raw = json.dumps(err.log_fields(), ensure_ascii=False)
        self.assertIn("boom", raw)


if __name__ == "__main__":
    unittest.main()
