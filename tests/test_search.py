import io
import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi import HTTPException
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

import engine
import search


def block(n, title="Forest"):
    return {
        "type": "Image", "visibility": "public", "title": title,
        "image": {
            "width": 1080, "height": 1350, "content_type": "image/jpeg",
            "large": {"src": f"https://images.are.na/{n}"},
            "small": {"src": f"https://images.are.na/preview-{n}"},
        },
    }


class SearchTests(unittest.TestCase):
    def test_scene_over_headline_and_negative_terms(self):
        queries = search.build_arena_queries(
            "Как начать день", image_prompt="Misty forest, without signs or text",
            queries=["misty forest aesthetic", "misty forest", "pine trees without words"],
        )
        self.assertEqual(queries[:2], ["misty forest", "pine trees"])
        self.assertEqual(len(queries), len(set(queries)))
        self.assertIn("лес", search.build_arena_queries("зимний лес")[0])
        self.assertEqual(search.build_arena_queries("title", image_prompt="Pine forest, no text")[0], "pine forest")

    def test_metadata_and_private_content(self):
        for title in ("forest_poster.jpg", "Screen Shot 12", "Misty forest painting", "Лес — афиша"):
            self.assertIsNone(search._candidate(block(1, title), 0))
        self.assertIsNone(search._candidate(dict(block(1), visibility="private"), 0))
        tiny = block(1)
        tiny["image"]["width"] = 150
        self.assertIsNone(search._candidate(tiny, 0))
        other = block(1)
        other["image"]["large"]["src"] = "https://example.org/test"
        self.assertIsNone(search._candidate(other, 0))

    @patch("search.requests.get")
    def test_jpeg_thumbnail_is_sanitized_without_bearer(self, get):
        buf = io.BytesIO()
        Image.new("RGB", (360, 480), "navy").save(buf, "JPEG")
        response = get.return_value.__enter__.return_value
        response.status_code = 200
        response.iter_content.return_value = [buf.getvalue()]
        encoded, fingerprint = search._preview(search._candidate(block(1), 0))
        self.assertTrue(encoded.startswith("/9j/"))
        self.assertIsInstance(fingerprint, int)
        self.assertNotIn("headers", get.call_args.kwargs)
        self.assertFalse(get.call_args.kwargs["allow_redirects"])
        response.iter_content.return_value = [b"not an image"]
        self.assertIsNone(search._preview(search._candidate(block(1), 0)))

    @patch("search.llm.chat_json")
    @patch("search._preview")
    @patch("search.requests.get")
    def test_russian_brief_ranked_by_pixels_not_first_url(self, get, preview, chat):
        get.return_value.json.return_value = {"data": [block(1), block(2), block(3), block(4)]}
        preview.side_effect = [("aaa", 0), ("bbb", 255), ("near duplicate", 254)]
        good = {"id": 2, "photo": True, "text": False, "relevant": True}
        chat.side_effect = [
            {"queries": ["forest fog", "forest photography"]},
            {"selected": [dict(good, id=1, text=True), dict(good, id=77), good, good]},
        ]
        result = search.search_arena_for_images(
            "Рассвет в лесу", count=4, bearer_token="test", max_workers=1,
            exclude_urls={"https://images.are.na/4"},
        )
        self.assertEqual(result, ["https://images.are.na/2"])
        self.assertIn("Рассвет", chat.call_args_list[0].kwargs["user"])
        parts = chat.call_args.kwargs["user"]
        self.assertEqual(sum(p["type"] == "image_url" for p in parts), 2)
        self.assertEqual(get.call_args_list[0].kwargs["params"]["query"], "forest fog")

    @patch("search.llm.chat_json")
    @patch("search._preview", return_value=("jpeg", 17))
    @patch("search.requests.get")
    def test_no_unverified_fallback(self, get, preview, chat):
        get.return_value.json.return_value = {"data": [block(1)]}
        for verdict in ([], [{"id": 1}], [{"id": 1, "text": False, "photo": False, "relevant": True}]):
            chat.return_value = {"selected": verdict}
            self.assertEqual(search.search_arena_for_images("лес", bearer_token="test", queries=["forest"]), [])
        chat.return_value = {}
        with self.assertRaises(HTTPException):
            search.search_arena_for_images("лес", bearer_token="test", queries=["forest"])
        get.side_effect = search.requests.Timeout()
        with self.assertRaises(HTTPException):
            search.search_arena_for_images("лес", bearer_token="test", queries=["forest"])

    @patch("engine.config.optional_env", return_value="test")
    @patch("engine.search_arena_for_images")
    def test_grid_exclusions_and_user_assets(self, lookup, token):
        data = {"meta": {"style": "s_checklist"}, "slides": [{"mode": "A"}, {"mode": "A"}, {"mode": "B"}]}
        lookup.side_effect = [["first", "second", "third", "fourth"], []]
        first, second, _ = engine.attach_images(data)["slides"]
        self.assertEqual(first["imageUrls"], ["second", "third", "fourth"])
        self.assertEqual(lookup.call_args.kwargs["count"], 4)
        self.assertIn("first", lookup.call_args.kwargs["exclude_urls"])
        self.assertEqual(second["mode"], "B")
        custom = engine.attach_images({"slides": [{"mode": "A"}]}, assets=["my-photo"])
        self.assertEqual(custom["slides"][0]["imageUrl"], "my-photo")
        self.assertEqual(lookup.call_count, 2)

    @patch("engine.config.optional_env", return_value="test")
    @patch("engine.search_arena_for_images")
    @patch("engine.generate")
    def test_generation_exports_every_slide_despite_photo_errors(self, generate, lookup, token):
        slides = [
            {"mode": "A", "heading": f"Кадр {i}", "about": "Подпись", "imagePrompt": "pine forest"}
            for i in range(6)
        ]
        slides[-1].pop("imagePrompt")
        generate.return_value = {"slides": slides}
        lookup.side_effect = [
            ["first"], HTTPException(502, "Vision unavailable"), search.requests.Timeout(), [], ["last"],
        ]
        with TemporaryDirectory() as root, self.assertLogs("engine", level="WARNING"):
            result = engine.run("Лес", style_name="s_mood", slides_count=6, out_root=Path(root))
            saved = json.loads(Path(result["fabric_path"]).read_text(encoding="utf-8"))
        generate.assert_called_once()
        self.assertEqual(lookup.call_count, 5)
        self.assertEqual([s["mode"] for s in slides], ["A", "B", "B", "B", "A", "B"])
        self.assertEqual(len(saved["slides"]), 6)
        for i, frame in enumerate(saved["slides"]):
            objects = {o["id"]: o for o in frame["objects"]}
            self.assertEqual(objects["heading"]["text"], f"Кадр {i}")
            self.assertEqual(objects["paragraph"]["text"], "Подпись")
            if i in (0, 4):
                self.assertEqual(objects["image"]["src"], "first" if i == 0 else "last")
            else:
                self.assertNotIn("image", objects)
                self.assertFalse({"imagePrompt", "photoKind", "arenaQueries"} & slides[i].keys())

    @patch("engine.logos.fetch_logo", return_value="data:image/svg+xml;base64,aaa")
    def test_dev_tools_attach_tool_logos(self, fetch):
        data = {
            "meta": {"style": "s_dev_tools", "palette": {"text": "#E7F6FF"}},
            "slides": [
                {"mode": "B", "heading": "Для кого"},
                {"mode": "A", "heading": "GitHub", "url": "https://github.com"},
                {"mode": "B", "heading": "Финал"},
            ],
        }
        slides = engine.attach_images(data)["slides"]
        fetch.assert_called_once_with("https://github.com", color="#E7F6FF")
        self.assertEqual(slides[1]["imageUrl"], "data:image/svg+xml;base64,aaa")
        self.assertEqual(slides[0]["mode"], "B")
        self.assertEqual(slides[2]["mode"], "B")

    @patch("engine.config.optional_env", return_value=None)
    @patch("engine.search_arena_for_images")
    def test_missing_token_keeps_existing_photos_and_text(self, lookup, token):
        data = {"slides": [{"mode": "A", "imageUrl": "existing"}, {"mode": "A", "heading": "Лес"}]}
        with self.assertLogs("engine", level="WARNING"):
            slides = engine.attach_images(data)["slides"]
        lookup.assert_not_called()
        self.assertEqual(slides[0]["imageUrl"], "existing")
        self.assertEqual(slides[1], {"mode": "B", "heading": "Лес"})
