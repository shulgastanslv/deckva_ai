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


def _design() -> dict:
    slides = []
    recipes = ("cover", "split", "statement", "close")
    for index, recipe in enumerate(recipes):
        slides.append({
            "layout": "cover" if recipe == "cover" else "split" if recipe == "split" else "quote" if recipe == "statement" else "close",
            "recipe": recipe,
            "heading": f"Слайд {index + 1}",
            "about": "Мысль",
            "groups": [
                {"id": "media", "box": {"x": 0.08, "y": 0.12, "w": 0.84, "h": 0.4}, "items": [{"kind": "image", "prompt": "coffee", "src": ""}]},
                {"id": "heading", "box": {"x": 0.08, "y": 0.56, "w": 0.84, "h": 0.16}, "items": [{"kind": "heading", "text": f"Слайд {index + 1}", "size": 56}]},
                {"id": "paragraph", "box": {"x": 0.08, "y": 0.74, "w": 0.84, "h": 0.16}, "items": [{"kind": "body", "text": "Мысль", "size": 28}]},
            ],
        })
    return {
        "title": "Кофе",
        "direction": "editorial collage",
        "style": "reference",
        "reference": "https://images.are.na/ref-coffee.jpg",
        "references": ["https://images.are.na/ref-coffee.jpg"],
        "motifs": ["frame"],
        "palette": {"bg": "#F4F1EA", "text": "#171717", "secondary": "#6B6560", "accent": "#C4531A", "surface": "transparent"},
        "fonts": {"display": "Playfair Display", "body": "Manrope"},
        "slides": slides,
    }


def _filled(slides: list[dict], **kwargs: object) -> list[dict]:
    del kwargs
    out = []
    for index, slide in enumerate(slides):
        groups = []
        for group in slide.get("groups") or []:
            items = []
            for item in group.get("items") or []:
                next_item = dict(item)
                if next_item.get("kind") in {"image", "illustration"} and not next_item.get("src"):
                    next_item["src"] = f"https://images.are.na/object-{index}.jpg"
                items.append(next_item)
            groups.append({**group, "items": items})
        image = next((item.get("src") for group in groups for item in group.get("items") or [] if item.get("kind") == "image"), "")
        out.append({**slide, "groups": groups, "imageUrl": image})
    return out


def _fonts(*, language: str, current: object = None, **kwargs: object) -> dict:
    del language, kwargs
    if isinstance(current, dict) and current.get("display") and current.get("body"):
        return {"display": str(current["display"]), "body": str(current["body"])}
    return {"display": "Playfair Display", "body": "Manrope"}


def _illustrations(slides: list[dict], **kwargs: object) -> list[dict]:
    del kwargs
    return slides


class RouteTests(unittest.TestCase):
    def test_text_stays_text(self) -> None:
        with patch("agent.llm.chat_json", return_value={"title": "Кофе", "hook": "Зерно дома", "body": "Храни пачку закрытой.", "cta": "Попробуй", "hashtags": []}), patch(
            "agent.director.choose_design"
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

    def test_carousel_copies_reference_then_fills_objects(self) -> None:
        design = _design()
        with patch("agent.director.find_references", return_value=design["references"]) as refs, patch(
            "agent.director.choose_design", return_value=design
        ) as plan, patch(
            "agent.director.write_copy", return_value=design
        ) as copy, patch(
            "agent.fonts_mod.choose", side_effect=_fonts
        ) as fonts, patch(
            "agent.illustrate.plan", side_effect=_illustrations
        ) as illustrate, patch(
            "agent.pins.fill_objects", side_effect=_filled
        ) as fill, patch(
            "agent.media.generate_image"
        ) as image:
            result = agent.produce(_prepared("carousel", "Сделай карусель про кролика"))
        refs.assert_called()
        plan.assert_called_once()
        copy.assert_called_once()
        fonts.assert_called_once()
        illustrate.assert_called_once()
        fill.assert_called_once()
        image.assert_not_called()
        self.assertEqual(result["format"], "carousel")
        self.assertEqual(result["media"]["model"], "reference")
        self.assertEqual(len(result["content"]["slides"]), 4)
        self.assertTrue(str(result["content"]["slides"][0].get("imageUrl") or "").startswith("https://images.are.na/object-"))
        self.assertTrue(result["fabric"]["meta"]["from_reference"])
        self.assertEqual(result["fabric"]["meta"]["reference"], design["reference"])
        objects = result["fabric"]["slides"][0]["objects"]
        self.assertTrue(any(obj.get("type") == "image" for obj in objects))
        self.assertTrue(any(obj.get("text") == "Слайд 1" for obj in objects))
        heading = next(obj for obj in objects if obj.get("text") == "Слайд 1")
        self.assertEqual(heading["lineHeight"], 1)
        recipes = [slide.get("recipe") for slide in design["slides"]]
        self.assertEqual(len(recipes), len(set(recipes)))

    def test_presentation_builds_fabric_layers_without_slide_generation(self) -> None:
        design = _design()
        with patch("agent.director.find_references", return_value=design["references"]), patch(
            "agent.director.choose_design", return_value=design
        ) as plan, patch(
            "agent.director.write_copy", return_value=design
        ) as copy, patch(
            "agent.fonts_mod.choose", side_effect=_fonts
        ), patch(
            "agent.illustrate.plan", side_effect=_illustrations
        ), patch(
            "agent.pins.fill_objects", side_effect=_filled
        ) as fill, patch(
            "agent.media.generate_image"
        ) as image:
            result = agent.produce({**_prepared("presentation", "Сделай презентацию про кофе"), "slides_count": 3})
        plan.assert_called_once()
        copy.assert_called_once()
        fill.assert_called_once()
        image.assert_not_called()
        self.assertEqual(result["format"], "presentation")
        self.assertEqual(len(result["content"]["slides"]), 4)
        self.assertTrue(all(slide.get("imageUrl") for slide in result["content"]["slides"]))
        self.assertTrue(all(any(obj.get("type") == "image" for obj in slide["objects"]) for slide in result["fabric"]["slides"]))
        self.assertIn("fabric", result)
        objects = result["fabric"]["slides"][0]["objects"]
        self.assertTrue(any(obj.get("text") == "Слайд 1" for obj in objects))
        self.assertEqual({slide["background"] for slide in result["fabric"]["slides"]}, {"#F4F1EA"})
        self.assertFalse(any(obj.get("infinityLayerRole") == "page" for obj in objects))

    def test_topic_references_are_searched_before_design(self) -> None:
        design = _design()
        order: list[str] = []

        def plan(**kwargs: object) -> dict:
            order.append("design")
            self.assertEqual(kwargs.get("references"), ["https://images.are.na/brutal-ref.jpg"])
            return design

        with patch("agent.director.find_references", return_value=["https://images.are.na/brutal-ref.jpg"]) as refs, patch(
            "agent.director.choose_design", side_effect=plan
        ), patch(
            "agent.director.write_copy", return_value=design
        ), patch(
            "agent.fonts_mod.choose", side_effect=_fonts
        ), patch(
            "agent.illustrate.plan", side_effect=_illustrations
        ), patch(
            "agent.pins.fill_objects", side_effect=_filled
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
        ), patch("agent.director.choose_design") as plan, patch(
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
            "agent.media.generate_image"
        ) as image, patch(
            "agent.media.submit_video",
            return_value={"kind": "video", "model": "bytedance/seedance-2.6", "job_id": "job-1"},
        ) as video:
            clip = agent.produce(_prepared("video", "Сделай видео про кофе"))
        self.assertEqual(video.call_args.kwargs["model"], "bytedance/seedance-2.6")
        self.assertEqual(clip["media"]["job_id"], "job-1")


if __name__ == "__main__":
    unittest.main()
