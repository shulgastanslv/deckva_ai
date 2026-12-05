"""Skill-specific visual templates. Subclass DefaultTemplate and override layouts."""

from __future__ import annotations

import re
from typing import Any, ClassVar

from app.palette import Palette, _rel_luminance
from app.schemas import SlideContent
from app.fonts import current_font, scaled_size
from app.templates.base import (
    GAP,
    LINE_HEIGHT,
    SIZE_BODY,
    SIZE_HEAD,
    SIZE_META,
    L,
    callout_block,
    clip,
    content_start_y,
    counter,
    footer,
    full_bleed_photo,
    grid,
    items_block,
    items_block_height,
    line_count,
    meta_handle,
    rect,
    slide,
    stack_height,
    text_block,
    text_h,
    textbox,
)
from app.templates.default import DefaultTemplate


def _head_px() -> int:
    return scaled_size(SIZE_HEAD)


def _body_px() -> int:
    return scaled_size(SIZE_BODY, kind="body")


def _meta_px() -> int:
    return scaled_size(SIZE_META, kind="meta")


class LaunchTemplate(DefaultTemplate):
    """Product launch: taller hero photo and a bold CTA bar."""

    skill_id: ClassVar[str | None] = "launch"

    def design_defaults(self) -> dict[str, Any]:
        return {**super().design_defaults(), "photoRatio": 0.52, "accentBias": 0.35, "gridMode": "none"}

    def layout_cover(
        self,
        s: SlideContent,
        lay: L,
        handle: str,
        category: str,
        palette: Palette,
        *,
        index: int,
        with_grid: bool,
        cover_src: str,
        photo_ratio: float = 0.52,
        cover_placement: str = "top",
        cover_rounded: bool = False,
    ) -> dict[str, Any]:
        return super().layout_cover(
            s,
            lay,
            handle,
            category,
            palette,
            index=index,
            with_grid=with_grid,
            cover_src=cover_src,
            photo_ratio=photo_ratio,
            cover_placement=cover_placement,
            cover_rounded=cover_rounded,
        )

    def layout_cta(
        self,
        s: SlideContent,
        lay: L,
        handle: str,
        category: str,
        palette: Palette,
        *,
        index: int,
        with_grid: bool,
    ) -> dict[str, Any]:
        objs: list[dict[str, Any]] = []
        if with_grid:
            objs.extend(grid(lay.w, lay.h, lay.step, palette))
        objs.append(meta_handle(handle, lay, fill=palette.text))
        objs.append(counter(index, lay, fill=palette.text))

        heading = clip(s.callout or s.heading, 120)
        body = clip(s.body, 140) if s.body else ""
        bar_h = text_h(heading, self.head_px, lay.w - lay.pad * 2 - 48) + 48
        body_h = (GAP + text_h(body, self.body_px, lay.w - lay.pad * 2)) if body else 0
        total_h = bar_h + body_h
        y = content_start_y(total_h, lay)

        objs.append(
            rect(
                left=lay.pad,
                top=y,
                width=lay.w - lay.pad * 2,
                height=bar_h,
                fill=palette.accent,
                swibp_slot="accent",
            )
        )
        head, _ = text_block(
            heading,
            top=y + 24,
            lay=lay,
            font_size=self.head_px,
            font_weight="bold",
            fill=palette.accent_text,
            swibp_style="heading",
            left=lay.pad + 24,
            width=lay.w - lay.pad * 2 - 48,
        )
        objs.append(head)
        if body:
            b, _ = text_block(
                body,
                top=y + bar_h + GAP,
                lay=lay,
                font_size=self.body_px,
                font_weight="500",
                fill=palette.text,
                swibp_style="body",
            )
            objs.append(b)
        objs.extend(footer(lay, category, fill_cat=palette.muted, fill_arrow=palette.text))
        return slide(palette.bg, objs, width=lay.w, height=lay.h)


class HowtoTemplate(DefaultTemplate):
    """How-to: a step digit, then the heading at the base type size."""

    skill_id: ClassVar[str | None] = "howto"

    def design_defaults(self) -> dict[str, Any]:
        return {**super().design_defaults(), "accentBias": 0.2, "gridMode": "none", "photoRatio": 0.42}

    def layout_content(
        self,
        s: SlideContent,
        lay: L,
        handle: str,
        category: str,
        palette: Palette,
        *,
        index: int,
        with_grid: bool,
    ) -> dict[str, Any]:
        objs: list[dict[str, Any]] = []
        if with_grid:
            objs.extend(grid(lay.w, lay.h, lay.step, palette))

        step_n = max(1, index)
        step_size = _head_px()
        number_top = lay.pad * 1.35
        objs.append(
            textbox(
                f"{step_n:02d}",
                left=lay.pad,
                top=number_top,
                width=lay.w - lay.pad * 2,
                height=step_size,
                font_size=step_size,
                font_family=current_font(),
                fill=palette.text,
                font_weight="700",
                text_align="left",
                line_height=1.0,
                swibp_style="heading",
                swibp_role="step",
            )
        )
        objs.append(meta_handle(handle, lay, fill=palette.text))
        objs.append(counter(index, lay, fill=palette.text))

        heading = clip(s.heading, 120)
        body = clip(s.body, 200) if s.body else ""
        items = s.items or []
        callout = clip(s.callout, 120) if s.callout else ""
        total_h = stack_height(heading, body, items, callout, lay, head_size=_head_px(), body_size=self.body_px)
        zone_top = number_top + step_size + 8
        y = content_start_y(total_h, lay, zone_top=zone_top)

        head, bottom = text_block(
            heading,
            top=y,
            lay=lay,
            font_size=_head_px(),
            font_weight="bold",
            fill=palette.text,
            swibp_style="heading",
        )
        objs.append(head)
        next_top = bottom + GAP
        if items:
            rows, bottom = items_block(
                items,
                top=next_top,
                lay=lay,
                font_size=self.body_px,
                fill=palette.text,
                marker_fill=palette.text,
                slide_index=index,
            )
            objs.extend(rows)
            next_top = bottom + GAP
        elif body:
            block, bottom = text_block(
                body,
                top=next_top,
                lay=lay,
                font_size=self.body_px,
                font_weight="500",
                fill=palette.text,
                swibp_style="body",
            )
            objs.append(block)
            next_top = bottom + GAP
        if callout:
            call_objs, _ = callout_block(callout, top=next_top, lay=lay, palette=palette)
            objs.extend(call_objs)

        objs.extend(footer(lay, category, fill_cat=palette.muted, fill_arrow=palette.text))
        return slide(palette.bg, objs, width=lay.w, height=lay.h)


class OfferTemplate(DefaultTemplate):
    """Offer: problem/solution callout, label in the carousel language."""

    skill_id: ClassVar[str | None] = "offer"

    def design_defaults(self) -> dict[str, Any]:
        return {**super().design_defaults(), "accentBias": 0.55, "gridMode": "none", "photoRatio": 0.46}

    def layout_content(
        self,
        s: SlideContent,
        lay: L,
        handle: str,
        category: str,
        palette: Palette,
        *,
        index: int,
        with_grid: bool,
    ) -> dict[str, Any]:
        objs: list[dict[str, Any]] = []
        if with_grid:
            objs.extend(grid(lay.w, lay.h, lay.step, palette))

        objs.append(meta_handle(handle, lay, fill=palette.text))
        objs.append(counter(index, lay, fill=palette.text))

        heading = clip(s.heading, 130)
        body = clip(s.body, 200) if s.body else ""
        items = s.items or []
        callout = clip(s.callout, 140) if s.callout else ""
        total_h = stack_height(
            heading, body, items, callout, lay, head_size=self.head_px, body_size=self.body_px
        )
        y = content_start_y(total_h, lay)

        head, bottom = text_block(
            heading,
            top=y,
            lay=lay,
            font_size=self.head_px,
            font_weight="bold",
            fill=palette.text,
            swibp_style="heading",
        )
        objs.append(head)
        next_top = bottom + GAP
        if items:
            rows, bottom = items_block(
                items,
                top=next_top,
                lay=lay,
                font_size=self.body_px,
                fill=palette.text,
                marker_fill=palette.text,
                slide_index=index,
            )
            objs.extend(rows)
            next_top = bottom + GAP
        elif body:
            block, bottom = text_block(
                body,
                top=next_top,
                lay=lay,
                font_size=self.body_px,
                font_weight="500",
                fill=palette.text,
                swibp_style="body",
            )
            objs.append(block)
            next_top = bottom + GAP
        if callout:
            call_objs, _ = callout_block(
                callout,
                top=next_top,
                lay=lay,
                palette=palette,
            )
            objs.extend(call_objs)

        objs.extend(footer(lay, category, fill_cat=palette.muted, fill_arrow=palette.accent))
        return slide(palette.bg, objs, width=lay.w, height=lay.h)


class TipsTemplate(DefaultTemplate):
    """Tips: accent panel with a plain index, the tip itself on the paper side."""

    skill_id: ClassVar[str | None] = "tips"
    head_size: ClassVar[int] = 48

    def design_defaults(self) -> dict[str, Any]:
        return {**super().design_defaults(), "accentBias": 0.15, "gridMode": "none", "photoRatio": 0.4}

    def layout_content(
        self,
        s: SlideContent,
        lay: L,
        handle: str,
        category: str,
        palette: Palette,
        *,
        index: int,
        with_grid: bool,
    ) -> dict[str, Any]:
        del with_grid
        panel_w = min(lay.w * 0.34, 380.0)
        tip_n = max(1, index)
        num_size = _head_px()
        objs: list[dict[str, Any]] = [
            rect(
                left=0,
                top=0,
                width=panel_w,
                height=lay.h,
                fill=palette.accent,
                swibp_slot="accent",
            ),
            textbox(
                f"{tip_n:02d}",
                left=16,
                top=(lay.h - num_size) / 2,
                width=panel_w - 32,
                height=num_size,
                font_size=num_size,
                font_family=current_font(),
                fill=palette.accent_text,
                font_weight="700",
                text_align="center",
                line_height=1.0,
                swibp_style="heading",
                swibp_slot="accent",
                swibp_role="tip",
            ),
            meta_handle(handle, lay, fill=palette.accent_text),
            counter(index, lay, fill=palette.text),
        ]

        content_left = panel_w + lay.pad * 0.75
        content_w = max(160.0, lay.w - content_left - lay.pad)
        heading = clip(s.heading, 110)
        body = clip(s.body, 240) if s.body else ""
        items = s.items or []
        callout = clip(s.callout, 120) if s.callout else ""
        total_h = stack_height(
            heading,
            body,
            items,
            callout,
            lay,
            head_size=self.head_px,
            body_size=self.body_px,
            width=content_w,
        )
        y = content_start_y(total_h, lay, zone_top=lay.pad * 1.6, zone_bottom=lay.h - lay.pad * 1.2)

        head, bottom = text_block(
            heading,
            top=y,
            lay=lay,
            font_size=self.head_px,
            font_weight="bold",
            fill=palette.text,
            swibp_style="heading",
            left=content_left,
            width=content_w,
        )
        objs.append(head)
        next_top = bottom + GAP
        if items:
            rows, next_top = items_block(
                items,
                top=next_top,
                lay=lay,
                font_size=self.body_px,
                fill=palette.text,
                marker_fill=palette.text,
                left=content_left,
                width=content_w,
                slide_index=index,
            )
            objs.extend(rows)
            next_top += GAP
        elif body:
            block, next_top = text_block(
                body,
                top=next_top,
                lay=lay,
                font_size=self.body_px,
                font_weight="500",
                fill=palette.text,
                swibp_style="body",
                left=content_left,
                width=content_w,
            )
            objs.append(block)
            next_top += GAP
        if callout:
            call_objs, _ = callout_block(
                callout,
                top=next_top,
                lay=lay,
                palette=palette,
                left=content_left,
                width=content_w,
            )
            objs.extend(call_objs)

        meta = scaled_size(SIZE_META, kind="meta")
        objs.append(
            textbox(
                clip(category, 24),
                left=content_left,
                top=lay.h - lay.pad - meta,
                width=content_w * 0.7,
                font_size=meta,
                font_family=current_font(),
                fill=palette.muted,
                font_weight="500",
                text_align="left",
                line_height=LINE_HEIGHT,
                swibp_style="body",
            )
        )
        objs.append(
            textbox(
                "→",
                left=lay.w - lay.pad - 48,
                top=lay.h - lay.pad - meta - 4,
                width=48,
                font_size=32,
                font_family=current_font(),
                fill=palette.text,
                font_weight="bold",
                text_align="right",
                line_height=LINE_HEIGHT,
                swibp_style="body",
                swibp_slot="accent",
            )
        )
        return slide(palette.bg, objs, width=lay.w, height=lay.h)


class _CaptionFrameTemplate(DefaultTemplate):
    """Full-bleed frame: a short caption on the picture, note and handle along the bottom.

    Cover caption is large and centered. Later captions sit in a different
    quiet spot on each slide. Palette, topic and copy stay with the generator.
    """

    # top ratio, align. Width always stays inside the side padding.
    _SPOTS: ClassVar[tuple[tuple[float, str], ...]] = (
        (0.22, "right"),
        (0.18, "center"),
        (0.52, "center"),
        (0.30, "left"),
    )

    def design_defaults(self) -> dict[str, Any]:
        return {**super().design_defaults(), "accentBias": 0.0, "gridMode": "none", "photoRatio": 1.0}

    def resolve_layout(
        self,
        s: SlideContent,
        *,
        index: int,
        total: int,
        design: dict[str, Any],
        photo: str,
        rng: Any,
    ) -> str:
        del s, photo, rng
        if index == 0 and bool(design.get("hasCover", True)):
            return "cover"
        if index == total - 1:
            return "cta"
        return "statement"

    def build_slide(
        self,
        s: SlideContent,
        *,
        index: int,
        total: int,
        lay: L,
        handle: str,
        category: str,
        cover_src: str,
        palette: Palette,
        rng: Any,
        design: dict[str, Any] | None = None,
        slide_photo: str = "",
    ) -> dict[str, Any]:
        self._frame_photo = (slide_photo or "").strip() or ((cover_src or "").strip() if index == 0 else "")
        return super().build_slide(
            s,
            index=index,
            total=total,
            lay=lay,
            handle=handle,
            category=category,
            cover_src=cover_src,
            palette=palette,
            rng=rng,
            design=design,
            slide_photo=slide_photo,
        )

    def layout_cover(
        self,
        s: SlideContent,
        lay: L,
        handle: str,
        category: str,
        palette: Palette,
        *,
        index: int,
        with_grid: bool,
        cover_src: str,
        photo_ratio: float = 1.0,
        cover_placement: str = "top",
        cover_rounded: bool = False,
    ) -> dict[str, Any]:
        del index, with_grid, photo_ratio, cover_placement, cover_rounded
        return self._frame(s, lay, handle, category, palette, hero=True, spot=None)

    def layout_content(
        self,
        s: SlideContent,
        lay: L,
        handle: str,
        category: str,
        palette: Palette,
        *,
        index: int,
        with_grid: bool,
    ) -> dict[str, Any]:
        del with_grid
        return self._frame(s, lay, handle, category, palette, hero=False, spot=self._SPOTS[(max(0, index) - 1) % len(self._SPOTS)])

    def layout_accent_quote(
        self,
        s: SlideContent,
        lay: L,
        handle: str,
        category: str,
        palette: Palette,
        *,
        index: int,
    ) -> dict[str, Any]:
        return self._frame(s, lay, handle, category, palette, hero=False, spot=self._SPOTS[(index - 1) % len(self._SPOTS)])

    def layout_cta(
        self,
        s: SlideContent,
        lay: L,
        handle: str,
        category: str,
        palette: Palette,
        *,
        index: int,
        with_grid: bool,
    ) -> dict[str, Any]:
        del with_grid
        return self._frame(s, lay, handle, category, palette, hero=False, spot=self._SPOTS[(index - 1) % len(self._SPOTS)])

    def _frame(
        self,
        s: SlideContent,
        lay: L,
        handle: str,
        category: str,
        palette: Palette,
        *,
        hero: bool,
        spot: tuple[float, str] | None,
    ) -> dict[str, Any]:
        photo = (getattr(self, "_frame_photo", "") or "").strip()
        on_photo = bool(photo)
        ink = "#F6F4F0" if on_photo else palette.text
        if hero:
            title_fill = palette.accent if (not on_photo or _rel_luminance(palette.accent) >= 0.42) else ink
        else:
            title_fill = ink
        objs: list[dict[str, Any]] = (
            full_bleed_photo(lay, photo, palette, dim=0.16 if on_photo else 0)
            if on_photo
            else [rect(left=0, top=0, width=lay.w, height=lay.h, fill=palette.bg)]
        )
        title = self._poster(s.heading)
        if hero:
            width = lay.w * 0.86
            size = self._fit(title, width, _head_px(), _meta_px(), 4)
            height = self._block_h(title, size, width, 0.9)
            top = max(lay.pad * 1.6, (lay.h - height) * 0.42)
            objs.append(self._type(title, lay, top, width, size, title_fill, "bold", 0.9, "center", "heading"))
        elif title and spot is not None:
            top_ratio, align = spot
            width = lay.w - lay.pad * 2
            size = self._fit(title, width, _head_px(), _meta_px(), 4)
            height = self._block_h(title, size, width, 1.05)
            top = lay.h * top_ratio
            floor = lay.h - lay.pad * 2.4 - height
            top = min(max(lay.pad, top), max(lay.pad, floor))
            objs.append(self._type(title, lay, top, width, size, title_fill, "bold", 1.05, align, "heading"))
        objs.extend(self._foot(lay, handle, self._note(s, category), ink))
        return slide(palette.bg, objs, width=lay.w, height=lay.h)

    def _foot(self, lay: L, handle: str, note: str, fill: str) -> list[dict[str, Any]]:
        meta = _meta_px()
        top = lay.h - lay.pad * 0.85 - meta * 2.2
        width = lay.w - lay.pad * 2
        out = []
        if note:
            out.append(self._type(note, lay, top, width * 0.62, meta, fill, "500", 1.2, "left", "body"))
        if handle:
            out.append(self._type(handle, lay, top, width * 0.38, meta, fill, "500", 1.15, "right", "body", left=lay.w - lay.pad - width * 0.38))
        return out

    def _type(
        self,
        text: str,
        lay: L,
        top: float,
        width: float,
        font_size: int,
        fill: str,
        weight: str,
        line_height: float,
        align: str,
        style: str,
        *,
        left: float | None = None,
    ) -> dict[str, Any]:
        if left is None:
            if align == "left":
                left = lay.pad
            elif align == "right":
                left = lay.w - lay.pad - width
            else:
                left = (lay.w - width) / 2
        return textbox(
            text,
            left=left,
            top=top,
            width=width,
            height=self._block_h(text, font_size, width, line_height),
            font_size=font_size,
            font_family=current_font(),
            fill=fill,
            font_weight=weight,
            text_align=align,
            line_height=line_height,
            swibp_style=style,
            swibp_role="handle" if style == "body" and text.startswith("@") else None,
        )

    @staticmethod
    def _note(s: SlideContent, category: str) -> str:
        body = " ".join((s.body or "").split())
        items = [ " ".join(str(item).split()) for item in (s.items or []) if str(item).strip() ]
        callout = " ".join((s.callout or "").split())
        parts = [part for part in (body, " · ".join(items), callout) if part]
        if parts:
            return parts[0] if len(parts) == 1 else parts[0]
        return category.strip()

    @staticmethod
    def _poster(text: str) -> str:
        words = [word for word in (text or "").upper().split() if word]
        if 1 < len(words) <= 4:
            return "\n".join(words)
        return " ".join(words)

    @staticmethod
    def _fit(text: str, width: float, max_size: int, min_size: int, max_lines: int) -> int:
        size = max_size
        while size > min_size and line_count(text, size, width) > max_lines:
            size -= 2
        return size

    @staticmethod
    def _block_h(text: str, font_size: int, width: float, line_height: float) -> float:
        return line_count(text or " ", font_size, width) * font_size * line_height + font_size * 0.15


class StoryTemplate(_CaptionFrameTemplate):
    """Case: one caption on a full-bleed frame."""

    skill_id: ClassVar[str | None] = "story"


class ComparisonTemplate(_CaptionFrameTemplate):
    """Comparison: the same frame, caption moves from slide to slide."""

    skill_id: ClassVar[str | None] = "comparison"


_LEAD_NUM = re.compile(r"^\d+\s*[\.\)]\s*")


class ChecklistTemplate(DefaultTemplate):
    """Checklist like a pinned editorial: full-bleed cover, then flat numbered slides.

    Colors, topic and copy stay with the generator. This class only places them.
    """

    skill_id: ClassVar[str | None] = "checklist"

    def design_defaults(self) -> dict[str, Any]:
        return {**super().design_defaults(), "accentBias": 0.0, "gridMode": "none", "photoRatio": 1.0}

    def resolve_layout(
        self,
        s: SlideContent,
        *,
        index: int,
        total: int,
        design: dict[str, Any],
        photo: str,
        rng: Any,
    ) -> str:
        del s, photo, rng
        if index == 0 and bool(design.get("hasCover", True)):
            return "cover"
        if index == total - 1:
            return "cta"
        return "statement"

    def layout_cover(
        self,
        s: SlideContent,
        lay: L,
        handle: str,
        category: str,
        palette: Palette,
        *,
        index: int,
        with_grid: bool,
        cover_src: str,
        photo_ratio: float = 1.0,
        cover_placement: str = "top",
        cover_rounded: bool = False,
    ) -> dict[str, Any]:
        del with_grid, photo_ratio, cover_placement, cover_rounded
        on_photo = bool((cover_src or "").strip())
        ink = "#F6F4F1" if on_photo else palette.text
        objs: list[dict[str, Any]] = full_bleed_photo(lay, cover_src, palette, dim=0.28 if on_photo else 0)
        if not on_photo:
            objs = [rect(left=0, top=0, width=lay.w, height=lay.h, fill=palette.bg, swibp_slot="image")]
        objs.extend(self._chrome(lay, index, handle, ink))
        self._cover_copy(objs, s, lay, category, title_fill=palette.accent, ink=ink)
        return slide(palette.bg, objs, width=lay.w, height=lay.h)

    def layout_content(
        self,
        s: SlideContent,
        lay: L,
        handle: str,
        category: str,
        palette: Palette,
        *,
        index: int,
        with_grid: bool,
    ) -> dict[str, Any]:
        del with_grid, category
        return self._flat(s, lay, handle, palette, index=index, numbered=True)

    def layout_accent_quote(
        self,
        s: SlideContent,
        lay: L,
        handle: str,
        category: str,
        palette: Palette,
        *,
        index: int,
    ) -> dict[str, Any]:
        del category
        return self._flat(s, lay, handle, palette, index=index, numbered=True)

    def layout_cta(
        self,
        s: SlideContent,
        lay: L,
        handle: str,
        category: str,
        palette: Palette,
        *,
        index: int,
        with_grid: bool,
    ) -> dict[str, Any]:
        del with_grid, category
        return self._flat(s, lay, handle, palette, index=index, numbered=False)

    def _flat(
        self,
        s: SlideContent,
        lay: L,
        handle: str,
        palette: Palette,
        *,
        index: int,
        numbered: bool,
    ) -> dict[str, Any]:
        objs: list[dict[str, Any]] = [
            rect(left=0, top=0, width=lay.w, height=lay.h, fill=palette.bg),
        ]
        objs.extend(self._chrome(lay, index, handle, palette.text))
        width = lay.w - lay.pad * 2
        title = self._title(s.heading, index if numbered else None)
        head_size = self._fit_size(title, width, _head_px(), _meta_px(), 4)
        head_h = self._block_h(title, head_size, width, 0.92)
        top = lay.h * 0.16
        objs.append(
            self._type(
                title,
                left=lay.pad,
                top=top,
                width=width,
                height=head_h,
                font_size=head_size,
                fill=palette.text,
                weight="bold",
                line_height=0.92,
                style="heading",
            )
        )
        body = self._copy(s)
        if body:
            body_size = _body_px()
            body_top = top + head_h + lay.h * 0.055
            objs.append(
                self._type(
                    body,
                    left=lay.pad,
                    top=body_top,
                    width=width * 0.92,
                    height=self._block_h(body, body_size, width * 0.92, 1.28),
                    font_size=body_size,
                    fill=palette.text,
                    weight="500",
                    line_height=1.28,
                    style="body",
                )
            )
        return slide(palette.bg, objs, width=lay.w, height=lay.h)

    def _cover_copy(
        self,
        objs: list[dict[str, Any]],
        s: SlideContent,
        lay: L,
        category: str,
        *,
        title_fill: str,
        ink: str,
    ) -> None:
        width = lay.w - lay.pad * 2
        meta = _meta_px()
        kicker = self._kicker(s, category)
        title = self._title(s.heading, None)
        body = self._copy(s)
        title_size = self._fit_size(title, width, _head_px(), _meta_px(), 4)
        body_size = _body_px()
        kicker_h = self._block_h(kicker, meta, width, 1.15) if kicker else 0
        title_h = self._block_h(title, title_size, width, 0.9)
        body_h = self._block_h(body, body_size, width * 0.92, 1.25) if body else 0
        gap = lay.h * 0.018
        tag_top = lay.h - lay.pad * 0.85 - meta
        stack_h = kicker_h + (gap if kicker else 0) + title_h + (gap * 1.4 if body else 0) + body_h
        top = tag_top - lay.h * 0.04 - stack_h
        top = max(lay.pad * 2.1, top)
        cursor = top
        if kicker:
            objs.append(
                self._type(
                    kicker,
                    left=lay.pad,
                    top=cursor,
                    width=width,
                    height=kicker_h,
                    font_size=meta,
                    fill=ink,
                    weight="500",
                    line_height=1.15,
                    style="body",
                    spacing=140,
                )
            )
            cursor += kicker_h + gap
        objs.append(
            self._type(
                title,
                left=lay.pad,
                top=cursor,
                width=width,
                height=title_h,
                font_size=title_size,
                fill=title_fill,
                weight="bold",
                line_height=0.9,
                style="heading",
            )
        )
        cursor += title_h + gap * 1.4
        if body:
            objs.append(
                self._type(
                    body,
                    left=lay.pad,
                    top=cursor,
                    width=width * 0.9,
                    height=body_h,
                    font_size=body_size,
                    fill=ink,
                    weight="500",
                    line_height=1.25,
                    style="body",
                )
            )
        left_tag = f"[{category.strip()}]" if category.strip() else ""
        right_tag = f"[{s.tag.strip()}]" if (s.tag or "").strip() else ""
        if left_tag:
            objs.append(
                self._type(
                    left_tag,
                    left=lay.pad,
                    top=tag_top,
                    width=width * 0.55,
                    height=meta * 1.4,
                    font_size=meta,
                    fill=ink,
                    weight="500",
                    line_height=1.1,
                    style="body",
                )
            )
        if right_tag:
            objs.append(
                self._type(
                    right_tag,
                    left=lay.pad + width * 0.4,
                    top=tag_top,
                    width=width * 0.6,
                    height=meta * 1.4,
                    font_size=meta,
                    fill=ink,
                    weight="500",
                    line_height=1.1,
                    style="body",
                    align="right",
                )
            )

    def _chrome(self, lay: L, index: int, handle: str, fill: str) -> list[dict[str, Any]]:
        meta = _meta_px()
        top = lay.pad * 0.72
        width = lay.w - lay.pad * 2
        slot = width / 3
        common = dict(
            top=top,
            height=meta * 1.5,
            font_size=meta,
            fill=fill,
            weight="500",
            line_height=1.0,
            style="body",
            spacing=40,
        )
        return [
            self._type(f"[{index + 1}]", left=lay.pad, width=slot, align="left", **common),
            self._type(handle, left=lay.pad + slot, width=slot, align="center", **common),
            self._type(">>>", left=lay.pad + slot * 2, width=slot, align="right", **common),
        ]

    def _type(
        self,
        text: str,
        *,
        left: float,
        top: float,
        width: float,
        height: float,
        font_size: int,
        fill: str,
        weight: str,
        line_height: float,
        style: str,
        align: str = "left",
        spacing: int = 0,
    ) -> dict[str, Any]:
        return textbox(
            text,
            left=left,
            top=top,
            width=width,
            height=height,
            font_size=font_size,
            font_family=current_font(),
            fill=fill,
            font_weight=weight,
            text_align=align,
            line_height=line_height,
            char_spacing=spacing,
            swibp_style=style,
        )

    @staticmethod
    def _title(heading: str, number: int | None) -> str:
        text = _LEAD_NUM.sub("", " ".join((heading or "").split())).upper()
        if number is None or not text:
            return text
        return f"{number}. {text}"

    @staticmethod
    def _copy(s: SlideContent) -> str:
        parts: list[str] = []
        body = " ".join((s.body or "").split())
        if body:
            parts.append(body)
        for raw in s.items or []:
            line = " ".join(str(raw).split())
            if line and line not in parts:
                parts.append(line)
        callout = " ".join((s.callout or "").split())
        if callout and callout not in parts:
            parts.append(callout)
        return "\n\n".join(parts)

    @staticmethod
    def _kicker(s: SlideContent, category: str) -> str:
        tag = " ".join((s.tag or "").split())
        cat = " ".join((category or "").split())
        if tag and cat and tag.lower() != cat.lower():
            return f"{cat.lower()} // {tag.lower()}"
        return (tag or cat).lower()

    @staticmethod
    def _fit_size(text: str, width: float, max_size: int, min_size: int, max_lines: int) -> int:
        size = max_size
        while size > min_size and line_count(text, size, width) > max_lines:
            size -= 4
        return size

    @staticmethod
    def _block_h(text: str, font_size: int, width: float, line_height: float) -> float:
        return line_count(text, font_size, width) * font_size * line_height + font_size * 0.25


class MythsTemplate(DefaultTemplate):
    """Myth / truth as a centered caption on a full-bleed frame.

    Cover is a large stacked title. Every later slide is (n):, the claim,
    then the line under it. Palette, topic and copy stay with the generator.
    """

    skill_id: ClassVar[str | None] = "myths"

    def design_defaults(self) -> dict[str, Any]:
        return {**super().design_defaults(), "accentBias": 0.0, "gridMode": "none", "photoRatio": 1.0}

    def resolve_layout(
        self,
        s: SlideContent,
        *,
        index: int,
        total: int,
        design: dict[str, Any],
        photo: str,
        rng: Any,
    ) -> str:
        del s, photo, rng
        if index == 0 and bool(design.get("hasCover", True)):
            return "cover"
        if index == total - 1:
            return "cta"
        return "statement"

    def build_slide(
        self,
        s: SlideContent,
        *,
        index: int,
        total: int,
        lay: L,
        handle: str,
        category: str,
        cover_src: str,
        palette: Palette,
        rng: Any,
        design: dict[str, Any] | None = None,
        slide_photo: str = "",
    ) -> dict[str, Any]:
        photo = (slide_photo or "").strip() or ((cover_src or "").strip() if index == 0 else "")
        self._frame_photo = photo
        return super().build_slide(
            s,
            index=index,
            total=total,
            lay=lay,
            handle=handle,
            category=category,
            cover_src=cover_src,
            palette=palette,
            rng=rng,
            design=design,
            slide_photo=slide_photo,
        )

    def layout_cover(
        self,
        s: SlideContent,
        lay: L,
        handle: str,
        category: str,
        palette: Palette,
        *,
        index: int,
        with_grid: bool,
        cover_src: str,
        photo_ratio: float = 1.0,
        cover_placement: str = "top",
        cover_rounded: bool = False,
    ) -> dict[str, Any]:
        del handle, category, with_grid, photo_ratio, cover_placement, cover_rounded
        ink, objs = self._frame(lay, palette, cover_src or getattr(self, "_frame_photo", ""))
        meta = _meta_px()
        objs.append(self._line(f"({index}):", lay, lay.pad * 0.85, meta, ink, "600", 1.0, "body", width=lay.w * 0.4, align="left"))
        title = self._poster(s.heading)
        subtitle = self._plain(s.body)
        width = lay.w * 0.86
        title_size = self._fit(title, width, _head_px(), _meta_px(), 4)
        sub_size = _body_px()
        title_h = self._height(title, title_size, width, 0.9)
        sub_h = self._height(subtitle, sub_size, width * 0.72, 1.2) if subtitle else 0
        gap = lay.h * 0.028
        stack = title_h + (gap + sub_h if subtitle else 0)
        top = max(lay.pad * 2.2, (lay.h - stack) * 0.56)
        objs.append(self._line(title, lay, top, title_size, ink, "bold", 0.9, "heading", width=width))
        if subtitle:
            objs.append(self._line(subtitle, lay, top + title_h + gap, sub_size, ink, "500", 1.2, "body", width=width * 0.72))
        return slide(palette.bg, objs, width=lay.w, height=lay.h)

    def layout_content(
        self,
        s: SlideContent,
        lay: L,
        handle: str,
        category: str,
        palette: Palette,
        *,
        index: int,
        with_grid: bool,
    ) -> dict[str, Any]:
        del handle, category, with_grid
        return self._note(s, lay, palette, index=index)

    def layout_accent_quote(
        self,
        s: SlideContent,
        lay: L,
        handle: str,
        category: str,
        palette: Palette,
        *,
        index: int,
    ) -> dict[str, Any]:
        del handle, category
        return self._note(s, lay, palette, index=index)

    def layout_cta(
        self,
        s: SlideContent,
        lay: L,
        handle: str,
        category: str,
        palette: Palette,
        *,
        index: int,
        with_grid: bool,
    ) -> dict[str, Any]:
        del handle, category, with_grid
        return self._note(s, lay, palette, index=index)

    def _note(self, s: SlideContent, lay: L, palette: Palette, *, index: int) -> dict[str, Any]:
        ink, objs = self._frame(lay, palette, getattr(self, "_frame_photo", ""))
        width = lay.w * 0.78
        claim = self._claim(s.heading)
        detail = self._plain(s.body)
        extra = [self._plain(item) for item in (s.items or []) if self._plain(item)]
        if extra and not detail:
            detail = "\n".join(extra)
        elif extra:
            detail = detail + "\n" + "\n".join(extra)
        punch = self._plain(s.callout)
        index_size = _meta_px()
        claim_size = self._fit(claim, width, _head_px(), _meta_px(), 3)
        detail_size = _body_px()
        punch_size = _head_px()
        gap = lay.h * 0.02
        parts: list[tuple[str, int, str, float, str]] = [
            (f"({index}):", index_size, "600", 1.05, "body"),
        ]
        if claim:
            parts.append((claim, claim_size, "bold", 1.05, "heading"))
        if detail:
            parts.append((detail, detail_size, "500", 1.18, "body"))
        if punch:
            parts.append((punch, punch_size, "bold", 1.12, "heading"))
        heights = [self._height(text, size, width, lh) for text, size, _w, lh, _st in parts]
        stack = sum(heights) + gap * (len(parts) - 1)
        top = max(lay.pad, (lay.h - stack) / 2)
        for (text, size, weight, lh, style), height in zip(parts, heights):
            objs.append(self._line(text, lay, top, size, ink, weight, lh, style, width=width))
            top += height + gap
        return slide(palette.bg, objs, width=lay.w, height=lay.h)

    def _frame(self, lay: L, palette: Palette, photo: str) -> tuple[str, list[dict[str, Any]]]:
        src = (photo or "").strip()
        if src:
            return "#F7F7F5", full_bleed_photo(lay, src, palette, dim=0.18)
        return palette.text, [rect(left=0, top=0, width=lay.w, height=lay.h, fill=palette.bg)]

    def _line(
        self,
        text: str,
        lay: L,
        top: float,
        font_size: int,
        fill: str,
        weight: str,
        line_height: float,
        style: str,
        *,
        width: float,
        align: str = "center",
    ) -> dict[str, Any]:
        left = lay.pad if align == "left" else (lay.w - width) / 2
        return textbox(
            text,
            left=left,
            top=top,
            width=width,
            height=self._height(text, font_size, width, line_height),
            font_size=font_size,
            font_family=current_font(),
            fill=fill,
            font_weight=weight,
            text_align=align,
            line_height=line_height,
            swibp_style=style,
        )

    @staticmethod
    def _plain(text: str) -> str:
        return " ".join((text or "").split())

    @classmethod
    def _poster(cls, text: str) -> str:
        words = cls._plain(text).split()
        if 1 < len(words) <= 4:
            return "\n".join(words)
        return " ".join(words)

    @staticmethod
    def _claim(text: str) -> str:
        clean = " ".join((text or "").split())
        if not clean:
            return ""
        if clean.startswith(("—", "–", "-")):
            return clean
        return f"— {clean}"

    @staticmethod
    def _fit(text: str, width: float, max_size: int, min_size: int, max_lines: int) -> int:
        size = max_size
        while size > min_size and line_count(text, size, width) > max_lines:
            size -= 2
        return size

    @staticmethod
    def _height(text: str, font_size: int, width: float, line_height: float) -> float:
        return line_count(text or " ", font_size, width) * font_size * line_height + font_size * 0.2


class FrameworkTemplate(DefaultTemplate):
    """Framework: plain stage number, no badge behind it."""

    skill_id: ClassVar[str | None] = "framework"

    def design_defaults(self) -> dict[str, Any]:
        return {**super().design_defaults(), "accentBias": 0.25, "gridMode": "none", "photoRatio": 0.4}

    def layout_content(
        self,
        s: SlideContent,
        lay: L,
        handle: str,
        category: str,
        palette: Palette,
        *,
        index: int,
        with_grid: bool,
    ) -> dict[str, Any]:
        objs: list[dict[str, Any]] = []
        if with_grid:
            objs.extend(grid(lay.w, lay.h, lay.step, palette))
        objs.append(meta_handle(handle, lay, fill=palette.text))
        objs.append(counter(index, lay, fill=palette.text))

        stage = max(1, index)
        heading = clip(s.heading, 120)
        body = clip(s.body, 200) if s.body else ""
        items = s.items or []
        num_w = 88
        total_h = stack_height(heading, body, items, "", lay, head_size=_head_px(), body_size=self.body_px) + 8
        y = content_start_y(total_h, lay)

        objs.append(
            textbox(
                str(stage),
                left=lay.pad,
                top=y,
                width=num_w,
                font_size=_head_px(),
                font_family=current_font(),
                fill=palette.text,
                font_weight="700",
                text_align="left",
                line_height=1.0,
                swibp_style="heading",
                swibp_role="step",
            )
        )
        head, bottom = text_block(
            heading,
            top=y + 8,
            lay=lay,
            font_size=_head_px(),
            font_weight="bold",
            fill=palette.text,
            swibp_style="heading",
            left=lay.pad + num_w,
            width=lay.w - lay.pad * 2 - num_w,
        )
        objs.append(head)
        next_top = bottom + GAP
        if items:
            rows, _ = items_block(
                items,
                top=next_top,
                lay=lay,
                font_size=self.body_px,
                fill=palette.text,
                marker_fill=palette.text,
                slide_index=index,
            )
            objs.extend(rows)
        elif body:
            block, _ = text_block(
                body,
                top=next_top,
                lay=lay,
                font_size=self.body_px,
                font_weight="500",
                fill=palette.text,
                swibp_style="body",
            )
            objs.append(block)

        objs.extend(footer(lay, category, fill_cat=palette.muted, fill_arrow=palette.text))
        return slide(palette.bg, objs, width=lay.w, height=lay.h)


class PricingTemplate(DefaultTemplate):
    """Pricing: tier callout card as the visual anchor."""

    skill_id: ClassVar[str | None] = "pricing"

    def design_defaults(self) -> dict[str, Any]:
        return {**super().design_defaults(), "accentBias": 0.35, "gridMode": "none", "photoRatio": 0.38}

    def layout_content(
        self,
        s: SlideContent,
        lay: L,
        handle: str,
        category: str,
        palette: Palette,
        *,
        index: int,
        with_grid: bool,
    ) -> dict[str, Any]:
        objs: list[dict[str, Any]] = []
        if with_grid:
            objs.extend(grid(lay.w, lay.h, lay.step, palette))
        objs.append(meta_handle(handle, lay, fill=palette.text))
        objs.append(counter(index, lay, fill=palette.text))

        heading = clip(s.heading, 100)
        body = clip(s.body, 160) if s.body else ""
        items = s.items or []
        callout = clip(s.callout, 80) if s.callout else ""
        price = callout or (items[0] if items else "")
        rest = items if callout else items[1:]

        price_block_h = text_h(price, 42, lay.w - lay.pad * 2) if price else 0
        total_h = (
            text_h(heading, 44, lay.w - lay.pad * 2)
            + (GAP + price_block_h if price else 0)
            + (GAP + items_block_height(rest, self.body_px, lay.w - lay.pad * 2) if rest else 0)
            + (GAP + text_h(body, self.body_px, lay.w - lay.pad * 2) if body and not rest else 0)
        )
        y = content_start_y(total_h, lay)

        head, bottom = text_block(
            heading,
            top=y,
            lay=lay,
            font_size=_head_px(),
            font_weight="bold",
            fill=palette.text,
            swibp_style="heading",
        )
        objs.append(head)
        next_top = bottom + GAP
        if price:
            call_objs, next_top = callout_block(
                price, top=next_top, lay=lay, palette=palette
            )
            objs.extend(call_objs)
            next_top += GAP
        if rest:
            rows, _ = items_block(
                rest,
                top=next_top,
                lay=lay,
                font_size=self.body_px,
                fill=palette.text,
                marker_fill=palette.text,
                slide_index=index,
            )
            objs.extend(rows)
        elif body:
            block, _ = text_block(
                body,
                top=next_top,
                lay=lay,
                font_size=self.body_px,
                font_weight="500",
                fill=palette.text,
                swibp_style="body",
            )
            objs.append(block)

        objs.extend(footer(lay, category, fill_cat=palette.muted, fill_arrow=palette.accent))
        return slide(palette.bg, objs, width=lay.w, height=lay.h)


# All skill template classes (for registry import)
SKILL_TEMPLATE_CLASSES: list[type[DefaultTemplate]] = [
    LaunchTemplate,
    HowtoTemplate,
    OfferTemplate,
    TipsTemplate,
    StoryTemplate,
    ComparisonTemplate,
    ChecklistTemplate,
    MythsTemplate,
    FrameworkTemplate,
    PricingTemplate,
]
