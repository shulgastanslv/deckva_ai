import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

import engine
import fabric
import formats


def sample(name):
    paths = engine.resolve_style(name)
    data = engine.load_style_sample(paths["sample"])
    data["meta"].update(engine.load_style_visual(paths["css"]), style=name)
    return data


def layers(frame):
    return {obj["id"]: obj for obj in frame["objects"]}


class StyleTests(unittest.TestCase):
    def test_samples_export_at_each_size(self):
        for name in engine.discover_styles():
            data = sample(name)
            for fmt in formats.ids():
                data["meta"]["canvas"]["format"] = fmt
                width, height = formats.size(fmt)
                for frame in fabric.build_fabric_doc(data)["slides"]:
                    with self.subTest(style=name, fmt=fmt, slide=frame["slideIndex"]):
                        objects = layers(frame)
                        self.assertEqual(len(objects), len(frame["objects"]))
                        if name in {"s_cheatsheet", "s_lifehacks", "s_mood", "s_vibe"}:
                            self.assertEqual(objects["star"]["type"], "path")
                        self.assertTrue(objects["heading"]["text"])
                        self.assertEqual(objects["bg"]["fill"], frame["background"])
                        for obj in objects.values():
                            self.assertGreaterEqual(obj["left"], 0)
                            self.assertGreaterEqual(obj["top"], 0)
                            self.assertLessEqual(obj["left"] + obj.get("width", 0), width)
                            self.assertLessEqual(obj["top"] + obj.get("height", 0), height)
                            if obj["type"] == "image":
                                self.assertGreater(obj["height"], 0)

    def test_template_fields_survive_export(self):
        for name in engine.discover_styles():
            data = sample(name)
            frames = fabric.build_fabric_doc(data)["slides"]
            for slide, frame in zip(data["slides"], frames):
                with self.subTest(style=name, slide=frame["slideIndex"]):
                    objects = layers(frame)
                    text = "\n".join(obj.get("text", "") for obj in objects.values()).casefold()
                    for key in ("answer", "subheading", "paragraph", "eyebrow"):
                        if slide.get(key):
                            self.assertIn(slide[key].casefold(), text)
                    for tag in slide.get("tags", []):
                        self.assertIn(tag.casefold(), text)
                    for feature in slide.get("features", []):
                        self.assertIn(feature["title"].casefold(), text)
                        self.assertIn(feature["about"].casefold(), text)
                    if slide.get("url"):
                        host = slide["url"].split("://", 1)[-1].rstrip("/")
                        self.assertIn(host.casefold(), text)
                    if frame["slideIndex"] == len(frames) - 1:
                        self.assertNotIn("arrow", objects)

    def test_checklist_grid_keeps_unique_sources(self):
        data = sample("s_checklist")
        slide = data["slides"][0]
        slide.update(mode="A", imageUrl="one", imageUrls=["one", "two", "three", "four"])
        for fmt in formats.ids():
            data["meta"]["canvas"]["format"] = fmt
            frame = fabric.slide_to_fabric(data["meta"], slide, 0, 1)
            images = [o for o in frame["objects"] if o["type"] == "image"]
            self.assertEqual([o["src"] for o in images], ["one", "two", "three", "four"])
            self.assertEqual(len({(o["top"], o["left"]) for o in images}), 4)

    def test_lists_are_not_replaced_by_about(self):
        data = sample("s_cheatsheet")
        frames = fabric.build_fabric_doc(data)["slides"]
        for slide, frame in zip(data["slides"], frames):
            objects = layers(frame)
            for key in ("kicker", "bigNumber", "pill"):
                if key in slide:
                    self.assertEqual(objects[key]["text"], slide[key])
            items = slide.get("chips") or slide.get("questions") or []
            for n, item in enumerate(items, 1):
                self.assertIn(item, objects[f"item-{n}"]["text"])

    def test_lifehacks_question_flags_and_accent(self):
        data = sample("s_lifehacks")
        data["meta"].update(showBrand=False, showCounter=False, showArrow=False)
        frames = fabric.build_fabric_doc(data)["slides"]
        for frame in frames:
            self.assertFalse({"brand", "page", "arrow"} & layers(frame).keys())
        self.assertNotIn("[", layers(frames[0])["heading"]["text"])
        qa = layers(frames[1])
        self.assertEqual(qa["question"]["text"], data["slides"][1]["question"])
        self.assertEqual(qa["paragraph"]["text"], data["slides"][1]["answer"])
        self.assertNotIn("image", layers(frames[-1]))

    def test_resources_use_phone_or_laptop_except_cover_and_cta(self):
        data = sample("s_resources")
        frames = fabric.build_fabric_doc(data)["slides"]
        first, phone, laptop, last = (layers(frame) for frame in (frames[0], frames[1], frames[2], frames[-1]))
        self.assertNotIn("mockup", first)
        self.assertNotIn("url", first)
        self.assertTrue(phone["mockup"]["src"].endswith("iphone_17_pro__deep_blue_portrait.webp"))
        self.assertTrue(laptop["mockup"]["src"].endswith("macbook_air_13_m5__sky_blue_landscape.webp"))
        self.assertIn("screenshot", phone)
        self.assertIn("screenshot", laptop)
        self.assertNotIn("mockup", last)
        self.assertNotIn("screenshot", last)
        self.assertNotIn("url", last)

    def test_dev_tools_place_logo_on_tool_slides(self):
        data = sample("s_dev_tools")
        frames = fabric.build_fabric_doc(data)["slides"]
        first, tool, last = layers(frames[0]), layers(frames[1]), layers(frames[-1])
        self.assertNotIn("logo", first)
        self.assertNotIn("mockup", first)
        self.assertIn("logo", tool)
        self.assertNotIn("logoCard", tool)
        self.assertEqual(tool["logo"]["src"], data["slides"][1]["imageUrl"])
        self.assertNotIn("logo", last)
        self.assertNotIn("url", last)

    def test_screenshots_place_phone_or_laptop_on_every_slide(self):
        data = sample("s_screenshots")
        frames = fabric.build_fabric_doc(data)["slides"]
        devices = [
            "iphone_17_pro__deep_blue_portrait.webp",
            "macbook_air_13_m5__sky_blue_landscape.webp",
            "iphone_17_pro__deep_blue_portrait.webp",
            "macbook_air_13_m5__sky_blue_landscape.webp",
        ]
        for frame, device in zip(frames, devices):
            objects = layers(frame)
            self.assertIn("mockup", objects)
            self.assertIn("screenshot", objects)
            self.assertTrue(objects["mockup"]["src"].endswith(device))
        self.assertNotIn("url", layers(frames[0]))
        self.assertNotIn("url", layers(frames[-1]))

    def test_mood_photo_and_text_end_card(self):
        data = sample("s_mood")
        frames = fabric.build_fabric_doc(data)["slides"]
        first, last = layers(frames[0]), layers(frames[-1])
        self.assertIn("image", first)
        self.assertNotIn("image", last)
        self.assertNotEqual(first["bg"]["fill"], last["bg"]["fill"])
        self.assertEqual(first["caption"]["text"], data["slides"][0]["caption"])
        self.assertEqual(first["heading"]["styles"][0]["style"]["fontStyle"], "italic")

    def test_resource_normalize_keeps_live_links_and_audience_cover(self):
        paths = engine.resolve_style("s_resources")
        visual = engine.load_style_visual(paths["css"])
        sample_data = engine.load_style_sample(paths["sample"])
        data = engine.normalize(
            {
                "slides": [
                    {"mode": "A", "heading": "Для дизайнеров", "about": "Полка ссылок", "url": "https://example.com", "imagePrompt": "hook"},
                    {
                        "mode": "A",
                        "heading": "Are.na",
                        "about": "Референсы",
                        "url": "are.na",
                        "imagePrompt": "arena website screenshot",
                        "photoKind": "it",
                        "arenaQueries": ["arena boards"],
                    },
                    {"mode": "B", "heading": "Что сохранишь?", "about": "Напиши ресурс", "url": "https://figma.com"},
                ]
            },
            visual=visual,
            sample=sample_data,
            brand=None,
            language="ru",
            show_arrow=False,
            style_name="s_resources",
        )
        first, resource, last = data["slides"]
        self.assertEqual(first["mode"], "B")
        self.assertNotIn("url", first)
        self.assertEqual(resource["url"], "https://are.na")
        self.assertTrue(resource["arenaQueries"])
        self.assertTrue(any("are" in query for query in resource["arenaQueries"]))
        self.assertEqual(last["mode"], "B")
        self.assertNotIn("url", last)
        self.assertEqual(engine.validate(data, 3, "s_resources"), [])

    def test_resource_normalize_restores_screenshot_slides(self):
        paths = engine.resolve_style("s_resources")
        visual = engine.load_style_visual(paths["css"])
        sample_data = engine.load_style_sample(paths["sample"])
        data = engine.normalize(
            {
                "slides": [
                    {"mode": "B", "heading": "Для дизайнеров", "about": "Полка ссылок"},
                    {"mode": "B", "heading": "Are.na", "about": "Референсы", "url": "https://www.are.na"},
                    {"mode": "A", "heading": "Figma", "about": "Макеты", "url": "https://www.figma.com"},
                    {"mode": "B", "heading": "Что сохранишь?", "about": "Напиши ресурс"},
                ]
            },
            visual=visual,
            sample=sample_data,
            brand=None,
            language="ru",
            show_arrow=False,
            style_name="s_resources",
        )
        first, arena, figma, last = data["slides"]
        self.assertEqual(first["mode"], "B")
        self.assertEqual(last["mode"], "B")
        for slide in (arena, figma):
            self.assertEqual(slide["mode"], "A")
            self.assertTrue(slide["imagePrompt"])
            self.assertEqual(slide["photoKind"], "it")
            self.assertTrue(slide["arenaQueries"])
        self.assertEqual(engine.validate(data, 4, "s_resources"), [])
        self.assertEqual(arena["device"], "phone")
        self.assertEqual(figma["device"], "laptop")

    def test_resource_validate_requires_real_urls(self):
        data = {
            "slides": [
                {"mode": "B", "heading": "Для кого"},
                {"mode": "A", "heading": "Сайт", "imagePrompt": "site screenshot", "url": "https://example.com"},
                {"mode": "B", "heading": "Финал"},
            ]
        }
        errors = engine.validate(data, 3, "s_resources")
        self.assertTrue(any("https://" in error for error in errors))

    def test_mockup_palette_changes_between_runs(self):
        visual = {"palette": {"bg": "#F6F1E7", "text": "#1C1915", "accent": "#C4531A"}}
        palettes = {
            tuple(engine.shuffle_mockup_palette(visual, "s_resources", locked=False)["palette"].items())
            for _ in range(24)
        }
        self.assertGreater(len(palettes), 1)
        locked = engine.shuffle_mockup_palette(visual, "s_resources", locked=True)
        self.assertEqual(locked["palette"], visual["palette"])
        tools = {
            tuple(engine.shuffle_mockup_palette(visual, "s_dev_tools", locked=False)["palette"].items())
            for _ in range(24)
        }
        resources = {tuple(item.items()) for item in engine._MOCKUP_PALETTES}
        self.assertGreater(len(tools), 1)
        self.assertTrue(tools.isdisjoint(resources))

    def test_screenshots_normalize_puts_mockups_on_cover_and_cta(self):
        paths = engine.resolve_style("s_screenshots")
        visual = engine.load_style_visual(paths["css"])
        sample_data = engine.load_style_sample(paths["sample"])
        data = engine.normalize(
            {
                "slides": [
                    {"mode": "B", "heading": "Для авторов", "about": "Тур по экранам"},
                    {"mode": "B", "heading": "Собери пост", "about": "Один холст", "url": "https://deckva.com"},
                    {"mode": "A", "heading": "Какой экран дальше?", "about": "Напиши в ответах"},
                ]
            },
            visual=visual,
            sample=sample_data,
            brand=None,
            language="ru",
            show_arrow=False,
            style_name="s_screenshots",
        )
        first, middle, last = data["slides"]
        for slide in (first, middle, last):
            self.assertEqual(slide["mode"], "A")
            self.assertIn(slide["device"], {"phone", "laptop"})
            self.assertTrue(slide["imagePrompt"])
        self.assertNotIn("url", first)
        self.assertEqual(middle["url"], "https://deckva.com")
        self.assertNotIn("url", last)
        self.assertEqual(engine.validate(data, 3, "s_screenshots"), [])

    def test_dev_tools_normalize_keeps_logo_slides(self):
        paths = engine.resolve_style("s_dev_tools")
        visual = engine.load_style_visual(paths["css"])
        sample_data = engine.load_style_sample(paths["sample"])
        data = engine.normalize(
            {
                "slides": [
                    {"mode": "B", "heading": "Для фронтендеров", "about": "Стек на неделю"},
                    {"mode": "B", "heading": "GitHub", "about": "Ревью патча", "url": "https://github.com"},
                    {"mode": "B", "heading": "Что оставишь?", "about": "Напиши инструмент"},
                ]
            },
            visual=visual,
            sample=sample_data,
            brand=None,
            language="ru",
            show_arrow=False,
            style_name="s_dev_tools",
        )
        first, tool, last = data["slides"]
        self.assertEqual(first["mode"], "B")
        self.assertEqual(tool["mode"], "A")
        self.assertEqual(tool["url"], "https://github.com")
        self.assertEqual(last["mode"], "B")
        self.assertEqual(engine.validate(data, 3, "s_dev_tools"), [])
