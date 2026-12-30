import sys
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

import agent


def _photo_slide(index: int, extra: list[dict] | None = None) -> dict:
    groups = [
        {
            "id": "media",
            "box": {"x": 0.08, "y": 0.12, "w": 0.4, "h": 0.5},
            "items": [{"kind": "image", "prompt": f"photo {index}"}],
        },
        {
            "id": "heading",
            "box": {"x": 0.52, "y": 0.18, "w": 0.4, "h": 0.24},
            "items": [{"kind": "heading", "text": f"Слайд {index}"}],
        },
    ]
    if extra:
        groups.extend(extra)
    return {"heading": f"Слайд {index}", "about": "", "groups": groups}


def _srcs(slides: list[dict]) -> list[str]:
    found: list[str] = []
    for slide in slides:
        for group in slide.get("groups") or []:
            for item in group.get("items") or []:
                if item.get("kind") in {"image", "illustration"} and item.get("src"):
                    found.append(str(item["src"]))
    return found


class FillObjectsTests(unittest.TestCase):
    def setUp(self) -> None:
        self._search_n = 0
        self._gen_n = 0
        self._lock = threading.Lock()

    def _search(self, topic: str, heading: str, prompt: str, used: set[str], lock: threading.Lock, *, illustration: bool = False) -> str:
        del topic, heading, prompt, used, lock, illustration
        with self._lock:
            self._search_n += 1
            return f"https://arena.example/{self._search_n}.jpg"

    def _generate(self, prompt: str, fmt: str, topic: str, *, illustration: bool = False) -> str:
        del prompt, fmt, topic, illustration
        with self._lock:
            self._gen_n += 1
            return f"https://gen.example/{self._gen_n}.png"

    def _fill(self, slides: list[dict], assets: list[str] | None = None) -> list[dict]:
        with (
            patch.object(agent, "_search_one", side_effect=self._search),
            patch.object(agent, "_generate_one", side_effect=self._generate),
            patch.object(agent.compose, "cutout_background", side_effect=lambda src: src),
        ):
            return agent.fill_objects(slides, topic="кофе", fmt="carousel", assets=assets)

    def test_even_photos_split_in_half(self) -> None:
        slides = [_photo_slide(index) for index in range(4)]
        filled = self._fill(slides)
        srcs = _srcs(filled)
        arena = [src for src in srcs if "arena.example" in src]
        generated = [src for src in srcs if "gen.example" in src]
        self.assertEqual(len(srcs), 4)
        self.assertEqual(len(arena), 2)
        self.assertEqual(len(generated), 2)
        self.assertEqual(self._search_n, 2)
        self.assertEqual(self._gen_n, 2)

    def test_odd_photos_give_extra_to_arena(self) -> None:
        slides = [_photo_slide(index) for index in range(5)]
        filled = self._fill(slides)
        srcs = _srcs(filled)
        self.assertEqual(sum(1 for src in srcs if "arena.example" in src), 3)
        self.assertEqual(sum(1 for src in srcs if "gen.example" in src), 2)

    def test_illustrations_search_arena_first(self) -> None:
        slides = [
            _photo_slide(0, [{
                "id": "illustration-1",
                "box": {"x": 0.74, "y": 0.08, "w": 0.18, "h": 0.12},
                "items": [{"kind": "illustration", "prompt": "red tape"}],
            }]),
            _photo_slide(1),
        ]
        filled = self._fill(slides)
        illustration = next(
            item
            for group in filled[0]["groups"]
            for item in group["items"]
            if item.get("kind") == "illustration"
        )
        self.assertIn("arena.example", str(illustration.get("src") or ""))
        photos = [src for src in _srcs(filled) if src != illustration.get("src")]
        self.assertEqual(sum(1 for src in photos if "arena.example" in src), 1)
        self.assertEqual(sum(1 for src in photos if "gen.example" in src), 1)

    def test_missing_illustration_is_generated(self) -> None:
        slides = [
            _photo_slide(0, [{
                "id": "illustration-1",
                "box": {"x": 0.74, "y": 0.08, "w": 0.18, "h": 0.12},
                "items": [{"kind": "illustration", "prompt": "red tape"}],
            }]),
        ]

        def empty_search(topic: str, heading: str, prompt: str, used: set[str], lock: threading.Lock, *, illustration: bool = False) -> str:
            del topic, heading, prompt, used, lock, illustration
            with self._lock:
                self._search_n += 1
            return ""

        with (
            patch.object(agent, "_search_one", side_effect=empty_search),
            patch.object(agent, "_generate_one", side_effect=self._generate),
            patch.object(agent.compose, "cutout_background", side_effect=lambda src: src),
        ):
            filled = agent.fill_objects(slides, topic="кофе", fmt="carousel")
        illustration = next(
            item
            for group in filled[0]["groups"]
            for item in group["items"]
            if item.get("kind") == "illustration"
        )
        self.assertIn("gen.example", str(illustration.get("src") or ""))

    def test_user_assets_are_kept_and_rest_still_split(self) -> None:
        slides = [_photo_slide(index) for index in range(3)]
        filled = self._fill(slides, assets=["https://user.example/own.jpg"])
        srcs = _srcs(filled)
        self.assertIn("https://user.example/own.jpg", srcs)
        rest = [src for src in srcs if src != "https://user.example/own.jpg"]
        self.assertEqual(sum(1 for src in rest if "arena.example" in src), 1)
        self.assertEqual(sum(1 for src in rest if "gen.example" in src), 1)

    def test_search_failure_falls_back_to_generation(self) -> None:
        slides = [_photo_slide(index) for index in range(2)]

        def empty_search(topic: str, heading: str, prompt: str, used: set[str], lock: threading.Lock, *, illustration: bool = False) -> str:
            del topic, heading, prompt, used, lock, illustration
            with self._lock:
                self._search_n += 1
            return ""

        with (
            patch.object(agent, "_search_one", side_effect=empty_search),
            patch.object(agent, "_generate_one", side_effect=self._generate),
            patch.object(agent.compose, "cutout_background", side_effect=lambda src: src),
        ):
            filled = agent.fill_objects(slides, topic="кофе", fmt="carousel")
        srcs = _srcs(filled)
        self.assertEqual(self._search_n, 1)
        self.assertEqual(self._gen_n, 2)
        self.assertTrue(all("gen.example" in src for src in srcs))


if __name__ == "__main__":
    unittest.main()
