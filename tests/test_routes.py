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


class RouteTests(unittest.TestCase):
    def test_text_stays_text(self) -> None:
        with patch("agent.llm.chat_json", return_value={"title": "Кофе", "hook": "Зерно дома", "body": "Храни пачку закрытой.", "cta": "Попробуй", "hashtags": []}), patch(
            "agent.humanize.humanize_content", side_effect=lambda content, **kwargs: content
        ), patch("agent.render.visual") as visual, patch("render.media.generate_image") as image:
            result = agent.produce(_prepared("text", "Напиши пост про хранение кофе"))
        visual.assert_not_called()
        image.assert_not_called()
        self.assertEqual(result["format"], "text")
        self.assertIn("body", result["content"])
        self.assertNotIn("fabric", result)

    def test_carousel_still_uses_formats(self) -> None:
        with patch("agent.engine.run", return_value={"style": "s_base", "content": {"slides": []}, "fabric": {}}) as engine_run, patch(
            "agent.render.visual"
        ) as visual:
            result = agent.produce(_prepared("carousel", "Сделай карусель про кофе"))
        engine_run.assert_called_once()
        visual.assert_not_called()
        self.assertEqual(result["format"], "carousel")

    def test_presentation_uses_astra_and_gpt_image(self) -> None:
        plan = {
            "title": "Кофе",
            "frames": [
                {"text": "Первый", "about": "", "prompt": "Slide one"},
                {"text": "Второй", "about": "", "prompt": "Slide two"},
            ],
        }
        with patch("render.vision.inspect_images", return_value={}), patch("render.llm.chat_json", return_value=plan) as chat, patch(
            "render.media.generate_image",
            return_value={"images": [{"url": "https://example.com/slide.png"}]},
        ) as image:
            result = agent.produce(_prepared("presentation", "Сделай презентацию про кофе"))
        self.assertEqual(chat.call_args.kwargs["model"], "openai/gpt-6.3-astra")
        self.assertEqual(image.call_count, 2)
        self.assertEqual(image.call_args.kwargs["model"], "openai/gpt-image-2.6-sunburst")
        self.assertEqual(result["format"], "presentation")
        self.assertEqual(len(result["content"]["frames"]), 2)
        self.assertIn("fabric", result)
        self.assertIn("Первый", result["html"][0])
        slide_prompt = image.call_args.kwargs.get("prompt") or image.call_args.args[0]
        self.assertIn("No text", slide_prompt)
        self.assertIn("кофе", slide_prompt)
        self.assertIn("strictly about this topic", slide_prompt)
        self.assertNotIn("Render this exact text", slide_prompt)

    def test_ad_and_reel_use_gpt_image(self) -> None:
        plan = {"title": "Оффер", "frames": [{"text": "Скидка", "about": "", "prompt": "Ad frame"}]}
        with patch("render.vision.inspect_images", return_value={}), patch("render.llm.chat_json", return_value=plan), patch(
            "render.media.generate_image",
            return_value={"images": [{"url": "https://example.com/ad.png"}]},
        ) as image:
            ad = agent.produce(_prepared("ad", "Сделай рекламу кофе"))
        self.assertEqual(ad["format"], "ad")
        self.assertEqual(image.call_args.kwargs["model"], "openai/gpt-image-2.6-sunburst")
        self.assertIn("Скидка", ad["html"][0])
        self.assertIn("class=\"card\"", ad["html"][0])
        self.assertIn("#CB11AB", ad["html"][0])
        self.assertNotIn("scrim", ad["html"][0])
        self.assertEqual(image.call_args.kwargs["aspect_ratio"], "3:4")
        ad_prompt = image.call_args.kwargs.get("prompt") or image.call_args.args[0]
        self.assertIn("кофе", ad_prompt)
        self.assertIn("strictly about this topic", ad_prompt)
        self.assertIn("no text", ad_prompt)

        reel_plan = {
            "title": "Рилс",
            "frames": [{"text": f"Кадр {index}", "about": "", "prompt": f"Frame {index}"} for index in range(1, 5)],
        }
        with patch("render.vision.inspect_images", return_value={}), patch("render.llm.chat_json", return_value=reel_plan), patch(
            "render.media.generate_image",
            return_value={"images": [{"url": "https://example.com/reel.png"}]},
        ) as image:
            reel = agent.produce(_prepared("reel", "Сделай рилс про кофе"))
        self.assertEqual(reel["format"], "reel")
        self.assertEqual(image.call_count, 4)
        self.assertEqual(image.call_args.kwargs["aspect_ratio"], "9:16")

    def test_ad_card_keeps_price_only_from_the_brief(self) -> None:
        plan = {
            "title": "Свеча",
            "kicker": "VEDARI",
            "price": "1 290 ₽",
            "oldPrice": "1 990 ₽",
            "discount": "-35%",
            "rating": "4,8",
            "reviews": "126 оценок",
            "frames": [{"text": "Ароматическая свеча", "about": "Лесной аромат", "prompt": "Green candle on gray"}],
        }
        with patch("render.vision.inspect_images", return_value={}), patch("render.llm.chat_json", return_value=plan), patch(
            "render.media.generate_image",
            return_value={"images": [{"url": "https://example.com/candle.png"}]},
        ):
            ad = agent.produce(_prepared("ad", "Сделай карточку свечи VEDARI за 1 290 ₽"))
        page = ad["html"][0]
        self.assertIn("Ароматическая свеча", page)
        self.assertIn("VEDARI", page)
        self.assertIn("1 290 ₽", page)
        self.assertIn("-35%", page)
        self.assertIn("4,8", page)
        self.assertEqual(ad["canvas"]["format"], "pin")

    def test_image_uses_seedream_and_video_uses_seedance(self) -> None:
        with patch("render.llm.chat_json", return_value={"prompt": "coffee bag", "caption": "Пачка"}), patch(
            "render.media.generate_image",
            return_value={"kind": "image", "model": "bytedance-seed/seedream-5-5", "images": [{"url": "https://example.com/photo.png"}]},
        ) as image:
            photo = agent.produce(_prepared("image", "Сделай картинку пачки кофе"))
        self.assertEqual(image.call_args.kwargs["model"], "bytedance-seed/seedream-5-5")
        self.assertEqual(photo["media"]["model"], "bytedance-seed/seedream-5-5")

        with patch("render.llm.chat_json", return_value={"prompt": "coffee pour", "caption": "Налив", "duration": 5}), patch(
            "render.media.submit_video",
            return_value={"kind": "video", "model": "bytedance/seedance-2.6", "job_id": "job-1"},
        ) as video:
            clip = agent.produce(_prepared("video", "Сделай видео про кофе"))
        self.assertEqual(video.call_args.kwargs["model"], "bytedance/seedance-2.6")
        self.assertEqual(clip["media"]["job_id"], "job-1")


if __name__ == "__main__":
    unittest.main()
