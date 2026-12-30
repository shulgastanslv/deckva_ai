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

    def test_strips_large_bare_step_numbers(self) -> None:
        fabric = compose.build_fabric(
            {"format": "presentation", "palette": {"bg": "#D7EFFF", "text": "#102033", "secondary": "#3E5A73", "accent": "#FF5C34"}},
            [_slide("Master the core rules first", "Ownership comes before clever syntax", [
                {"id": "n1", "box": {"x": 0.10, "y": 0.62, "w": 0.18, "h": 0.16}, "items": [{"kind": "heading", "text": "01"}]},
                {"id": "n2", "box": {"x": 0.40, "y": 0.62, "w": 0.18, "h": 0.16}, "items": [{"kind": "heading", "text": "02"}]},
                {"id": "n3", "box": {"x": 0.70, "y": 0.62, "w": 0.18, "h": 0.16}, "items": [{"kind": "heading", "text": "03"}]},
            ])],
        )
        texts = [str(obj.get("text") or "") for obj in fabric["slides"][0]["objects"] if obj.get("type") == "textbox"]
        self.assertNotIn("01", texts)
        self.assertNotIn("02", texts)
        self.assertNotIn("03", texts)
        self.assertIn("Master the core rules first", texts)


class ReadableLayoutTests(unittest.TestCase):
    def test_pale_body_color_is_replaced(self) -> None:
        fabric = compose.build_fabric(
            {"format": "presentation", "palette": {"bg": "#D7EFFF", "text": "#102033", "secondary": "#3E5A73", "accent": "#FF5C34"}},
            [{
                "heading": "Learn Rust in one week",
                "about": "Start with ownership, then write a small program",
                "groups": [
                    {"id": "heading", "box": {"x": 0.08, "y": 0.18, "w": 0.70, "h": 0.24}, "items": [{"kind": "heading", "text": "Learn Rust in one week"}]},
                    {"id": "paragraph", "box": {"x": 0.08, "y": 0.48, "w": 0.70, "h": 0.20}, "items": [{"kind": "body", "text": "Start with ownership, then write a small program", "color": "#C5DFF0"}]},
                ],
            }],
        )
        body = next(obj for obj in fabric["slides"][0]["objects"] if obj.get("infinityLayerRole") == "body")
        self.assertEqual(body.get("fill"), "#102033")
        self.assertGreaterEqual(int(body.get("fontSize") or 0), 32)

    def test_tiny_body_box_keeps_readable_type(self) -> None:
        fabric = compose.build_fabric(
            {"format": "presentation", "palette": {"bg": "#D7EFFF", "text": "#102033", "secondary": "#3E5A73", "accent": "#FF5C34"}},
            [{
                "heading": "Learn Rust in one week",
                "about": "Start with ownership, then write a small program",
                "groups": [
                    {"id": "heading", "box": {"x": 0.08, "y": 0.18, "w": 0.70, "h": 0.24}, "items": [{"kind": "heading", "text": "Learn Rust in one week"}]},
                    {"id": "paragraph", "box": {"x": 0.08, "y": 0.50, "w": 0.42, "h": 0.06}, "items": [{"kind": "body", "text": "Start with ownership, then write a small program"}]},
                ],
            }],
        )
        body = next(obj for obj in fabric["slides"][0]["objects"] if obj.get("infinityLayerRole") == "body")
        self.assertGreaterEqual(int(body.get("fontSize") or 0), 32)
        self.assertGreaterEqual(float(body.get("height") or 0), 32)

    def test_structure_keeps_each_copy_group(self) -> None:
        fabric = compose.build_fabric(
            {"format": "presentation", "palette": {"bg": "#D7EFFF", "text": "#102033", "secondary": "#3E5A73", "accent": "#FF5C34"}},
            [{
                "heading": "Your seven day roadmap",
                "about": "",
                "groups": [
                    {"id": "heading", "box": {"x": 0.08, "y": 0.10, "w": 0.80, "h": 0.20}, "items": [{"kind": "heading", "text": "Your seven day roadmap"}]},
                    {"id": "list", "box": {"x": 0.08, "y": 0.36, "w": 0.80, "h": 0.50}, "items": [{"kind": "list", "text": "• Day 1 practice ownership\n• Day 7 practice ownership"}]},
                ],
            }],
        )
        texts = [obj for obj in fabric["slides"][0]["objects"] if obj.get("type") == "textbox"]
        blob = " ".join(str(obj.get("text") or "") for obj in texts)
        self.assertIn("Day 1", blob)
        self.assertIn("Day 7", blob)

    def test_duplicate_body_copy_stays_in_its_boxes(self) -> None:
        about = "Save this prep plan and practice explaining your code out loud."
        fabric = compose.build_fabric(
            {"format": "carousel", "palette": {"bg": "#351E28", "text": "#F6E8EE", "secondary": "#C4A8B4", "accent": "#FF5C34"}},
            [{
                "heading": "Start Mock Interviews",
                "about": about,
                "groups": [
                    {"id": "heading", "box": {"x": 0.08, "y": 0.08, "w": 0.84, "h": 0.18}, "items": [{"kind": "heading", "text": "Start Mock Interviews"}]},
                    {"id": "paragraph", "box": {"x": 0.08, "y": 0.44, "w": 0.84, "h": 0.18}, "items": [{"kind": "body", "text": about}]},
                ],
            }],
        )
        texts = [str(obj.get("text") or "") for obj in fabric["slides"][0]["objects"] if obj.get("type") == "textbox"]
        self.assertEqual(sum(1 for text in texts if text == about), 1)

    def test_full_bleed_photo_keeps_structure_box(self) -> None:
        image = Image.new("RGB", (240, 240), (40, 40, 40))
        src = _png_url(image)
        fabric = compose.build_fabric(
            {"format": "carousel", "palette": {"bg": "#351E28", "text": "#F6E8EE", "secondary": "#C4A8B4", "accent": "#FF5C34"}},
            [{
                "heading": "Master Runtime Mechanics",
                "about": "Practice event loop priority and closures.",
                "groups": [
                    {"id": "media", "box": {"x": 0.00, "y": 0.00, "w": 1.00, "h": 0.42}, "items": [{"kind": "image", "src": src, "prompt": "javascript runtime notes"}]},
                    {"id": "heading", "box": {"x": 0.10, "y": 0.52, "w": 0.80, "h": 0.18}, "items": [{"kind": "heading", "text": "Master Runtime Mechanics"}]},
                    {"id": "paragraph", "box": {"x": 0.10, "y": 0.74, "w": 0.80, "h": 0.18}, "items": [{"kind": "body", "text": "Practice event loop priority and closures."}]},
                ],
            }],
        )
        picture = next(obj for obj in fabric["slides"][0]["objects"] if obj.get("type") == "image")
        heading = next(obj for obj in fabric["slides"][0]["objects"] if obj.get("infinityLayerRole") == "heading")
        self.assertAlmostEqual(float(picture["left"]), 0.0, places=1)
        self.assertAlmostEqual(float(picture["width"]), 1080.0, places=1)
        self.assertGreaterEqual(float(heading["top"]), float(picture["top"]) + float(picture["height"]) - 1)

    def test_wrapped_heading_does_not_cover_body(self) -> None:
        about = "Сила короткой итерации проявляется в умении доводить проект до финала."
        fabric = compose.build_fabric(
            {"format": "presentation", "palette": {"bg": "#351E28", "text": "#F6E8EE", "secondary": "#C4A8B4", "accent": "#FF5C34"}},
            [{
                "heading": "Спасибо за внимание",
                "about": about,
                "groups": [
                    {"id": "heading", "box": {"x": 0.06, "y": 0.16, "w": 0.58, "h": 0.14}, "items": [{"kind": "heading", "text": "Спасибо за внимание", "size": 112}]},
                    {"id": "paragraph", "box": {"x": 0.06, "y": 0.28, "w": 0.88, "h": 0.22}, "items": [{"kind": "body", "text": about}]},
                ],
            }],
        )
        heading = next(obj for obj in fabric["slides"][0]["objects"] if obj.get("infinityLayerRole") == "heading")
        body = next(obj for obj in fabric["slides"][0]["objects"] if obj.get("infinityLayerRole") == "body")
        overlap = not (
            float(heading["left"]) + float(heading["width"]) <= float(body["left"])
            or float(body["left"]) + float(body["width"]) <= float(heading["left"])
            or float(heading["top"]) + float(heading["height"]) <= float(body["top"])
            or float(body["top"]) + float(body["height"]) <= float(heading["top"])
        )
        self.assertFalse(overlap)
        self.assertGreaterEqual(float(body["top"]), float(heading["top"]) + float(heading["height"]))
        self.assertLessEqual(float(body["top"]) - (float(heading["top"]) + float(heading["height"])), 28)

    def test_copy_stays_in_director_boxes_beside_photo(self) -> None:
        image = Image.new("RGB", (240, 240), (40, 90, 70))
        src = _png_url(image)
        slide = {
            "heading": "Тихий берег",
            "about": "Вода стоит спокойно",
            "groups": [
                {"id": "media", "box": {"x": 0.08, "y": 0.20, "w": 0.40, "h": 0.50}, "items": [{"kind": "image", "src": src, "prompt": "quiet lake"}]},
                {"id": "heading", "box": {"x": 0.54, "y": 0.22, "w": 0.38, "h": 0.22}, "items": [{"kind": "heading", "text": "Тихий берег"}]},
                {"id": "paragraph", "box": {"x": 0.54, "y": 0.48, "w": 0.38, "h": 0.16}, "items": [{"kind": "body", "text": "Вода стоит спокойно"}]},
            ],
        }
        fabric = compose.build_fabric(
            {"format": "carousel", "palette": {"bg": "#F0EEE9", "text": "#351E28", "secondary": "#83807B", "accent": "#32575D"}},
            [slide],
        )
        heading = next(obj for obj in fabric["slides"][0]["objects"] if obj.get("infinityLayerRole") == "heading")
        self.assertAlmostEqual(float(heading["left"]) / 1080, 0.54, places=2)
        self.assertFalse(compose.text_hits_photos(fabric["slides"][0]["objects"]))

    def test_photo_rounding_follows_director_flag(self) -> None:
        image = Image.new("RGB", (240, 240), (80, 70, 60))
        src = _png_url(image)
        rounded = compose.build_fabric(
            {"format": "carousel", "palette": {"bg": "#F0EEE9", "text": "#351E28", "secondary": "#83807B", "accent": "#32575D"}},
            [{
                "heading": "Кроп",
                "about": "Маленькое фото",
                "groups": [
                    {"id": "media", "box": {"x": 0.10, "y": 0.18, "w": 0.42, "h": 0.40}, "items": [{"kind": "image", "src": src, "prompt": "crop", "rounded": True}]},
                    {"id": "heading", "box": {"x": 0.56, "y": 0.22, "w": 0.36, "h": 0.24}, "items": [{"kind": "heading", "text": "Кроп"}]},
                ],
            }],
        )
        square = compose.build_fabric(
            {"format": "presentation", "palette": {"bg": "#F0EEE9", "text": "#351E28", "secondary": "#83807B", "accent": "#32575D"}},
            [{
                "heading": "Кадр",
                "about": "Широкое фото",
                "groups": [
                    {"id": "media", "box": {"x": 0.08, "y": 0.28, "w": 0.84, "h": 0.58}, "items": [{"kind": "image", "src": src, "prompt": "wide"}]},
                    {"id": "heading", "box": {"x": 0.08, "y": 0.06, "w": 0.70, "h": 0.18}, "items": [{"kind": "heading", "text": "Кадр"}]},
                ],
            }],
        )
        rounded_photo = next(obj for obj in rounded["slides"][0]["objects"] if obj.get("type") == "image")
        square_photo = next(obj for obj in square["slides"][0]["objects"] if obj.get("type") == "image")
        self.assertTrue(rounded_photo.get("clipPath"))
        self.assertFalse(square_photo.get("clipPath"))

    def test_code_block_is_its_own_view(self) -> None:
        fabric = compose.build_fabric(
            {"format": "presentation", "palette": {"bg": "#F0EEE9", "text": "#351E28", "secondary": "#83807B", "accent": "#32575D"}},
            [{
                "heading": "Пример",
                "about": "Короткий фрагмент",
                "groups": [
                    {"id": "heading", "box": {"x": 0.08, "y": 0.10, "w": 0.70, "h": 0.20}, "items": [{"kind": "heading", "text": "Пример"}]},
                    {"id": "code", "box": {"x": 0.08, "y": 0.36, "w": 0.70, "h": 0.28}, "items": [{"kind": "code", "text": "fn main() {}"}]},
                ],
            }],
        )
        blocks = [obj for obj in fabric["slides"][0]["objects"] if obj.get("infinityLayerRole") == "code" and obj.get("type") == "rect"]
        code = next(obj for obj in fabric["slides"][0]["objects"] if obj.get("type") == "textbox" and obj.get("infinityLayerRole") == "code")
        body_size = compose._SIZE["presentation"]["body"]
        self.assertEqual(blocks, [])
        self.assertEqual(code.get("fill"), "#351E28")
        self.assertEqual(int(code.get("fontSize") or 0), body_size)
        self.assertEqual(code.get("fontFamily"), "JetBrains Mono")
        self.assertEqual(code.get("text"), "fn main() {}")
        self.assertEqual(code.get("lineHeight"), 0.9)

    def test_text_line_height_is_tight(self) -> None:
        fabric = compose.build_fabric(
            {
                "format": "carousel",
                "palette": {"bg": "#F0EEE9", "text": "#351E28", "secondary": "#83807B", "accent": "#32575D"},
                "fonts": {"display": "Prata", "body": "IBM Plex Sans"},
            },
            [{
                "heading": "Тихий свет",
                "about": "Короткий абзац про мастерскую.",
                "groups": [
                    {"id": "heading", "box": {"x": 0.08, "y": 0.12, "w": 0.8, "h": 0.24}, "items": [{"kind": "heading", "text": "Тихий свет"}]},
                    {"id": "paragraph", "box": {"x": 0.08, "y": 0.42, "w": 0.8, "h": 0.28}, "items": [{"kind": "body", "text": "Короткий абзац про мастерскую."}]},
                ],
            }],
        )
        heading = next(obj for obj in fabric["slides"][0]["objects"] if obj.get("infinityLayerRole") == "heading")
        body = next(obj for obj in fabric["slides"][0]["objects"] if obj.get("infinityLayerRole") == "body")
        self.assertEqual(heading.get("lineHeight"), 0.9)
        self.assertEqual(body.get("lineHeight"), 0.9)
        self.assertEqual(heading.get("fontFamily"), "Prata")
        self.assertEqual(body.get("fontFamily"), "IBM Plex Sans")

    def test_slide_keeps_one_heading_and_one_thought(self) -> None:
        fabric = compose.build_fabric(
            {"format": "presentation", "palette": {"bg": "#F0EEE9", "text": "#351E28", "secondary": "#83807B", "accent": "#32575D"}},
            [{
                "heading": "Природа рядом",
                "about": "Вводная часть презентации о пяти идеях для семейного путешествия.",
                "groups": [
                    {"id": "kicker", "box": {"x": 0.08, "y": 0.08, "w": 0.40, "h": 0.06}, "items": [{"kind": "kicker", "text": "Вводная часть презентации о поездке"}]},
                    {"id": "heading", "box": {"x": 0.08, "y": 0.16, "w": 0.50, "h": 0.18}, "items": [{"kind": "heading", "text": "Природа рядом"}]},
                    {"id": "body", "box": {"x": 0.08, "y": 0.36, "w": 0.50, "h": 0.16}, "items": [{"kind": "body", "text": "Короткий маршрут у воды собирает всех без спешки."}]},
                    {"id": "idea", "box": {"x": 0.08, "y": 0.54, "w": 0.20, "h": 0.06}, "items": [{"kind": "heading", "text": "Идея 02"}]},
                    {"id": "second", "box": {"x": 0.08, "y": 0.62, "w": 0.50, "h": 0.16}, "items": [{"kind": "heading", "text": "Поезд к морю"}]},
                    {"id": "second-body", "box": {"x": 0.08, "y": 0.80, "w": 0.50, "h": 0.12}, "items": [{"kind": "body", "text": "Первые две идеи включают природу и поезд."}]},
                ],
            }],
        )
        texts = [str(obj.get("text") or "") for obj in fabric["slides"][0]["objects"] if obj.get("type") == "textbox"]
        blob = " ".join(texts)
        self.assertIn("Природа рядом", texts)
        self.assertIn("Короткий маршрут у воды собирает всех без спешки.", texts)
        self.assertNotIn("Идея 02", blob)
        self.assertNotIn("Поезд к морю", blob)
        self.assertNotIn("Вводная часть", blob)
        self.assertNotIn("Первые две идеи", blob)
        self.assertEqual(sum(1 for obj in fabric["slides"][0]["objects"] if obj.get("infinityLayerRole") == "heading"), 1)

    def test_copy_keeps_director_column_positions(self) -> None:
        fabric = compose.build_fabric(
            {"format": "presentation", "palette": {"bg": "#3E5348", "text": "#F0EEE9", "secondary": "#C5D0C8", "accent": "#F0EEE9"}},
            [{
                "heading": "Assemble Worlds and Logic",
                "about": "Designing environments and adding interactive systems.",
                "groups": [
                    {"id": "heading", "box": {"x": 0.07, "y": 0.10, "w": 0.40, "h": 0.28}, "items": [{"kind": "heading", "text": "Assemble Worlds and Logic", "size": 84}]},
                    {"id": "paragraph", "box": {"x": 0.11, "y": 0.58, "w": 0.34, "h": 0.18}, "items": [{"kind": "body", "text": "Designing environments and adding interactive systems."}]},
                ],
            }],
        )
        heading = next(obj for obj in fabric["slides"][0]["objects"] if obj.get("infinityLayerRole") == "heading")
        body = next(obj for obj in fabric["slides"][0]["objects"] if obj.get("infinityLayerRole") == "body")
        gap = float(body["top"]) - (float(heading["top"]) + float(heading["height"]))
        self.assertAlmostEqual(float(heading["left"]) / 1920, 0.07, places=2)
        self.assertAlmostEqual(float(body["left"]) / 1920, 0.11, places=2)
        self.assertGreaterEqual(gap, 16)
        self.assertLessEqual(gap, 28)

    def test_chart_and_table_render_from_structure(self) -> None:
        fabric = compose.build_fabric(
            {"format": "presentation", "palette": {"bg": "#F4F1EA", "text": "#1A1A1A", "secondary": "#6B675F", "accent": "#C45A2A"}},
            [
                {
                    "heading": "Продажи выросли",
                    "about": "",
                    "groups": [
                        {"id": "heading", "box": {"x": 0.06, "y": 0.08, "w": 0.50, "h": 0.16}, "items": [{"kind": "heading", "text": "Продажи выросли"}]},
                        {"id": "chart", "box": {"x": 0.06, "y": 0.30, "w": 0.70, "h": 0.56}, "items": [{"kind": "chart", "chartType": "bar", "series": [{"label": "Весна", "value": 12}, {"label": "Лето", "value": 18}]}]},
                    ],
                },
                {
                    "heading": "Каналы",
                    "about": "",
                    "groups": [
                        {"id": "heading", "box": {"x": 0.06, "y": 0.08, "w": 0.80, "h": 0.14}, "items": [{"kind": "heading", "text": "Каналы"}]},
                        {"id": "table", "box": {"x": 0.06, "y": 0.28, "w": 0.88, "h": 0.60}, "items": [{"kind": "table", "columns": ["Канал", "Доля"], "rows": [["Сайт", "40"], ["Магазин", "60"]]}]},
                    ],
                },
                {
                    "heading": "До и после",
                    "about": "",
                    "groups": [
                        {"id": "heading", "box": {"x": 0.06, "y": 0.08, "w": 0.80, "h": 0.14}, "items": [{"kind": "heading", "text": "До и после"}]},
                        {"id": "left", "box": {"x": 0.06, "y": 0.30, "w": 0.42, "h": 0.50}, "items": [{"kind": "card", "text": "До", "about": "Ручной учёт"}]},
                        {"id": "right", "box": {"x": 0.52, "y": 0.30, "w": 0.42, "h": 0.50}, "items": [{"kind": "card", "text": "После", "about": "Одна таблица"}]},
                    ],
                },
            ],
        )
        chart_bars = [obj for obj in fabric["slides"][0]["objects"] if obj.get("infinityLayerRole") == "chart" and obj.get("type") == "rect"]
        chart_labels = [str(obj.get("text") or "") for obj in fabric["slides"][0]["objects"] if obj.get("infinityLayerRole") == "chart" and obj.get("type") == "textbox"]
        table_cells = [str(obj.get("text") or "") for obj in fabric["slides"][1]["objects"] if obj.get("infinityLayerRole") == "table"]
        compare = [str(obj.get("text") or "") for obj in fabric["slides"][2]["objects"] if obj.get("type") == "textbox"]
        self.assertEqual(len(chart_bars), 2)
        self.assertGreater(float(chart_bars[1]["width"]), float(chart_bars[0]["width"]))
        self.assertIn("Весна", chart_labels)
        self.assertIn("18", chart_labels)
        self.assertIn("Канал", table_cells)
        self.assertIn("Магазин", table_cells)
        self.assertIn("До", compare)
        self.assertIn("После", compare)
        self.assertIn("Ручной учёт", compare)

    def test_empty_chart_is_not_drawn(self) -> None:
        fabric = compose.build_fabric(
            {"format": "presentation", "palette": {"bg": "#F4F1EA", "text": "#1A1A1A", "secondary": "#6B675F", "accent": "#C45A2A"}},
            [{
                "heading": "Продажи",
                "about": "Цифр в брифе нет",
                "groups": [
                    {"id": "heading", "box": {"x": 0.06, "y": 0.08, "w": 0.50, "h": 0.16}, "items": [{"kind": "heading", "text": "Продажи"}]},
                    {"id": "chart", "box": {"x": 0.06, "y": 0.30, "w": 0.70, "h": 0.56}, "items": [{"kind": "chart", "chartType": "bar", "series": []}]},
                    {"id": "body", "box": {"x": 0.06, "y": 0.88, "w": 0.50, "h": 0.08}, "items": [{"kind": "body", "text": "Цифр в брифе нет"}]},
                ],
            }],
        )
        self.assertFalse(any(obj.get("infinityLayerRole") == "chart" for obj in fabric["slides"][0]["objects"]))

    def test_dark_photo_is_detected(self) -> None:
        dark = Image.new("RGB", (80, 80), (8, 8, 10))
        lit = Image.new("RGB", (80, 80), (180, 160, 140))
        self.assertTrue(compose.image_too_dark(_png_url(dark)))
        self.assertFalse(compose.image_too_dark(_png_url(lit)))


class PaletteTests(unittest.TestCase):
    def test_director_palette_is_kept(self) -> None:
        raw = {"bg": "#F8E8F0", "text": "#4A2438", "secondary": "#8A5A70", "accent": "#E27BA5"}
        palette = compose.structure_palette(raw)
        self.assertEqual(palette["bg"], "#F8E8F0")
        self.assertEqual(palette["text"], "#4A2438")
        self.assertEqual(palette["accent"], "#E27BA5")

    def test_missing_palette_uses_fallback(self) -> None:
        palette = compose.structure_palette({})
        self.assertEqual(palette["bg"], "#F0EEE9")
        self.assertEqual(palette["text"], "#351E28")


if __name__ == "__main__":
    unittest.main()
