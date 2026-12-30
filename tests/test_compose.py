import base64
import io
import sys
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

import compose


def _png_url(image: Image.Image) -> str:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


def _open_url(src: str) -> Image.Image:
    raw = base64.b64decode(src.split(",", 1)[1])
    image = Image.open(io.BytesIO(raw))
    image.load()
    return image.convert("RGBA")


def _slide(heading: str, about: str, extra: list[dict] | None = None) -> dict:
    groups = [
        {"id": "heading", "box": {"x": 0.08, "y": 0.12, "w": 0.8, "h": 0.24}, "items": [{"kind": "heading", "text": heading}]},
        {"id": "paragraph", "box": {"x": 0.08, "y": 0.42, "w": 0.8, "h": 0.28}, "items": [{"kind": "body", "text": about}]},
    ]
    if extra:
        groups.extend(extra)
    return {"heading": heading, "about": about, "groups": groups}


class CutoutTests(unittest.TestCase):
    def test_removes_white_around_small_object(self) -> None:
        image = Image.new("RGB", (400, 400), (255, 255, 255))
        ImageDraw.Draw(image).rectangle((170, 150, 230, 250), fill=(196, 83, 26))
        result = _open_url(compose.cutout_background(_png_url(image)))
        alpha = result.getchannel("A")
        self.assertEqual(alpha.getpixel((0, 0)), 0)
        self.assertGreater(alpha.getextrema()[1], 250)
        self.assertLess(result.size[0], 400)
        self.assertLess(result.size[1], 400)

    def test_cuts_png_with_one_transparent_pixel(self) -> None:
        image = Image.new("RGBA", (200, 200), (255, 255, 255, 255))
        image.putpixel((0, 0), (255, 255, 255, 0))
        ImageDraw.Draw(image).rectangle((60, 60, 140, 140), fill=(20, 120, 80, 255))
        result = _open_url(compose.cutout_background(_png_url(image)))
        self.assertEqual(result.getpixel((0, 0))[3], 0)
        self.assertGreater(result.getchannel("A").getextrema()[1], 250)

    def test_keeps_scene_photo(self) -> None:
        image = Image.new("RGB", (320, 240), (30, 80, 40))
        ImageDraw.Draw(image).rectangle((0, 120, 320, 240), fill=(20, 40, 90))
        src = _png_url(image)
        self.assertEqual(compose.cutout_background(src), src)

    def test_slide_photo_keeps_background(self) -> None:
        image = Image.new("RGB", (240, 240), (255, 255, 255))
        ImageDraw.Draw(image).ellipse((70, 70, 170, 170), fill=(40, 40, 180))
        src = _png_url(image)
        fabric = compose.build_fabric(
            {"format": "presentation", "palette": {"bg": "#243BFF", "text": "#FFFFFF", "secondary": "#D5DBFF", "accent": "#FFE14D"}},
            [{
                "heading": "Сфера",
                "about": "Синий объект",
                "groups": [
                    {"id": "media", "box": {"x": 0.55, "y": 0.2, "w": 0.35, "h": 0.55}, "items": [{"kind": "image", "src": src, "prompt": "blue sphere"}]},
                    {"id": "heading", "box": {"x": 0.06, "y": 0.18, "w": 0.44, "h": 0.28}, "items": [{"kind": "heading", "text": "Сфера"}]},
                    {"id": "paragraph", "box": {"x": 0.06, "y": 0.5, "w": 0.44, "h": 0.24}, "items": [{"kind": "body", "text": "Синий объект"}]},
                ],
            }],
        )
        picture = next(obj for obj in fabric["slides"][0]["objects"] if obj.get("type") == "image")
        self.assertEqual(picture.get("src"), src)
        self.assertEqual(picture.get("infinityFitMode"), "cover")

    def test_small_illustration_loses_white_background(self) -> None:
        image = Image.new("RGB", (240, 240), (255, 255, 255))
        ImageDraw.Draw(image).ellipse((70, 70, 170, 170), fill=(40, 40, 180))
        fabric = compose.build_fabric(
            {"format": "presentation", "palette": {"bg": "#243BFF", "text": "#FFFFFF", "secondary": "#D5DBFF", "accent": "#FFE14D"}},
            [{
                "heading": "Сфера",
                "about": "Синий объект",
                "groups": [
                    {"id": "illustration-1", "box": {"x": 0.72, "y": 0.08, "w": 0.18, "h": 0.16}, "items": [{"kind": "illustration", "src": _png_url(image), "prompt": "blue sphere sticker"}]},
                    {"id": "heading", "box": {"x": 0.06, "y": 0.18, "w": 0.44, "h": 0.28}, "items": [{"kind": "heading", "text": "Сфера"}]},
                    {"id": "paragraph", "box": {"x": 0.06, "y": 0.5, "w": 0.44, "h": 0.24}, "items": [{"kind": "body", "text": "Синий объект"}]},
                ],
            }],
        )
        picture = next(obj for obj in fabric["slides"][0]["objects"] if obj.get("type") == "image")
        self.assertEqual(picture.get("infinityFitMode"), "contain")
        cut = _open_url(str(picture.get("src") or ""))
        self.assertEqual(cut.getpixel((0, 0))[3], 0)


class NumberingTests(unittest.TestCase):
    def test_keeps_only_system_page_number(self) -> None:
        slides = [
            _slide("Первый", "Текст один", [{"id": "n", "box": {"x": 0.06, "y": 0.9, "w": 0.1, "h": 0.06}, "items": [{"kind": "heading", "text": "01"}]}]),
            _slide("Второй", "Текст два", [{"id": "n", "box": {"x": 0.06, "y": 0.9, "w": 0.1, "h": 0.06}, "items": [{"kind": "heading", "text": "02"}]}]),
            _slide("Третий", "Текст три"),
            _slide("Четвёртый", "Текст четыре"),
        ]
        fabric = compose.build_fabric(
            {"format": "presentation", "showNumbers": True, "palette": {"bg": "#111111", "text": "#F5F5F3", "secondary": "#A3A39E", "accent": "#F5F5F3"}},
            slides,
        )
        texts = [str(obj.get("text") or "") for obj in fabric["slides"][0]["objects"] if obj.get("type") == "textbox"]
        self.assertIn("01 / 04", texts)
        self.assertNotIn("01", texts)
        self.assertEqual(sum(1 for text in texts if text in {"01", "01 / 04", "1"}), 1)


class PaletteTests(unittest.TestCase):
    def test_generic_cream_becomes_distinct(self) -> None:
        palette = compose.unique_palette(
            {"bg": "#F4F1EA", "text": "#171717", "secondary": "#6B6560", "accent": "#C4531A"},
            topic="керамическая мастерская",
        )
        self.assertNotEqual(palette["bg"], "#F4F1EA")
        self.assertFalse(compose.is_generic_palette(palette))

    def test_keeps_director_pastel(self) -> None:
        raw = {"bg": "#F8E8F0", "text": "#4A2438", "secondary": "#8A5A70", "accent": "#E27BA5"}
        palette = compose.unique_palette(raw, topic="цветы")
        self.assertEqual(palette["bg"], "#F8E8F0")

    def test_style_moods_are_different(self) -> None:
        minimal = compose.pick_palette("кофе", "минимализм")
        vivid = compose.pick_palette("кофе", "яркий")
        pastel = compose.pick_palette("кофе", "пастель")
        dark = compose.pick_palette("кофе", "тёмный")
        backgrounds = {minimal["bg"], vivid["bg"], pastel["bg"], dark["bg"]}
        self.assertEqual(len(backgrounds), 4)

    def test_catalog_has_hundred_readable_palettes(self) -> None:
        palettes = compose._PALETTES
        self.assertEqual(len(palettes), 100)
        backgrounds = [item["bg"] for item in palettes]
        self.assertEqual(len(set(backgrounds)), 100)
        moods = {item["mood"] for item in palettes}
        self.assertEqual(moods, {"minimal", "pastel", "vivid", "dark", "editorial"})
        for item in palettes:
            resolved = compose.palette_of(item)
            self.assertFalse(compose.is_generic_palette(resolved))
            self.assertEqual(resolved["bg"], item["bg"])
            self.assertEqual(resolved["text"], item["text"])
            self.assertEqual(resolved["secondary"], item["secondary"])
            self.assertEqual(resolved["accent"], item["accent"])
        trend = {"#D7EFFF", "#AEB8A0", "#351E28", "#E9F056", "#FF5C34"}
        used = {color for item in palettes for color in (item["bg"], item["accent"], item["text"])}
        self.assertTrue(trend <= used)


if __name__ == "__main__":
    unittest.main()
