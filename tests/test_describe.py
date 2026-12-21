import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

import describe


PNG = (
    "data:image/png;base64,"
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


class DescribeTests(unittest.TestCase):
    def test_rejects_non_image(self):
        with self.assertRaises(HTTPException) as raised:
            describe.describe_image("https://example.com/a.png")
        self.assertEqual(raised.exception.status_code, 400)

    def test_shapes_openrouter_copy(self):
        with patch.object(
            describe.llm,
            "chat_json",
            return_value={
                "title": "Blue mug",
                "description": "A blue mug on a table.",
                "details": "Ceramic, soft light, no text.",
            },
        ) as chat:
            copy = describe.describe_image(PNG, name="mug.png", language="en")
        self.assertEqual(copy["title"], "Blue mug")
        self.assertEqual(copy["description"], "A blue mug on a table.")
        self.assertIn("Ceramic", copy["details"])
        self.assertEqual(chat.call_args.kwargs["model"], describe.config.OPENROUTER_VISION_MODEL)
