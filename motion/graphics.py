"""Shared vector and type primitives. All dimensions are in output pixels."""
import sys
from pathlib import Path
from functools import lru_cache
from math import sin, cos, tau

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / ".deps"))
import skia as sk

ASSETS = ROOT / "assets"
RECT = sk.Rect.MakeXYWH
LINEAR = sk.SamplingOptions(sk.FilterMode.kLinear, sk.MipmapMode.kLinear)
WHITE = "ffffff"
INK = "14151c"
BLUE = "3361ff"


def color(hexcode, opacity=1):
    rgb = hexcode.lstrip("#")
    if len(rgb) == 3:
        rgb = "".join(ch * 2 for ch in rgb)
    return int(rgb, 16) | (round(255 * max(0, min(1, opacity))) << 24)


def paint(col, a=1, stroke=0):
    p = sk.Paint(Color=color(col, a), AntiAlias=True)
    if stroke:
        p.setStyle(sk.Paint.kStroke_Style)
        p.setStrokeWidth(stroke)
        p.setStrokeCap(sk.Paint.kRound_Cap)
        p.setStrokeJoin(sk.Paint.kRound_Join)
    return p


def box(c, x, y, w, h, r, col, a=1, stroke=0):
    c.drawRoundRect(RECT(x, y, w, h), r, r, paint(col, a, stroke))


def line(c, x, y, x2, y2, col, stroke=2, a=1):
    c.drawLine(x, y, x2, y2, paint(col, a, stroke))


def arrow(c, x, y, size, col, angle=0, a=1):
    c.save()
    c.translate(x, y)
    c.rotate(angle)
    c.scale(size / 60, size / 60)
    c.drawPath(sk.Path().moveTo(-26, 0).lineTo(27, 0).moveTo(7, -20)
               .lineTo(27, 0).lineTo(7, 20), paint(col, a, 4))
    c.restore()


def star(c, x, y, r, col, n=12, angle=0, a=1):
    c.save()
    c.translate(x, y)
    c.rotate(angle)
    path = sk.Path()
    for i in range(n * 2):
        d = r * (0.52 if i % 2 else 1)
        t = tau * i / (n * 2)
        (path.lineTo if i else path.moveTo)(d * cos(t), d * sin(t))
    c.drawPath(path.close(), paint(col, a))
    c.restore()


@lru_cache(None)
def face(name):
    f = sk.Typeface.MakeFromFile(str(ASSETS / (name + ".ttf")))
    if not f:
        raise ValueError(name)
    return f


@lru_cache(1024)
def typeset(s, name, size, tracking):
    font = sk.Font(face(name), size)
    font.setSubpixel(True)
    font.setHinting(sk.FontHinting.kNone)
    glyphs = font.textToGlyphs(s)
    if 0 in glyphs:
        raise ValueError(f"Missing glyph: {s} in {name}")
    positions, advance = [], 0
    for width in font.getWidths(glyphs):
        positions.append(advance)
        advance += width + tracking * size
    return sk.TextBlob.MakeFromPosTextH(s, positions, 0, font), advance - tracking * size


def text(c, s, x, y, size, col=INK, font="body", align="left", track=-.025, maxw=960, a=1):
    if not s:
        return 0
    blob, width = typeset(s, font, size, track)
    k = min(1, maxw / width)
    w = width * k
    c.save()
    c.translate(x - {"left": 0, "center": .5, "right": 1}[align] * w, y)
    c.scale(k, k)
    c.drawTextBlob(blob, 0, 0, paint(col, a))
    c.restore()
    return w


def image(c, im, x, y, w, h, r=0, a=1):
    c.save()
    dst = RECT(x, y, w, h)
    if r:
        c.clipRRect(sk.RRect.MakeRectXY(dst, r, r), doAntiAlias=True)
    c.drawImageRect(im, dst, LINEAR, paint(WHITE, a))
    c.restore()


def save_jpg(im, path):
    path.write_bytes(bytes(im.encodeToData(sk.kJPEG, 96)))
