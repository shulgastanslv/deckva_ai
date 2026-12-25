from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(ROOT))

import agent


def _prepared(fmt: str, prompt: str = "Сделай материал про кофе") -> dict:
    return {
        "prompt": prompt,
        "format": fmt,
        "language": "ru",
        "slides_count": 2,
    }


def _arena_pool(prefix: str):
    urls = [f"https://images.are.na/{prefix}-{index}.jpg" for index in range(12)]

    def search(topic: str, count: int = 1, **kwargs: object) -> list[str]:
        del topic
        exclude = kwargs.get("exclude_urls") or set()
        found = [url for url in urls if url not in exclude]
        return found[: max(int(count or 1), 1)]

    return search


def _design() -> dict:
    return {
        "title": "Кофе",
        "direction": "editorial",
        "palette": {"bg": "#F4F1EA", "text": "#171717", "secondary": "#6B6560", "accent": "#C4531A", "surface": "#E7E0D4"},
        "fonts": {"display": "Manrope", "body": "Manrope"},
        "slides": [
            {
                "layout": "split",
                "heading": "Первый",
                "about": "Мысль",
                "groups": [
                    {"id": "media", "box": {"x": 0.05, "y": 0.14, "w": 0.44, "h": 0.72}, "items": [{"kind": "image", "prompt": "coffee beans", "src": ""}]},
                    {"id": "copy", "box": {"x": 0.53, "y": 0.18, "w": 0.42, "h": 0.66}, "items": [{"kind": "heading", "text": "Первый", "size": 84}, {"kind": "body", "text": "Мысль", "size": 28}]},
                ],
            },
            {
                "layout": "stack",
                "heading": "Второй",
                "about": "",
                "groups": [
                    {"id": "copy", "box": {"x": 0.08, "y": 0.16, "w": 0.84, "h": 0.68}, "items": [{"kind": "heading", "text": "Второй", "size": 72}]},
                ],
            },
        ],
    }


class RouteTests(unittest.TestCase):
    def test_text_stays_text(self) -> None:
        with patch("agent.llm.chat_json", return_value={"title": "Кофе", "hook": "Зерно дома", "body": "Храни пачку закрытой.", "cta": "Попробуй", "hashtags": []}), patch(
            "agent.orchestrator.plan_design"
        ) as plan, patch("agent.media.generate_image") as image:
            result = agent.produce(_prepared("text", "Напиши пост про хранение кофе"))
        plan.assert_not_called()
        image.assert_not_called()
        self.assertEqual(result["format"], "text")
        self.assertIn("body", result["content"])
        objects = result["fabric"]["slides"][0]["objects"]
        self.assertEqual(len(objects), 1)
        self.assertEqual(objects[0].get("type"), "textbox")
        self.assertIn("Храни пачку", str(objects[0].get("text") or ""))
        self.assertFalse(any(obj.get("type") == "rect" for obj in objects))
        self.assertFalse(any(obj.get("infinityLayerRole") == "brand" for obj in objects))

    def test_carousel_searches_filtered_arena_then_fabric(self) -> None:
        design = _design()
        design["slides"][0]["layout"] = "fullbleed"
        design["slides"][0]["groups"][0]["box"] = {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0}
        converted = {
            "layout": "cover",
            "palette": {"bg": "#111111", "text": "#FFFFFF", "secondary": "#AAAAAA", "accent": "#FF00AA"},
            "fonts": {"display": "PT Serif", "body": "Manrope"},
            "groups": [
                {"id": "media", "box": {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0}, "items": [{"kind": "image"}]},
                {"id": "copy", "box": {"x": 0.08, "y": 0.62, "w": 0.84, "h": 0.28}, "items": [{"kind": "heading", "text": "Первый", "size": 64}, {"kind": "body", "text": "Мысль", "size": 28}]},
            ],
        }
        with patch("agent.orchestrator.plan_design", return_value=design), patch(
            "agent.orchestrator.write_groups", return_value=design
        ), patch("agent.orchestrator.place_text", side_effect=lambda current, **kwargs: current) as place, patch(
            "pins.config.require_env", return_value="arena-token"
        ), patch("pins.llm.chat_json", return_value=converted) as vision, patch(
            "pins.background_ok", return_value=True
        ), patch(
            "pins.media.generate_image"
        ) as pin_image, patch(
            "agent.media.generate_image",
            return_value={"images": [{"url": "https://example.com/illustration.png"}]},
        ) as image, patch(
            "pins.search_arena_for_images",
            side_effect=_arena_pool("rabbit"),
        ) as search, patch("pins.search.pick_photo_filter", return_value={"id": "street", "query": "street photography"}):
            result = agent.produce(_prepared("carousel", "Сделай карусель про кролика"))
        place.assert_called()
        pin_image.assert_not_called()
        self.assertGreaterEqual(image.call_count, 1)
        self.assertGreaterEqual(search.call_count, 1)
        self.assertEqual(search.call_args.kwargs["photo_kind"], "street")
        self.assertGreaterEqual(vision.call_count, 1)
        self.assertEqual(result["format"], "carousel")
        self.assertEqual(result["media"]["model"], "mixed")
        self.assertEqual(len(result["content"]["slides"]), 4)
        self.assertTrue(str(result["content"]["slides"][0].get("imageUrl") or "").startswith("https://images.are.na/rabbit-"))
        self.assertEqual(result["content"]["slides"][1].get("imageUrl"), "https://example.com/illustration.png")
        illustration_prompt = image.call_args.kwargs.get("prompt") or image.call_args.args[0]
        self.assertIn("illustration", illustration_prompt.lower())
        self.assertIn("No text", illustration_prompt)
        objects = result["fabric"]["slides"][0]["objects"]
        self.assertTrue(any(obj.get("infinityLayerRole") == "arrow" for obj in objects))
        self.assertEqual(result["fabric"]["meta"]["palette"]["bg"], design["palette"]["bg"])
        self.assertEqual(result["fabric"]["meta"]["photo_filter"], "street")
        self.assertTrue(result["fabric"]["meta"]["from_pins"])
        objects = result["fabric"]["slides"][0]["objects"]
        self.assertTrue(any(obj.get("type") == "image" for obj in objects))
        self.assertTrue(any(obj.get("text") == "Первый" for obj in objects))
        heading = next(obj for obj in objects if obj.get("text") == "Первый")
        self.assertEqual(heading["lineHeight"], 1)

    def test_presentation_builds_fabric_layers(self) -> None:
        design = _design()
        design["layer_direction"] = "photo-right"
        design["slides"] = [
            design["slides"][0],
            {
                "layout": "split",
                "heading": "Второй",
                "about": "Мысль",
                "groups": [
                    {"id": "media", "box": {"x": 0.05, "y": 0.14, "w": 0.44, "h": 0.72}, "items": [{"kind": "image", "prompt": "coffee cup", "src": ""}]},
                    {"id": "copy", "box": {"x": 0.53, "y": 0.18, "w": 0.42, "h": 0.66}, "items": [{"kind": "heading", "text": "Второй", "size": 84}, {"kind": "body", "text": "Мысль", "size": 28}]},
                ],
            },
            design["slides"][1],
        ]
        with patch("agent.orchestrator.plan_design", return_value=design) as plan, patch(
            "agent.orchestrator.write_groups", return_value=design
        ) as copy, patch("agent.orchestrator.place_text", return_value=design) as place, patch(
            "agent.config.optional_env", return_value="arena-token"
        ), patch(
            "agent.search_arena_for_images",
            side_effect=_arena_pool("coffee"),
        ) as search, patch(
            "agent.media.generate_image",
            return_value={"images": [{"url": "https://example.com/slide.png"}]},
        ) as image, patch("agent.search_style_references", return_value=[]), patch(
            "agent.llm.chat_json", return_value={"queries": ["pitch deck layout"]}
        ):
            result = agent.produce({**_prepared("presentation", "Сделай презентацию про кофе"), "slides_count": 3})
        plan.assert_called_once()
        copy.assert_called_once()
        place.assert_called_once()
        self.assertGreaterEqual(image.call_count, 4)
        self.assertEqual(image.call_args.kwargs["model"], "google/gemini-nano-banana-3")
        self.assertEqual(result["format"], "presentation")
        self.assertEqual(len(result["content"]["slides"]), 4)
        self.assertTrue(all(slide.get("imageUrl") for slide in result["content"]["slides"]))
        self.assertTrue(all(any(obj.get("type") == "image" for obj in slide["objects"]) for slide in result["fabric"]["slides"]))
        prompts = [call.kwargs.get("prompt") or call.args[0] for call in image.call_args_list]
        self.assertTrue(any("Первый" in prompt or "coffee" in prompt.lower() or "кофе" in prompt.lower() for prompt in prompts))
        self.assertIn("fabric", result)
        objects = result["fabric"]["slides"][0]["objects"]
        self.assertTrue(any(obj.get("text") == "Первый" for obj in objects))
        self.assertEqual({slide["background"] for slide in result["fabric"]["slides"]}, {"#F4F1EA"})
        self.assertFalse(any(obj.get("infinityLayerRole") == "page" for obj in objects))
        prompt = image.call_args.kwargs.get("prompt") or image.call_args.args[0]
        self.assertIn("No text", prompt)
        self.assertIn("matches this meaning", prompt)

    def test_unnamed_deck_searches_fresh_references_before_design(self) -> None:
        design = _design()
        seen: dict[str, object] = {}

        def plan(**kwargs: object) -> dict:
            seen["references"] = kwargs.get("references")
            seen["style_notes"] = kwargs.get("style_notes")
            seen["reference_palette"] = kwargs.get("reference_palette")
            return design

        with patch("agent.orchestrator.plan_design", side_effect=plan), patch(
            "agent.orchestrator.write_groups", return_value=design
        ), patch("agent.orchestrator.place_text", return_value=design), patch(
            "agent.config.optional_env", return_value="arena-token"
        ), patch(
            "agent.llm.chat_json",
            side_effect=[
                {"queries": ["editorial presentation", "swiss grid slide"]},
                {"notes": "wide margins, quiet serif, photo cropped on the left", "palette": {"bg": "#FF4FA3", "text": "#FFF4F8", "secondary": "#FFD0E4", "accent": "#FFE14A"}},
            ],
        ), patch(
            "agent.search_style_references",
            return_value=["https://images.are.na/fresh-ref.jpg"],
        ) as refs, patch(
            "agent.search_arena_for_images",
            side_effect=_arena_pool("coffee"),
        ), patch(
            "agent.media.generate_image",
            return_value={"images": [{"url": "https://example.com/slide.png"}]},
        ):
            result = agent.produce(_prepared("presentation", "Сделай презентацию про кофе"))
        refs.assert_called()
        self.assertEqual(seen["references"], ["https://images.are.na/fresh-ref.jpg"])
        self.assertIn("quiet serif", str(seen["style_notes"]))
        self.assertEqual(seen["reference_palette"]["bg"], "#FF4FA3")
        self.assertTrue(result["fabric"]["meta"]["follow_layout"])

    def test_named_style_searches_references_before_design(self) -> None:
        design = _design()
        design["layer_direction"] = "photo-right"
        order: list[str] = []

        def plan(**kwargs: object) -> dict:
            order.append("design")
            self.assertEqual(kwargs.get("style_name"), "brutalism")
            self.assertEqual(kwargs.get("references"), ["https://images.are.na/brutal-ref.jpg"])
            self.assertIn("hard grid", str(kwargs.get("style_notes") or ""))
            return design

        with patch("agent.orchestrator.plan_design", side_effect=plan), patch(
            "agent.orchestrator.write_groups", return_value=design
        ), patch("agent.orchestrator.place_text", return_value=design), patch(
            "agent.config.optional_env", return_value="arena-token"
        ), patch(
            "agent.llm.chat_json",
            side_effect=[
                {"queries": ["brutalist presentation slide"]},
                {"notes": "hard grid, huge type, black field"},
            ],
        ), patch(
            "agent.search_style_references",
            return_value=["https://images.are.na/brutal-ref.jpg"],
        ) as refs, patch(
            "agent.search_arena_for_images",
            side_effect=_arena_pool("coffee"),
        ), patch(
            "agent.media.generate_image",
            return_value={"images": [{"url": "https://example.com/slide.png"}]},
        ):
            order.append("start")
            result = agent.produce(_prepared("presentation", "Хочу презентацию в стиле брутализм про кофе"))
        refs.assert_called()
        self.assertEqual(order, ["start", "design"])
        self.assertEqual(result["format"], "presentation")

    def test_ad_uses_nano_banana_and_reel_uses_seedance(self) -> None:
        with patch(
            "agent.llm.chat_json",
            return_value={
                "subject": "coffee bag",
                "prompt": "studio coffee bag on a cobalt field",
                "caption": "Реклама кофе",
            },
        ), patch("agent.orchestrator.plan_design") as plan, patch(
            "agent.media.generate_image",
            return_value={"kind": "image", "images": [{"url": "https://example.com/ad.png"}]},
        ) as image:
            ad = agent.produce(_prepared("ad", "Сделай рекламу кофе"))
        plan.assert_not_called()
        self.assertEqual(ad["format"], "ad")
        ad_objects = ad["fabric"]["slides"][0]["objects"]
        self.assertEqual([obj.get("type") for obj in ad_objects], ["image"])
        self.assertEqual(ad_objects[0]["src"], "https://example.com/ad.png")
        self.assertFalse(any(obj.get("type") == "rect" for obj in ad_objects))
        self.assertEqual(image.call_args.kwargs["model"], "google/gemini-nano-banana-3")
        self.assertEqual(image.call_args.kwargs["aspect_ratio"], "1:1")
        self.assertEqual(ad["content"]["slides"][0]["imageUrl"], "https://example.com/ad.png")
        prompt = image.call_args.kwargs.get("prompt") or image.call_args.args[0]
        self.assertIn("finished square advertising creative", prompt)
        self.assertIn("STRICTLY NO TEXT", prompt)
        self.assertIn("No text, no letters, no words", prompt)
        self.assertNotIn("Exact headline", prompt)
        self.assertNotIn("Скидка 20%", prompt)
        self.assertGreater(len(prompt), 1800)

        with patch("agent.llm.chat_json", return_value={"prompt": "rabbit jumps a fence", "caption": "Прыжок", "duration": 5}), patch(
            "agent.media.generate_image"
        ) as image, patch(
            "agent.media.submit_video",
            return_value={"kind": "video", "model": "bytedance/seedance-2.6", "job_id": "reel-1"},
        ) as video:
            reel = agent.produce(_prepared("reel", "Сделай рилс про кролика"))
        image.assert_not_called()
        self.assertEqual(reel["format"], "reel")
        self.assertEqual(video.call_args.kwargs["model"], "bytedance/seedance-2.6")
        self.assertEqual(video.call_args.kwargs["aspect_ratio"], "9:16")
        self.assertEqual(reel["media"]["kind"], "video")
        self.assertEqual(reel["media"]["job_id"], "reel-1")
        self.assertNotIn("fabric", reel)

    def test_image_uses_nano_banana_and_video_uses_seedance(self) -> None:
        with patch("agent.llm.chat_json", return_value={"prompt": "coffee bag", "caption": "Пачка"}), patch(
            "agent.media.generate_image",
            return_value={"kind": "image", "model": "google/gemini-nano-banana-3", "images": [{"url": "https://example.com/photo.png"}]},
        ) as image:
            photo = agent.produce(_prepared("image", "Сделай картинку пачки кофе"))
        self.assertEqual(image.call_args.kwargs["model"], "google/gemini-nano-banana-3")
        self.assertEqual(photo["media"]["model"], "google/gemini-nano-banana-3")

        with patch("agent.llm.chat_json", return_value={"prompt": "coffee pour", "caption": "Налив", "duration": 5}), patch(
            "agent.media.submit_video",
            return_value={"kind": "video", "model": "bytedance/seedance-2.6", "job_id": "job-1"},
        ) as video:
            clip = agent.produce(_prepared("video", "Сделай видео про кофе"))
        self.assertEqual(video.call_args.kwargs["model"], "bytedance/seedance-2.6")
        self.assertEqual(clip["media"]["job_id"], "job-1")


if __name__ == "__main__":
    unittest.main()
