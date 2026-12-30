import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

import agent


def _group(group_id: str, box: dict, kind: str, **item: object) -> dict:
    return {"id": group_id, "box": box, "items": [{"kind": kind, **item}]}


def _dense_collage() -> dict:
    return {
        "heading": "Lakeside paddles",
        "about": "",
        "groups": [
            _group("media", {"x": 0.04, "y": 0.06, "w": 0.62, "h": 0.70}, "image", prompt="kayaks"),
            _group("media-2", {"x": 0.62, "y": 0.18, "w": 0.36, "h": 0.76}, "image", prompt="street"),
            _group("heading", {"x": 0.04, "y": 0.78, "w": 0.70, "h": 0.18}, "heading", text="Lakeside paddles"),
        ],
    }


def _sparse_cover() -> dict:
    return {
        "heading": "Тихий берег",
        "about": "",
        "groups": [
            _group("heading", {"x": 0.08, "y": 0.70, "w": 0.84, "h": 0.22}, "heading", text="Тихий берег"),
            _group("paragraph", {"x": 0.08, "y": 0.90, "w": 0.70, "h": 0.08}, "body", text="Короткий текст"),
        ],
    }


def _photo_with_pocket() -> dict:
    return {
        "heading": "Тихий берег",
        "about": "",
        "groups": [
            _group("media", {"x": 0.04, "y": 0.22, "w": 0.50, "h": 0.68}, "image", prompt="quiet lake"),
            _group("heading", {"x": 0.58, "y": 0.62, "w": 0.36, "h": 0.26}, "heading", text="Тихий берег"),
        ],
    }


def _illustration_count(slide: dict) -> int:
    return sum(
        1
        for group in slide.get("groups") or []
        for item in group.get("items") or []
        if item.get("kind") == "illustration"
    )


class IllustrationFitTests(unittest.TestCase):
    def test_dense_collage_has_no_slot(self) -> None:
        self.assertIsNone(agent.filler_slot(_dense_collage(), index=1, total=4, fmt="carousel"))

    def test_text_only_slide_has_no_slot(self) -> None:
        self.assertIsNone(agent.filler_slot(_sparse_cover(), index=0, total=4, fmt="carousel"))

    def test_photo_slide_can_get_empty_corner(self) -> None:
        slot = agent.filler_slot(_photo_with_pocket(), index=0, total=4, fmt="carousel")
        self.assertIsNotNone(slot)
        box = slot["box"]
        self.assertTrue(agent.filler_fits(_photo_with_pocket(), box))

    def test_box_over_heading_does_not_fit(self) -> None:
        self.assertFalse(agent.filler_fits(_sparse_cover(), {"x": 0.10, "y": 0.72, "w": 0.16, "h": 0.12}))

    def test_existing_bad_illustration_is_removed(self) -> None:
        slide = _dense_collage()
        slide["groups"].append(
            _group("illustration-1", {"x": 0.08, "y": 0.80, "w": 0.16, "h": 0.12}, "illustration", prompt="doodle")
        )
        cleaned = agent.strip_unfit_illustrations(slide, index=0, fmt="carousel")
        self.assertEqual(_illustration_count(cleaned), 0)

    def test_text_only_corner_illustration_is_removed(self) -> None:
        slide = _sparse_cover()
        slide["groups"].append(
            _group("illustration-1", {"x": 0.78, "y": 0.06, "w": 0.16, "h": 0.12}, "illustration", prompt="orange crab")
        )
        cleaned = agent.strip_unfit_illustrations(slide, index=0, fmt="presentation")
        self.assertEqual(_illustration_count(cleaned), 0)

    def test_model_cannot_force_fillers_onto_every_slide(self) -> None:
        slides = [_photo_with_pocket(), _dense_collage(), _photo_with_pocket(), _dense_collage()]

        def fake_chat(**kwargs: object) -> dict:
            del kwargs
            return {
                "slides": [
                    {"index": 0, "items": [{"kind": "sticker", "prompt": "small orange kayak sticker"}]},
                    {"index": 1, "items": [{"kind": "arrow", "prompt": "random arrow"}]},
                    {"index": 2, "items": [{"kind": "doodle", "prompt": "small wave doodle"}]},
                    {"index": 3, "items": [{"kind": "doodle", "prompt": "random circle"}]},
                ]
            }

        with patch.object(agent.llm, "chat_json", side_effect=fake_chat):
            planned = agent.plan_illustrations(
                slides,
                topic="каяки на озере",
                language="ru",
                fmt="carousel",
                motifs=["orange arrow"],
            )
        counts = [_illustration_count(slide) for slide in planned]
        self.assertEqual(counts[1], 0)
        self.assertEqual(counts[3], 0)
        self.assertLessEqual(sum(counts), 2)
        self.assertGreaterEqual(counts[0], 1)
        for slide in planned:
            for group in slide.get("groups") or []:
                if not any(item.get("kind") == "illustration" for item in group.get("items") or []):
                    continue
                self.assertTrue(agent.filler_fits(slide, group["box"], ignore_id=str(group.get("id") or "")))

    def test_repeated_illustration_prompt_is_kept_once(self) -> None:
        first = _photo_with_pocket()
        first["groups"].append(
            _group("illustration-1", {"x": 0.80, "y": 0.04, "w": 0.16, "h": 0.13}, "illustration", prompt="orange crab")
        )
        second = _photo_with_pocket()
        second["groups"].append(
            _group("illustration-1", {"x": 0.80, "y": 0.04, "w": 0.16, "h": 0.13}, "illustration", prompt="orange crab")
        )
        with patch.object(agent.llm, "chat_json", return_value={"slides": []}):
            cleaned = agent.plan_illustrations(
                [first, second],
                topic="rust crab",
                language="en",
                fmt="presentation",
                motifs=[],
            )
        self.assertEqual(_illustration_count(cleaned[0]), 1)
        self.assertEqual(_illustration_count(cleaned[1]), 0)

    def test_generic_decoration_is_removed(self) -> None:
        slide = _photo_with_pocket()
        slide["groups"].append(
            _group("illustration-1", {"x": 0.80, "y": 0.04, "w": 0.16, "h": 0.13}, "illustration", prompt="yellow circle")
        )
        cleaned = agent.strip_unfit_illustrations(slide, index=0, fmt="carousel", topic="javascript interviews")
        self.assertEqual(_illustration_count(cleaned), 0)

    def test_off_topic_object_is_removed(self) -> None:
        slide = {
            "heading": "Master Runtime Mechanics",
            "about": "Practice event loop priority and closures.",
            "groups": [
                _group("media", {"x": 0.04, "y": 0.22, "w": 0.50, "h": 0.68}, "image", prompt="javascript notes"),
                _group("heading", {"x": 0.58, "y": 0.62, "w": 0.36, "h": 0.26}, "heading", text="Master Runtime Mechanics"),
                _group("illustration-1", {"x": 0.80, "y": 0.04, "w": 0.16, "h": 0.13}, "illustration", prompt="orange crab sticker"),
            ],
        }
        cleaned = agent.strip_unfit_illustrations(slide, index=1, fmt="carousel", topic="Learn JS for interviews")
        self.assertEqual(_illustration_count(cleaned), 0)

    def test_on_topic_object_can_stay(self) -> None:
        slide = {
            "heading": "Master Runtime Mechanics",
            "about": "Practice event loop priority and closures.",
            "groups": [
                _group("media", {"x": 0.04, "y": 0.22, "w": 0.50, "h": 0.68}, "image", prompt="javascript notes"),
                _group("heading", {"x": 0.58, "y": 0.62, "w": 0.36, "h": 0.26}, "heading", text="Master Runtime Mechanics"),
                _group("illustration-1", {"x": 0.80, "y": 0.04, "w": 0.16, "h": 0.13}, "illustration", prompt="javascript runtime notebook"),
            ],
        }
        cleaned = agent.strip_unfit_illustrations(slide, index=1, fmt="carousel", topic="Learn JS for interviews")
        self.assertEqual(_illustration_count(cleaned), 1)

    def test_model_cannot_add_off_topic_filler(self) -> None:
        slides = [_photo_with_pocket()]

        def fake_chat(**kwargs: object) -> dict:
            del kwargs
            return {"slides": [{"index": 0, "items": [{"kind": "sticker", "prompt": "yellow circle sticker"}]}]}

        with patch.object(agent.llm, "chat_json", side_effect=fake_chat):
            planned = agent.plan_illustrations(
                slides,
                topic="Learn JS for interviews",
                language="en",
                fmt="carousel",
                motifs=["yellow circle"],
            )
        self.assertEqual(_illustration_count(planned[0]), 0)


if __name__ == "__main__":
    unittest.main()
