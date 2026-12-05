"""Тестовый рендер Fabric-слайда в PNG.

Покрывает то, что собирают шаблоны CORA: Rect, Textbox, Image, Group.
Координаты Group — как в ``app.fabric.group``: left/top ребёнка относительно центра группы.
"""

from __future__ import annotations

import base64
import io
import os
import re
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageDraw, ImageFont

_FONT_INDEX: dict[str, Path] | None = None
_MAX_EDGE = 4096


def _font_dirs() -> list[Path]:
    dirs: list[Path] = []
    windir = os.environ.get("WINDIR")
    if windir:
        dirs.append(Path(windir) / "Fonts")
    dirs.extend(
        [
            Path("/usr/share/fonts/truetype/dejavu"),
            Path("/usr/share/fonts/truetype/liberation"),
            Path("/usr/share/fonts/truetype/freefont"),
            Path("/usr/share/fonts/truetype/noto"),
            Path("/Library/Fonts"),
            Path("/System/Library/Fonts"),
        ]
    )
    return [folder for folder in dirs if folder.is_dir()]


def _font_index() -> dict[str, Path]:
    global _FONT_INDEX
    if _FONT_INDEX is not None:
        return _FONT_INDEX
    found: dict[str, Path] = {}
    for folder in _font_dirs():
        for pattern in ("*.ttf", "*.otf", "*.TTF", "*.OTF"):
            for path in folder.glob(pattern):
                found.setdefault(path.stem.lower(), path)
    _FONT_INDEX = found
    return found


def _compact(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.lower())


def _weight_kind(weight: Any) -> str:
    if isinstance(weight, str) and weight.strip().lower() in {"bold", "bolder"}:
        return "bold"
    try:
        numeric = int(float(weight))
    except (TypeError, ValueError):
        return "regular"
    if numeric >= 650:
        return "bold"
    if numeric >= 500:
        return "semibold"
    return "regular"


def _find_font_file(family: str, kind: str) -> Path | None:
    index = _font_index()
    if not index:
        return None
    family_key = _compact(family)
    if family_key.startswith("segoeuisymbol") and "seguisym" in _font_index():
        return _font_index()["seguisym"]
    preferred = {
        "bold": ("bold", "semibold", "extrabold", "black", "medium"),
        "semibold": ("semibold", "medium", "bold"),
        "regular": ("regular", "book"),
    }[kind]
    skip_in_regular = ("bold", "italic", "oblique", "light", "thin", "black", "medium", "semibold")

    matches = [stem for stem in index if family_key and _compact(stem).startswith(family_key)]

    def rank(stem: str) -> tuple[int, int, int]:
        compact = _compact(stem)
        for order, token in enumerate(preferred):
            if token and token in compact:
                return (0, order, len(stem))
        if kind == "regular" and not any(token in compact for token in skip_in_regular):
            return (0, 20, len(stem))
        return (1, 0, len(stem))

    if matches:
        matches.sort(key=rank)
        if rank(matches[0])[0] == 0:
            return index[matches[0]]

    fallbacks = {
        "bold": ("segoeuib", "arialbd", "calibrib", "dejavusans-bold", "liberationsans-bold"),
        "semibold": ("segoeuisb", "segoeuib", "arialbd", "dejavusans-bold", "liberationsans-bold"),
        "regular": ("segoeui", "arial", "calibri", "dejavusans", "liberationsans-regular", "freesans"),
    }
    for name in fallbacks[kind]:
        if name in index:
            return index[name]
    return next(iter(index.values()), None)


def _parse_color(value: Any, *, opacity: float = 1.0) -> tuple[int, int, int, int] | None:
    if isinstance(value, dict) or value is None:
        return None
    raw = str(value).strip()
    if not raw or raw.lower() in {"none", "transparent"}:
        return None
    rgb: tuple[int, int, int]
    alpha = 255
    if raw.startswith("#"):
        hex_color = raw[1:]
        try:
            if len(hex_color) == 3:
                rgb = tuple(int(ch * 2, 16) for ch in hex_color)  # type: ignore[assignment]
            elif len(hex_color) == 4:
                rgb = tuple(int(ch * 2, 16) for ch in hex_color[:3])  # type: ignore[assignment]
                alpha = int(hex_color[3] * 2, 16)
            elif len(hex_color) == 6:
                rgb = (int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16))
            elif len(hex_color) == 8:
                rgb = (int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16))
                alpha = int(hex_color[6:8], 16)
            else:
                return None
        except ValueError:
            return None
    elif raw.lower().startswith("rgb"):
        nums = re.findall(r"[\d.]+", raw)
        if len(nums) < 3:
            return None
        rgb = tuple(max(0, min(255, int(float(nums[i])))) for i in range(3))  # type: ignore[assignment]
        if len(nums) >= 4:
            channel = float(nums[3])
            alpha = int(round((channel if channel <= 1 else channel / 255) * 255))
    else:
        return None
    alpha = int(round(alpha * max(0.0, min(1.0, opacity))))
    if alpha <= 0:
        return None
    return (rgb[0], rgb[1], rgb[2], alpha)


def _num(obj: dict[str, Any], key: str, default: float = 0.0) -> float:
    value = obj.get(key, default)
    if value is None or value == "":
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _top_left(
    obj: dict[str, Any], scale: float, dx: float, dy: float
) -> tuple[float, float, float, float]:
    width = abs(_num(obj, "width")) * abs(_num(obj, "scaleX", 1) or 1) * scale
    height = abs(_num(obj, "height")) * abs(_num(obj, "scaleY", 1) or 1) * scale
    x = _num(obj, "left") * scale + dx
    y = _num(obj, "top") * scale + dy
    origin_x = str(obj.get("originX") or "left")
    origin_y = str(obj.get("originY") or "top")
    if origin_x == "center":
        x -= width / 2
    elif origin_x == "right":
        x -= width
    if origin_y == "center":
        y -= height / 2
    elif origin_y == "bottom":
        y -= height
    return x, y, width, height


def _radius(obj: dict[str, Any], width: float, height: float, scale: float) -> float:
    clip = obj.get("clipPath") if isinstance(obj.get("clipPath"), dict) else None
    source = clip or obj
    rx = max(0.0, _num(source, "rx")) * scale
    ry = max(0.0, _num(source, "ry") or rx) * scale
    radius = min(rx, ry) if ry else rx
    if width <= 0 or height <= 0:
        return 0.0
    return max(0.0, min(radius, width / 2, height / 2))


def _fade(image: Image.Image, opacity: float) -> None:
    if opacity >= 0.999:
        return
    alpha = image.getchannel("A").point(lambda px, op=opacity: int(px * op))
    image.putalpha(alpha)


def _blit(base: Image.Image, sprite: Image.Image, x: int, y: int) -> None:
    if sprite.mode != "RGBA":
        sprite = sprite.convert("RGBA")
    if x < 0 or y < 0 or x + sprite.width > base.width or y + sprite.height > base.height:
        left = max(0, -x)
        top = max(0, -y)
        right = min(sprite.width, base.width - x)
        bottom = min(sprite.height, base.height - y)
        if right <= left or bottom <= top:
            return
        sprite = sprite.crop((left, top, right, bottom))
        x = max(0, x)
        y = max(0, y)
    base.paste(sprite, (x, y), sprite)


def _cover(image: Image.Image, width: int, height: int) -> Image.Image:
    scale = max(width / image.width, height / image.height)
    resized = image.resize(
        (max(1, int(round(image.width * scale))), max(1, int(round(image.height * scale)))),
        Image.Resampling.LANCZOS,
    )
    left = max(0, (resized.width - width) // 2)
    top = max(0, (resized.height - height) // 2)
    return resized.crop((left, top, left + width, top + height))


def _wrap(text: str, font: ImageFont.ImageFont, max_width: float) -> list[str]:
    lines: list[str] = []
    for paragraph in (text or "").split("\n"):
        if paragraph == "":
            lines.append("")
            continue
        current = ""
        for word in paragraph.split(" "):
            trial = word if not current else f"{current} {word}"
            if max_width <= 1 or font.getlength(trial) <= max_width:
                current = trial
                continue
            if current:
                lines.append(current)
            if max_width <= 1 or font.getlength(word) <= max_width:
                current = word
                continue
            chunk = ""
            for char in word:
                piece = chunk + char
                if chunk and font.getlength(piece) > max_width:
                    lines.append(chunk)
                    chunk = char
                else:
                    chunk = piece
            current = chunk
        lines.append(current)
    return lines or [""]


class FabricRenderer:
    def __init__(self, scale: float = 1.0) -> None:
        self.scale = scale
        self._images: dict[str, Image.Image | None] = {}
        self._fonts: dict[tuple[str, int, str], ImageFont.ImageFont] = {}

    def render_slide(self, slide: dict[str, Any]) -> Image.Image:
        width = min(_MAX_EDGE, max(1, int(round(_num(slide, "width", 1080) * self.scale))))
        height = min(_MAX_EDGE, max(1, int(round(_num(slide, "height", 1350) * self.scale))))
        background = _parse_color(slide.get("background")) or (255, 255, 255, 255)
        canvas = Image.new("RGBA", (width, height), background)
        for obj in slide.get("objects") or []:
            if isinstance(obj, dict):
                self._draw(canvas, obj, 0.0, 0.0)
        return canvas.convert("RGB")

    def _font(self, family: str, size: int, weight: Any) -> ImageFont.ImageFont:
        kind = _weight_kind(weight)
        px = max(1, int(size))
        key = (family or "", px, kind)
        cached = self._fonts.get(key)
        if cached is not None:
            return cached
        path = _find_font_file(family, kind)
        font: ImageFont.ImageFont
        if path is not None:
            font = ImageFont.truetype(str(path), size=px)
        else:
            try:
                font = ImageFont.load_default(size=px)
            except TypeError:
                font = ImageFont.load_default()
        self._fonts[key] = font
        return font

    def _load_image(self, src: str) -> Image.Image | None:
        if src in self._images:
            return self._images[src]
        image = self._decode_image(src)
        self._images[src] = image
        return image

    def _decode_image(self, src: str) -> Image.Image | None:
        try:
            if src.startswith("data:"):
                comma = src.find(",")
                if comma < 0:
                    return None
                raw = base64.b64decode(src[comma + 1 :], validate=False)
                return Image.open(io.BytesIO(raw)).convert("RGBA")
            path = Path(src)
            if path.is_file():
                return Image.open(path).convert("RGBA")
            if src.startswith("http://") or src.startswith("https://"):
                import httpx

                response = httpx.get(src, timeout=8.0, follow_redirects=True)
                response.raise_for_status()
                return Image.open(io.BytesIO(response.content)).convert("RGBA")
        except Exception:
            return None
        return None

    def _draw(self, canvas: Image.Image, obj: dict[str, Any], dx: float, dy: float) -> None:
        if obj.get("visible") is False:
            return
        opacity = max(0.0, min(1.0, _num(obj, "opacity", 1) or 0))
        if opacity <= 0.001:
            return
        kind = str(obj.get("type") or "").lower()
        if kind == "group":
            self._draw_group(canvas, obj, dx, dy, opacity)
            return
        angle = _num(obj, "angle")
        if opacity < 0.999 or abs(angle) > 0.05:
            layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
            self._draw_leaf(layer, obj, dx, dy)
            if abs(angle) > 0.05:
                x, y, width, height = _top_left(obj, self.scale, dx, dy)
                layer = layer.rotate(
                    -angle,
                    resample=Image.Resampling.BICUBIC,
                    center=(x + width / 2, y + height / 2),
                )
            _fade(layer, opacity)
            _blit(canvas, layer, 0, 0)
            return
        self._draw_leaf(canvas, obj, dx, dy)

    def _draw_group(
        self,
        canvas: Image.Image,
        obj: dict[str, Any],
        dx: float,
        dy: float,
        opacity: float,
    ) -> None:
        x, y, width, height = _top_left(obj, self.scale, dx, dy)
        layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        center_x = x + width / 2
        center_y = y + height / 2
        for child in obj.get("objects") or []:
            if isinstance(child, dict):
                self._draw(layer, child, center_x, center_y)
        angle = _num(obj, "angle")
        if abs(angle) > 0.05:
            layer = layer.rotate(
                -angle,
                resample=Image.Resampling.BICUBIC,
                center=(center_x, center_y),
            )
        _fade(layer, opacity)
        _blit(canvas, layer, 0, 0)

    def _draw_leaf(self, canvas: Image.Image, obj: dict[str, Any], dx: float, dy: float) -> None:
        kind = str(obj.get("type") or "").lower()
        if kind == "rect":
            self._draw_rect(canvas, obj, dx, dy)
        elif kind == "textbox":
            self._draw_text(canvas, obj, dx, dy)
        elif kind == "image":
            self._draw_image(canvas, obj, dx, dy)

    def _draw_rect(self, canvas: Image.Image, obj: dict[str, Any], dx: float, dy: float) -> None:
        x, y, width, height = _top_left(obj, self.scale, dx, dy)
        if width < 0.4 or height < 0.4:
            return
        radius = _radius(obj, width, height, self.scale)
        fill = _parse_color(obj.get("fill"))
        stroke = _parse_color(obj.get("stroke"))
        stroke_width = _num(obj, "strokeWidth") * self.scale
        if fill is None and (stroke is None or stroke_width <= 0):
            return
        draw = ImageDraw.Draw(canvas)
        box = (x, y, x + width, y + height)
        kwargs: dict[str, Any] = {}
        if fill is not None:
            kwargs["fill"] = fill
        if stroke is not None and stroke_width > 0:
            kwargs["outline"] = stroke
            kwargs["width"] = max(1, int(round(stroke_width)))
        draw.rounded_rectangle(box, radius=radius, **kwargs)

    def _draw_text(self, canvas: Image.Image, obj: dict[str, Any], dx: float, dy: float) -> None:
        text = str(obj.get("text") or "")
        if not text:
            return
        x, y, width, _height = _top_left(obj, self.scale, dx, dy)
        if width < 1:
            return
        font_size = max(1, int(round(_num(obj, "fontSize", 16) * self.scale)))
        font = self._font(str(obj.get("fontFamily") or ""), font_size, obj.get("fontWeight"))
        color = _parse_color(obj.get("fill")) or (0, 0, 0, 255)
        line_height = _num(obj, "lineHeight", 1.05) or 1.05
        step = max(1.0, font_size * line_height)
        align = str(obj.get("textAlign") or "left").lower()
        draw = ImageDraw.Draw(canvas)
        cursor_y = y
        for line in _wrap(text, font, width):
            if line:
                line_width = font.getlength(line)
                if align == "center":
                    cursor_x = x + max(0.0, (width - line_width) / 2)
                elif align in {"right", "end"}:
                    cursor_x = x + max(0.0, width - line_width)
                else:
                    cursor_x = x
                stroke = _parse_color(obj.get("stroke"))
                stroke_width = _num(obj, "strokeWidth")
                if stroke is not None and stroke_width > 0:
                    reach = max(1, int(round(stroke_width)))
                    for ox in range(-reach, reach + 1):
                        for oy in range(-reach, reach + 1):
                            if ox == 0 and oy == 0:
                                continue
                            draw.text((cursor_x + ox, cursor_y + oy), line, font=font, fill=stroke, anchor="la")
                draw.text((cursor_x, cursor_y), line, font=font, fill=color, anchor="la")
            cursor_y += step

    def _draw_image(self, canvas: Image.Image, obj: dict[str, Any], dx: float, dy: float) -> None:
        x, y, width, height = _top_left(obj, self.scale, dx, dy)
        box_w = max(1, int(round(width)))
        box_h = max(1, int(round(height)))
        radius = _radius(obj, width, height, self.scale)
        loaded = self._load_image(str(obj.get("src") or ""))
        if loaded is None:
            placeholder = _parse_color("#c8c2b8") or (200, 194, 184, 255)
            ImageDraw.Draw(canvas).rounded_rectangle(
                (x, y, x + width, y + height),
                radius=radius,
                fill=placeholder,
            )
            return
        fitted = _cover(loaded, box_w, box_h)
        if radius > 0:
            mask = Image.new("L", fitted.size, 0)
            ImageDraw.Draw(mask).rounded_rectangle(
                (0, 0, fitted.width, fitted.height),
                radius=radius,
                fill=255,
            )
            fitted.putalpha(ImageChops.multiply(fitted.getchannel("A"), mask))
        _blit(canvas, fitted, int(round(x)), int(round(y)))


def render_slide(slide: dict[str, Any], *, scale: float = 1.0) -> Image.Image:
    return FabricRenderer(scale).render_slide(slide)
