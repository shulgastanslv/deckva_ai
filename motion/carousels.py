"""Render the editable English photo decks and the cover contact sheet."""
import json
import re
from PIL import Image, ImageOps
from graphics import (ROOT, ASSETS, WHITE, sk, RECT, color, paint, text, box,
                      line, star, arrow, image, save_jpg, typeset)

DECKS = json.loads((ROOT / "decks.json").read_text("utf-8"))
OUT = ROOT / "carousels"


def path(i, j=0):
    return OUT / DECKS[i]["name"] / f"{j+1:02}.jpg"


def slide(deck, j, editing=False):
    name = deck["style"]
    css = ROOT.parent / "app" / "styles" / ("s_" + name) / (name + ".css")
    palette = dict(re.findall(r"--([\w-]+): #(\w+);", css.read_text("utf-8")))
    fg, bg, accent = (palette[k] for k in ("text", "bg", "accent"))
    item = deck["slides"][j]
    title, copy = item["title"].splitlines(), item["copy"].splitlines()
    brand, theme = deck["brand"], deck["theme"]
    count = f"{j+1:02}  /  {len(deck['slides']):02}"
    surface = sk.Surface(1080, 1350)
    c = surface.getCanvas()
    c.clear(color(bg))

    def photo(x=0, y=0, w=1080, h=1350, r=0, mono=False, focus=(.5, .5), src=None):
        src = item["photo"] if src is None else src
        with Image.open(ASSETS / f"{src:02}.jpg") as original:
            im = ImageOps.fit(original, (w, h), Image.Resampling.LANCZOS, centering=focus)
        if mono:
            im = ImageOps.grayscale(im).convert("RGB")
        bitmap = sk.Image.frombytes(im.convert("RGBA").tobytes(), (w, h),
                                    sk.ColorType.kRGBA_8888_ColorType)
        image(c, bitmap, x, y, w, h, r)

    def shade(stops, tint="090911"):
        shader = sk.GradientShader.MakeLinear([(0, 0), (0, 1350)],
                                             [color(tint, v) for _, v in stops],
                                             [p for p, _ in stops])
        c.drawRect(RECT(0, 0, 1080, 1350), sk.Paint(Shader=shader))

    def meta(s, x, y, align="left", col=fg):
        text(c, s, x, y, 26, col, "bold", align, .065)

    def body(x, y, align="left", col=fg, size=37):
        for k, row in enumerate(copy):
            text(c, row, x, y + k * size * 1.28, size, col, "body", align, -.02, 934)

    def footer(col=fg, arrow_col=None):
        meta(brand, 62, 1280, col=col)
        if j < len(deck["slides"]) - 1:
            arrow(c, 985, 1270, 62, arrow_col or col)
        else:
            star(c, 986, 1270, 25, arrow_col or col, 8)

    if name == "vibe":
        photo(focus=(.5, .45))
        shade([(0, .52), (.33, .28), (.64, .03), (1, .62)], "160909")
        box(c, 60, 52, 206, 57, 0, fg, .85, 2)
        meta(theme, 163, 90, "center")
        meta(count, 1016, 90, "right")
        star(c, 113, 225, 59, accent, 10, -10)
        text(c, title[0], 55, 396, 121, fg, "wide", track=-.055)
        text(c, title[1], 48, 650 if not j else 554, 302 if not j else 170,
             accent, "wide", track=-.065)
        body(62, 1110)
        footer(arrow_col=accent)

    elif name == "mood":
        meta(theme, 64, 92)
        for angle in (-32, 32):
            c.save()
            c.rotate(angle, 540, 82)
            c.drawOval(RECT(490, 62, 100, 40), paint(accent, 1, 2.5))
            c.restore()
        meta(brand, 1016, 92, "right")
        photo(62, 155, 956, 690)
        if not editing:
            text(c, title[0], 56, 1031, 153, fg, "italic", track=-.042)
        body(64, 1117)
        line(c, 64, 1209, 1016, 1209, fg)
        meta("AT HOME", 64, 1280, col=accent)
        meta(count, 1016, 1280, "right")

    elif name == "base":
        meta(brand, 62, 94)
        meta(count, 1016, 94, "right")
        photo(60, 152, 960, 646, 22, focus=(.5, .35))
        text(c, title[0], 51, 978, 158, fg, "bold", track=-.07)
        body(62, 1072, col=palette["secondary"], size=40)
        meta(theme, 62, 1280, col=accent)
        arrow(c, 983, 1270, 63, accent, -45 if j == 3 else 0)

    elif name == "industry_secrets":
        photo(mono=True)
        shade([(0, .55), (.3, .12), (.57, .45), (1, .66)])
        meta(brand, 65, 93)
        meta(count, 1016, 93, "right")
        for k, row in enumerate(title):
            text(c, row, 540, 679 + 162*k, 201, fg, "italic", "center", -.05)
        meta(theme, 540, 939, "center", accent)
        for x in (275, 733):
            line(c, x, 929, x+72, 929, accent)
        body(540, 1048, "center")
        meta("ON SET", 62, 1280)
        arrow(c, 975, 1270, 72, fg, -45 if j == 3 else 0)

    elif name == "cheatsheet":
        if j == 1:
            fg, bg, accent = bg, palette["surface"], palette["blue"]
        c.clear(color([palette["blue"], bg, bg, palette["blue"]][j]))
        meta(theme, 64, 93)
        meta(count, 1016, 93, "right")
        line(c, 64, 132, 1016, 132, fg)
        photo(60, 170, 960, 525, 22)
        box(c, 62, 750, 216, 66, 34, fg, 1, 2)
        meta(item["label"], 170, 793, "center")
        star(c, 951, 785, 72, accent, 17)
        for k, row in enumerate(title):
            text(c, row, 56, 963 + 111*k, 117, fg if not k else accent, "wide", track=-.055)
        body(62, 1165)
        footer(arrow_col=accent)

    elif name == "finish_phrase":
        photo()
        shade([(0, .53), (.3, .12), (.55, .38), (.75, .25), (1, .59)], "051b28")
        meta(theme, 63, 91)
        meta(count, 1016, 91, "right")
        for (x, y), s in zip([(290, 365), (831, 431), (205, 1010), (785, 950)], copy[0].split(" / ")):
            text(c, s, x, y, 33, fg, align="center")
        text(c, title[0], 540, 640, 95, fg, "wide", "center", -.05)
        w = min(937, typeset(title[1], "wide", 102, -.05)[1]) + 32
        box(c, 540-w/2, 677, w, 137, 0, accent)
        for x, y in [(540-w/2, 677), (540+w/2, 814)]:
            c.drawCircle(x, y, 11, paint(accent))
            c.drawCircle(x, y, 11, paint(fg, 1, 3))
        text(c, title[1], 540, 775, 102, fg, "wide", "center", -.05, 937)
        footer()

    elif name == "mini_lessons":
        photo(h=950)
        shade([(0, .68), (.18, .02), (.36, .02), (.695, 1), (1, 1)], bg)
        meta(theme, 64, 94)
        box(c, 832, 52, 184, 62, 32, accent)
        meta(count, 924, 93, "center", bg)
        for k, row in enumerate(title):
            text(c, row, 55, 763+k*137, 155, fg, "lesson", track=-.06)
        line(c, 65, 982, 65, 1102, accent, 5)
        text(c, item["label"], 95, 1026, 51, accent, "bold", maxw=918)
        body(95, 1093)
        meta(brand, 65, 1279)
        line(c, 226, 1270, 895, 1270, fg, 4, .3)
        line(c, 226, 1270, 226+669*(j+1)/4, 1270, accent, 4)
        arrow(c, 980, 1270, 65, fg, -45 if j == 3 else 0)

    elif name == "checklist":
        if j == 0:
            photo(h=741)
            photo(0, 747, 537, 603, src=14)
            photo(543, 747, 537, 603, src=15)
            shade([(0, .6), (.24, .07), (.52, .64), (.73, .1), (1, .55)], bg)
            text(c, title[0], 540, 601, 170, fg, "heavy", "center", -.07)
            body(540, 690, "center")
        else:
            photo()
            shade([(0, .6), (.25, .1), (.54, .62), (1, .8)], bg)
            text(c, title[0], 58, 674, 132, fg, "heavy", track=-.06)
            for k, row in enumerate(copy[0].split(" / ")):
                y = 803+k*110
                line(c, 66, y-68, 1015, y-68, fg, 2, .5)
                box(c, 68, y-30, 33, 33, 6, accent, 1, 3)
                text(c, row, 133, y, 41, fg, maxw=878)
        meta(theme, 64, 94)
        meta(count, 1016, 94, "right")
        footer()

    elif name == "hot_take":
        photo(mono=True)
        shade([(0, .62), (.18, .06), (.6, .54), (1, .53)], bg)
        meta("[  " + theme + "  ]", 64, 94)
        meta("[  " + count + "  ]", 1016, 94, "right")
        for k, row in enumerate(title):
            text(c, row, 540, 591+k*191, 213, accent if not k else fg, "heavy", "center", -.072)
        body(540, 939, "center", size=44)
        star(c, 92, 1268, 32, accent, 8)
        meta(brand, 540, 1280, "center")
        arrow(c, 983, 1270, 65, accent, -45 if j == 3 else 0)

    elif name == "aesthetic":
        photo()
        shade([(0, .49), (.25, .04), (.6, .34), (.8, .45), (1, .62)], "231506")
        meta(brand, 62, 94)
        meta(count, 1016, 94, "right")
        for k, row in enumerate(title):
            text(c, row, 54, 645+k*162, 169, fg, "wide", track=-.055)
        body(63, 952)
        meta(theme, 64, 1280)
        star(c, 975, 1267, 42, accent, 7)
    else:
        raise ValueError(name)
    return surface.makeImageSnapshot()


if __name__ == "__main__":
    page = Image.new("RGB", (1680, 864), "#e8ecf7")
    for i, deck in enumerate(DECKS):
        path(i).parent.mkdir(parents=True, exist_ok=True)
        for j in range(len(deck["slides"])):
            save_jpg(slide(deck, j), path(i, j))
        with Image.open(path(i)) as im:
            page.paste(im.resize((312, 390), Image.Resampling.LANCZOS),
                       (24+330*(i % 5), 30+414*(i//5)))
    page.save(ROOT / "covers.jpg", quality=95)
