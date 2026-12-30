from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(ROOT))

import search


def _block(url: str, title: str = "rabbit photo") -> dict:
    return {
        "type": "Image",
        "visibility": "public",
        "state": "available",
        "title": title,
        "image": {
            "content_type": "image/jpeg",
            "width": 1200,
            "height": 1500,
            "src": url,
            "large": {"src": url, "src_2x": url},
            "medium": {"src": url, "src_2x": url},
        },
    }


class ArenaQueryTests(unittest.TestCase):
    def test_topic_always_builds_searchable_queries(self) -> None:
        queries = search.build_arena_queries("кролик у забора", heading="Кто там у забора?", image_prompt="rabbit by wooden fence")
        self.assertTrue(queries)
        self.assertTrue(any("rabbit" in query or "fence" in query for query in queries))

    def test_empty_topic_falls_back_to_photo(self) -> None:
        self.assertEqual(search.build_arena_queries(""), ["photo"])


class ArenaSearchTests(unittest.TestCase):
    def test_search_returns_arena_urls_without_vision(self) -> None:
        class FakeResponse:
            def raise_for_status(self) -> None:
                return None

            def json(self) -> dict:
                return {"data": [_block("https://d2w9rnfcy7mm78.cloudfront.net/1/original.jpg")]}

        with patch("search.requests.get", return_value=FakeResponse()):
            found = search.search_arena_for_images(
                "rabbit",
                1,
                bearer_token="token",
                image_prompt="rabbit by wooden fence",
            )
        self.assertEqual(found, ["https://d2w9rnfcy7mm78.cloudfront.net/1/original.jpg"])

    def test_empty_specific_search_falls_back_to_photo(self) -> None:
        class FakeResponse:
            def __init__(self, query: str) -> None:
                self.query = query

            def raise_for_status(self) -> None:
                return None

            def json(self) -> dict:
                if self.query in {"photo", "*"}:
                    return {"data": [_block("https://images.are.na/fallback.jpg", title="street")]}
                return {"data": []}

        def fake_get(url: str, headers: dict, params: dict, timeout: tuple) -> FakeResponse:
            del url, headers, timeout
            return FakeResponse(str(params.get("query") or ""))

        with patch("search.requests.get", side_effect=fake_get):
            found = search.search_arena_for_images("zzzz-no-hit", 1, bearer_token="token")
        self.assertEqual(found, ["https://images.are.na/fallback.jpg"])

    def test_fallback_rejects_screenshots_and_book_pages(self) -> None:
        class FakeResponse:
            def raise_for_status(self) -> None:
                return None

            def json(self) -> dict:
                return {
                    "data": [
                        _block("https://images.are.na/screen.jpg", title="screenshot comments"),
                        _block("https://images.are.na/book.jpg", title="book page scan"),
                        _block("https://images.are.na/photo.jpg", title="rabbit photo"),
                    ]
                }

        with patch("search.requests.get", return_value=FakeResponse()):
            found = search.search_arena_for_images("rabbit", 3, bearer_token="token")
        self.assertEqual(found, ["https://images.are.na/photo.jpg"])

    def test_style_reference_search_can_pick_beyond_the_first_hit(self) -> None:
        class FakeResponse:
            def raise_for_status(self) -> None:
                return None

            def json(self) -> dict:
                return {
                    "data": [
                        _block("https://images.are.na/a.jpg", title="editorial carousel"),
                        _block("https://images.are.na/b.jpg", title="poster layout"),
                        _block("https://images.are.na/c.jpg", title="pitch deck slide"),
                    ]
                }

        with patch("search.requests.get", return_value=FakeResponse()), patch("search.random.shuffle", side_effect=lambda items: items.reverse()):
            found = search.search_style_references(["carousel design"], 1, bearer_token="token")
        self.assertEqual(found, ["https://images.are.na/c.jpg"])

    def test_style_reference_search_keeps_design_slides(self) -> None:
        class FakeResponse:
            def raise_for_status(self) -> None:
                return None

            def json(self) -> dict:
                return {"data": [_block("https://images.are.na/poster.jpg", title="brutalist poster layout")]}

        with patch("search.requests.get", return_value=FakeResponse()):
            found = search.search_style_references(["brutalist presentation"], 1, bearer_token="token", page=1)
        self.assertEqual(found, ["https://images.are.na/poster.jpg"])

    def test_design_queries_are_topic_specific(self) -> None:
        queries = search.build_design_queries("керамическая мастерская", "carousel", "collage")
        self.assertTrue(queries)
        self.assertTrue(any("керамическая" in query or "мастерская" in query for query in queries))
        self.assertTrue(any("collage" in query for query in queries))
        self.assertTrue(all("pinterest" in query for query in queries))


if __name__ == "__main__":
    unittest.main()
