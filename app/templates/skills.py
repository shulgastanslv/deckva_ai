"""Skill-specific visual templates. Subclass DefaultTemplate and override layouts."""

from __future__ import annotations

from typing import Any, ClassVar

from app.palette import Palette
from app.schemas import SlideContent
from app.fonts import current_font, scaled_size
from app.templates.base import (
    GAP,
    LINE_HEIGHT,
    SIZE_BODY,
    SIZE_META,
    L,
    callout_block,
    clip,
    content_start_y,
    counter,
    footer,
    grid,
    items_block,
    items_block_height,
    meta_handle,
    rect,
    slide,
    stack_height,
    text_block,
    text_h,
    textbox,
)
from app.templates.default import DefaultTemplate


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
    """How-to: 300px step digit and a one-word label in the carousel language."""

    skill_id: ClassVar[str | None] = "howto"
    step_size: ClassVar[int] = 300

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
        label_size = scaled_size(SIZE_META, kind="meta")
        number_top = lay.pad * 1.35
        objs.append(
            textbox(
                self.label("step"),
                left=lay.pad,
                top=number_top,
                width=lay.w * 0.4,
                font_size=label_size,
                font_family=current_font(),
                fill=palette.text,
                font_weight="600",
                text_align="left",
                line_height=LINE_HEIGHT,
                swibp_style="body",
                swibp_role="step",
            )
        )
        objs.append(
            textbox(
                f"{step_n:02d}",
                left=lay.pad,
                top=number_top + label_size + 6,
                width=lay.w - lay.pad * 2,
                height=self.step_size,
                font_size=self.step_size,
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
        total_h = stack_height(heading, body, items, callout, lay, head_size=48, body_size=self.body_px)
        zone_top = number_top + label_size + 6 + self.step_size + 8
        y = content_start_y(total_h, lay, zone_top=zone_top)

        head, bottom = text_block(
            heading,
            top=y,
            lay=lay,
            font_size=48,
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
                label=self.label("offer"),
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
        num_size = 168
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
        total_h = stack_height(
            heading,
            body,
            items,
            "",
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
            rows, _ = items_block(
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
        elif body:
            block, _ = text_block(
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


class StoryTemplate(DefaultTemplate):
    """Story / case: editorial quote bias."""

    skill_id: ClassVar[str | None] = "story"

    def design_defaults(self) -> dict[str, Any]:
        return {**super().design_defaults(), "accentBias": 0.75, "gridMode": "none", "photoRatio": 0.5}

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
        objs: list[dict[str, Any]] = [
            meta_handle(handle, lay, fill=palette.accent_text),
            counter(index, lay, fill=palette.accent_text),
            textbox(
                "“",
                left=lay.pad,
                top=lay.h * 0.28,
                width=120,
                font_size=scaled_size(70, kind="head"),
                font_family=current_font(),
                fill=palette.accent_text,
                font_weight="700",
                text_align="left",
                line_height=0.8,
                opacity=0.35,
                swibp_style="body",
            ),
        ]
        heading = clip(s.heading, 200)
        total_h = stack_height(heading, "", [], "", lay, head_size=50)
        y = content_start_y(total_h, lay)
        head, _ = text_block(
            heading,
            top=y,
            lay=lay,
            font_size=50,
            font_weight="bold",
            fill=palette.accent_text,
            swibp_style="heading",
        )
        objs.append(head)
        objs.extend(footer(lay, category, fill_cat=palette.accent_text, fill_arrow=palette.accent_text))
        return slide(palette.accent, objs, width=lay.w, height=lay.h)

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

        heading = clip(s.heading, 140)
        body = clip(s.body, 220) if s.body else ""
        items = s.items or []
        callout = clip(s.callout, 120) if s.callout else ""
        total_h = stack_height(heading, body, items, callout, lay, head_size=self.head_px, body_size=self.body_px)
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
            call_objs, _ = callout_block(callout, top=next_top, lay=lay, palette=palette)
            objs.extend(call_objs)
        objs.extend(footer(lay, category, fill_cat=palette.muted, fill_arrow=palette.text))
        return slide(palette.bg, objs, width=lay.w, height=lay.h)


class ComparisonTemplate(DefaultTemplate):
    """Comparison: two-column A / B split for items."""

    skill_id: ClassVar[str | None] = "comparison"

    def design_defaults(self) -> dict[str, Any]:
        return {**super().design_defaults(), "accentBias": 0.3, "gridMode": "none", "photoRatio": 0.44}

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

        heading = clip(s.heading, 120)
        body = clip(s.body, 160) if s.body else ""
        items = list(s.items or [])
        mid = max(1, (len(items) + 1) // 2) if items else 0
        left_items = items[:mid]
        right_items = items[mid:]

        col_w = (lay.w - lay.pad * 2 - 40) / 2
        head_h = text_h(heading, self.head_px, lay.w - lay.pad * 2)
        left_h = items_block_height(left_items, self.body_px, col_w) if left_items else 0
        right_h = items_block_height(right_items, self.body_px, col_w) if right_items else 0
        body_h = (GAP + text_h(body, self.body_px, lay.w - lay.pad * 2)) if body and not items else 0
        cols_h = max(left_h, right_h) + 40 if items else 0
        total_h = head_h + GAP + cols_h + body_h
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
            label_size = scaled_size(SIZE_META, kind="meta")
            objs.append(
                textbox(
                    self.label("a"),
                    left=lay.pad,
                    top=next_top,
                    width=col_w,
                    font_size=label_size,
                    font_family=current_font(),
                    fill=palette.text,
                    font_weight="700",
                    swibp_style="body",
                )
            )
            objs.append(
                textbox(
                    self.label("b"),
                    left=lay.pad + col_w + 40,
                    top=next_top,
                    width=col_w,
                    font_size=label_size,
                    font_family=current_font(),
                    fill=palette.text,
                    font_weight="700",
                    swibp_style="body",
                )
            )
            next_top += label_size + 20
            if left_items:
                left_rows, _ = items_block(
                    left_items,
                    top=next_top,
                    lay=lay,
                    font_size=self.body_px,
                    fill=palette.text,
                    marker_fill=palette.text,
                    left=lay.pad,
                    width=col_w,
                )
                objs.extend(left_rows)
            if right_items:
                right_rows, _ = items_block(
                    right_items,
                    top=next_top,
                    lay=lay,
                    font_size=self.body_px,
                    fill=palette.text,
                    marker_fill=palette.text,
                    left=lay.pad + col_w + 40,
                    width=col_w,
                )
                objs.extend(right_rows)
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


class ChecklistTemplate(DefaultTemplate):
    """Checklist: open-square markers, denser list stack."""

    skill_id: ClassVar[str | None] = "checklist"
    head_size: ClassVar[int] = 46

    def design_defaults(self) -> dict[str, Any]:
        return {**super().design_defaults(), "accentBias": 0.2, "gridMode": "none", "photoRatio": 0.4}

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

        heading = clip(s.heading, 120)
        body = clip(s.body, 120) if s.body else ""
        items = s.items or ([body] if body else [])
        callout = clip(s.callout, 100) if s.callout else ""
        # Prefer items as checklist rows
        total_h = stack_height(heading, "", items, callout, lay, head_size=self.head_px, body_size=28)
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
                font_size=28,
                fill=palette.text,
                marker_fill=palette.text,
                slide_index=index,
            )
            objs.extend(rows)
            next_top = bottom + GAP
        if callout:
            call_objs, _ = callout_block(
                callout, top=next_top, lay=lay, palette=palette, label=self.label("done")
            )
            objs.extend(call_objs)
        objs.extend(footer(lay, category, fill_cat=palette.muted, fill_arrow=palette.text))
        return slide(palette.bg, objs, width=lay.w, height=lay.h)


class MythsTemplate(DefaultTemplate):
    """Myths: myth label and truth callout, both in the carousel language."""

    skill_id: ClassVar[str | None] = "myths"

    def design_defaults(self) -> dict[str, Any]:
        return {**super().design_defaults(), "accentBias": 0.4, "gridMode": "none", "photoRatio": 0.42}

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

        heading = clip(s.heading, 140)
        body = clip(s.body, 180) if s.body else ""
        # heading = myth; callout (or body) = truth
        truth = clip(s.callout or body, 160) if (s.callout or body) else ""
        total_h = (
            scaled_size(SIZE_META, kind="meta")
            + 12
            + text_h(heading, self.head_px, lay.w - lay.pad * 2)
            + (GAP + text_h(truth, scaled_size(SIZE_BODY, kind="body"), lay.w - lay.pad * 2 - 32) + 48 if truth else 0)
        )
        y = content_start_y(total_h, lay)

        objs.append(
            textbox(
                self.label("myth"),
                left=lay.pad,
                top=y,
                width=280,
                font_size=scaled_size(SIZE_META, kind="meta"),
                font_family=current_font(),
                fill=palette.text,
                font_weight="700",
                text_align="left",
                line_height=LINE_HEIGHT,
                swibp_style="body",
            )
        )
        head, bottom = text_block(
            heading,
            top=y + scaled_size(SIZE_META, kind="meta") + 12,
            lay=lay,
            font_size=self.head_px,
            font_weight="bold",
            fill=palette.text,
            swibp_style="heading",
        )
        objs.append(head)
        if truth:
            call_objs, _ = callout_block(
                truth, top=bottom + GAP, lay=lay, palette=palette, label=self.label("truth")
            )
            objs.extend(call_objs)

        objs.extend(footer(lay, category, fill_cat=palette.muted, fill_arrow=palette.accent))
        return slide(palette.bg, objs, width=lay.w, height=lay.h)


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
        total_h = stack_height(heading, body, items, "", lay, head_size=48, body_size=self.body_px) + 8
        y = content_start_y(total_h, lay)

        objs.append(
            textbox(
                str(stage),
                left=lay.pad,
                top=y,
                width=num_w,
                font_size=64,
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
            font_size=48,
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
        rest = items[1:] if callout and items else (items[1:] if items and not callout else items)

        price_block_h = (text_h(price, 42, lay.w - lay.pad * 2 - 48) + 56) if price else 0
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
            font_size=44,
            font_weight="bold",
            fill=palette.text,
            swibp_style="heading",
        )
        objs.append(head)
        next_top = bottom + GAP
        if price:
            call_objs, next_top = callout_block(
                price, top=next_top, lay=lay, palette=palette, label=self.label("tier")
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
