"""Deckva motion design. Coordinates are in 1920 × 1080 output pixels."""
import math
from functools import lru_cache

from PIL import Image, ImageOps
from graphics import (ASSETS, WHITE, INK, sk, RECT, paint, color, box, arrow,
                      text, typeset, line)
from carousels import DECKS, path, slide
from timing import PROMPT, TAPS, SEND, RENAME

W, H = 1920, 1080
X, Y = W/2, H/2
BLACK, LIME = "000000", "daff31"
PALETTE = (LIME, "ff6651", "41e6ef", "ff3f92", "ae87ff", "84f2ca")
SAMPLE = sk.SamplingOptions(sk.FilterMode.kLinear)
COMPOSER = sk.Image.MakeFromEncoded(sk.Data.MakeFromFileName(str(ASSETS/"composer.png")))
svg = (ASSETS/"deckva.svg").read_text("utf8").replace("#15161d", "#daff31").replace("#8e94a6", "#a4c820")
MARK = sk.SVGDOM.MakeFromStream(sk.MemoryStream(svg.encode()))


def ramp(t, a, b):
    return min(1., max(0., (t-a)/(b-a)))


def move(t, a, b):
    p = ramp(t, a, b)
    return p*p*p*(10+p*(-15+6*p))


def out(t, a, b):
    return 1-(1-ramp(t, a, b))**4


def glow(c, x, y, r, col, alpha):
    shader = sk.GradientShader.MakeRadial((x, y), r, [color(col, alpha), color(col, 0)])
    c.drawCircle(x, y, r, sk.Paint(Shader=shader))


def title(c, s, size=166, col=WHITE, x=X, y=Y, a=1):
    return text(c, s, x, y+.34*size, size, col, "bold", "center", -.058, 1820, a)


def mark(c, x, y, size, angle=0):
    c.save()
    c.translate(x, y)
    c.rotate(angle)
    c.scale(size/36, size/36)
    c.translate(-18, -18)
    MARK.render(c)
    c.restore()


def wordmark(c, t, closing=False):
    # Each letter lands independently, then the colour offsets snap into register.
    size = 194+12*out(t, 0, .76)
    width = typeset("Deckva", "bold", size, -.058)[1]
    start = X-(width+size*1.14)/2
    y = Y-39*move(t, .38, .88) if closing else Y
    mark(c, start+size*.47, y, size, -38*(1-out(t, 0, .65)))
    x = start+size*1.14
    for i, letter in enumerate("Deckva"):
        p = out(t, (i*5 % 6)*.066, .53+i*.052)
        drift = (1-p)*(1 if i % 2 else -1)
        if p > .02:
            c.save()
            c.translate(x, y+drift*210)
            c.rotate(drift*65)
            if p < .98:
                text(c, letter, -18*drift, size*.36+20*drift, size, PALETTE[(i+2)%6],
                     "bold", a=.6*p)
            text(c, letter, 0, size*.36, size, PALETTE[i] if t < .38+i*.058 else WHITE,
                 "bold", a=min(1, p*2))
            c.restore()
        x += typeset(letter, "bold", size, -.058)[1]-.058*size
    if closing:
        title(c, "deckva.by", 52, WHITE, y=y+174, a=out(t, .53, 1.02))


def cursor(c, x, y, scale):
    c.save()
    c.translate(x, y)
    c.rotate(-8)
    c.scale(scale, scale)
    p = sk.Path().moveTo(0, 0).lineTo(9, 82).lineTo(29, 61).lineTo(46, 95)
    p.lineTo(63, 86).lineTo(45, 53).lineTo(75, 50).close()
    c.drawPath(p, paint(BLACK, 1, 7))
    c.drawPath(p, paint(WHITE))
    c.restore()


def composer(c, t):
    # Original UI coordinates from the supplied 736 × 440 crop. Repaint the
    # moving text as vector type so the caret stays sharp at the closest zoom.
    c.clear(color(WHITE))
    focus = move(t, 1.48, 2.08)-move(t, 3.38, 3.85)
    press = move(t, SEND-.08, SEND)-move(t, SEND, SEND+.12)
    zoom = 1.82+.16*out(t, 1.1, 1.55)+2.53*focus
    c.save()
    c.translate(X, Y)
    c.scale(zoom, zoom)
    c.translate(-368+166*focus, -220-16*focus)
    c.drawImage(COMPOSER, 0, 0, SAMPLE)
    # Isolate the input while it fills the frame; the surrounding controls
    # come back with the pull-back to the send button.
    box(c, 0, 0, 736, 199, 0, WHITE, focus)
    box(c, 0, 333, 736, 107, 0, WHITE, focus)
    box(c, 10, 214, 652, 39, 0, "f7f8fa")
    typed = PROMPT[:sum(t >= key for key in TAPS)]
    if not typed:
        text(c, "Explain why product taste still matters when models can generate UI in seconds.",
             16, 238, 15, "646771", "body", track=-.01, maxw=635)
    else:
        length = text(c, typed, 16, 239, 18, INK, "bold", track=-.035)
        if t < SEND:
            line(c, 18+length, 223, 18+length, 242, INK, 1.4)
        box(c, 670, 215, 55, 37, 0, "f7f8fa")
        c.drawCircle(706, 296, 18, paint("f7f8fa"))
        c.drawCircle(706, 296, 16-2*press, paint(BLACK))
        arrow(c, 706, 296, 17, WHITE, -90)
    if t > 3.46:
        fly = move(t, 3.46, SEND-.02)
        cursor(c, 908-203*fly, 458-160*fly, .26-.05*press)
    c.restore()
    if t > SEND:
        c.drawCircle(X+338*zoom, Y+76*zoom, 29+1940*move(t, SEND, 4.1), paint(BLACK))


@lru_cache(64)
def art(i, j=0, small=False):
    if i == -1:
        surface = sk.Surface(1080, 1350)
        canvas = surface.getCanvas()
        canvas.drawImage(slide(DECKS[1], 0, editing=True), 0, 0)
        text(canvas, "Coffee rituals", 56, 1031, 153, "943f2c", "italic", track=-.042)
        return surface.makeImageSnapshot()
    if not small:
        return sk.Image.MakeFromEncoded(sk.Data.MakeFromFileName(str(path(i, j))))
    with Image.open(path(i, j)) as original:
        return bitmap(original.resize((240, 300), Image.Resampling.LANCZOS))


def bitmap(im):
    return sk.Image.frombytes(im.convert("RGBA").tobytes(), im.size, sk.ColorType.kRGBA_8888_ColorType)


@lru_cache(24)
def photo(i, j=0):
    src = DECKS[i]["slides"][j]["photo"]
    with Image.open(ASSETS/f"{src:02}.jpg") as original:
        return bitmap(ImageOps.fit(original, (W, H), Image.Resampling.LANCZOS))


def panel(c, im, x, y, w, h, r=0, angle=0, alpha=1):
    """Centre-crop at any aspect ratio without stretching the artwork."""
    if min(w, h) < 1 or alpha <= 0:
        return
    c.save()
    c.translate(x, y)
    c.rotate(angle)
    dst = RECT(-w/2, -h/2, w, h)
    if r:
        c.clipRRect(sk.RRect.MakeRectXY(dst, r, r), doAntiAlias=True)
    scale = max(w/im.width(), h/im.height())
    src = RECT((im.width()-w/scale)/2, (im.height()-h/scale)/2, w/scale, h/scale)
    c.drawImageRect(im, src, dst, SAMPLE, paint(WHITE, alpha))
    c.restore()


def card(c, i, x, y, w, angle=0, j=0, alpha=1):
    panel(c, art(i, j, w<300), x, y, w, w*1.25, w*.044, angle, alpha)


def wall(c, t, closing=False):
    # The centre tile is also the next full-bleed shot.
    p = move(t, 0, .78)
    z = (4.15-3.4*p) if closing else (.74+3.25*p)
    c.save()
    c.translate(X, Y)
    c.rotate((-13+13*p) if closing else 5*(1-p))
    c.scale(z, z)
    for row in range(-3, 4):
        for col in range(-3, 4):
            x, y = col*589, row*341
            if abs(x*z)>1400+z*300 or abs(y*z)>930+z*180:
                continue
            i = (col+3*row) % 10
            panel(c, photo(i), x, y, 566, 318, 14, alpha=1 if i == 0 else .82)
    c.restore()
    if closing:
        show = move(t, .55, 1.18)
        box(c, 0, 0, W, H, 0, BLACK, .69*show)
        title(c, "Ready for Threads.", 146, y=Y+76*(1-show), a=show)


def story(c, t):
    if t < 4.93:
        wall(c, t-4.1)
    elif t < 5.44:
        z = 1.08+.17*move(t, 4.93, 5.45)
        panel(c, photo(0, 1), X, Y, W*z, H*z)
    elif t < 5.94:
        for j in range(3):
            panel(c, photo(0, j+1), 320+640*j, Y, 635, H+80, 0)
    elif t < 6.41:
        title(c, "First 5K.", 165+18*out(t, 5.94, 6.36))
    elif t < 6.78:
        panel(c, photo(0, 2), X, Y, W, H, alpha=.5)
        title(c, "Walked half.", 157)
    else:
        panel(c, photo(0, 3), X, Y, W, H, alpha=.54)
        text(c, "Still a", X+44, Y+55, 165, WHITE, "bold", "right", -.058)
        text(c, "5K.", X+79, Y+55, 165, LIME, "bold", track=-.058)


def lens(c, t):
    rise = out(t, 7.1, 7.42)
    size = 1+move(t, 8.02, 8.75)*1.78+2.6*move(t, 8.9, 9.14)
    glow(c, X, Y, 800, "53597b", .22)
    c.save()
    c.translate(X, Y+200*(1-rise))
    c.scale(size, size)
    box(c, -833, -110, 1666, 220, 72, "1b1c22")
    box(c, -833, -110, 1666, 220, 72, "54555c", .55, 2)
    for n, i in enumerate((6, 2, 3, 8, 0, 7, 1, 9, 4)):
        k = out(t, 7.07+.027*n, 7.4+.027*n)
        panel(c, art(i, 0, True), (n-4)*178, 0, 143*k, 143*k, 37)
    k = out(t, 7.58, 8.12)
    if k:
        c.scale(k, k)
        for r, col in ((208, "454651"), (204, "121318"), (191, "272933"),
                       (161, "08090e"), (149, "343544"), (146, "07080d")):
            c.drawCircle(0, 0, r, paint(col))
        for n in range(100):
            c.rotate(3.6)
            line(c, 0, -183, 0, -171 if n % 5 else -165, LIME if n % 25 == 0 else "70717c", 2)
        glow(c, -48, -65, 82, "6454ff", .65*(1-move(t, 8.08, 8.54)))
        glow(c, 40, 70, 67, "19dec1", .52*(1-move(t, 8.08, 8.54)))
        c.drawCircle(0, 0, 71+79*move(t, 8.12, 8.58), paint(BLACK))
    c.restore()
    if t >= 8.19:
        title(c, "Pick a style.", 117, a=out(t, 8.19, 8.55))


def timeline(c, t):
    show = out(t, 9.08, 9.55)
    p = move(t, 9.58, 9.94)
    j = min(3, int((t-9.08)*2))
    w = (1370-245*p)*(.66+.34*show)
    y = Y-119*p
    panel(c, photo(0, j), X, y, w, w*9/16, 37, alpha=show)
    # Viewfinder corners stay fixed as the images cut underneath.
    for dx in (-1, 1):
        for dy in (-1, 1):
            x0, y0 = X+dx*(w/2-54), y+dy*(w*9/32-54)
            line(c, x0, y0, x0-dx*66, y0, WHITE, 4, .77)
            line(c, x0, y0, x0, y0-dy*66, WHITE, 4, .77)
    line(c, X-22, y, X+22, y, LIME, 3)
    line(c, X, y-22, X, y+22, LIME, 3)
    if p:
        y = 824+365*(1-p)
        x = 395-310*ramp(t, 9.62, 11.1)
        c.save()
        c.clipRect(RECT(395, y-67, 1130, 153))
        for n in range(10):
            panel(c, photo(0, n % 4), x+n*157, y, 151, 116, 11)
        box(c, 395, y+66, 1130, 29, 6, "432b66")
        for n in range(188):
            v = 2+10*abs(math.sin((n+x*.14)*.53)*math.cos(n*.1))
            line(c, 395+n*6, y+79-v, 395+n*6, y+79+v, "ca96ff", 3)
        c.restore()
        marker = 417+1084*ramp(t, 9.56, 11.08)
        line(c, marker, y-82, marker, y+110, LIME, 5)


def edit(c, t):
    reveal = move(t, 11.38, 12.15)
    compare = move(t, RENAME-.04, RENAME+.34)
    if reveal < 1:
        off = 47+824*reveal
        text(c, "Make it", X-off, Y+57, 163, WHITE, "bold", "right", -.055, a=1-reveal)
        text(c, "yours.", X+off, Y+57, 163, WHITE, "bold", track=-.055, a=1-reveal)
    w = (76+506*reveal-92*compare)*out(t, 11.12, 11.58)
    card(c, 1, X-280*compare, Y-93*reveal, w)
    if compare:
        card(c, -1, X+280*compare, Y-93, w, alpha=compare)
    if t < 11.96:
        return
    y = 912+250*(1-out(t, 11.96, 12.22))
    box(c, 416, y-63, 1088, 126, 42, "212124")
    box(c, 416, y-63, 1088, 126, 42, WHITE, .15, 2)
    mark(c, 492, y, 63)
    phrase = "Rename it “Coffee rituals”"
    text(c, phrase[:int(len(phrase)*ramp(t, 12.08, 12.81))], 555, y+16, 45,
         WHITE, "bold", track=-.044, maxw=643)
    box(c, 1226, y-43, 248, 86, 28, LIME)
    title(c, "Apply" if t < RENAME else "Done", 42, BLACK, 1350, y)
    fly = move(t, 12.65, RENAME)
    cursor(c, 1650-252*fly, y+266-256*fly, .77-.16*max(0, 1-abs(t-RENAME)*11))
    if compare:
        for s, x in (("Before", X-280), ("After", X+280)):
            box(c, x-90, 97, 180, 59, 30, LIME if x>X else WHITE, compare)
            title(c, s, 33, BLACK, x, 126, compare)


def ribbon(c, t):
    # A helix of real thumbnails uncoils into an S curve. Sort by camera
    # depth so the front of the loop always occludes the returning strand.
    u = t-13.6
    open_up = move(u, 0, .68)
    unwind = move(u, .62, 1.37)
    close = move(u, 1.19, 1.62)
    glow(c, X, Y, 900, "5e80c7", .22)
    cards = []
    for n in range(-38, 39):
        a = n*.16+u*4.5
        depth = math.cos(a)
        x = 510*math.sin(a)+n*19
        y = 344*math.cos(a)+n*6
        x += (n*26-x)*unwind
        y += (215*math.sin(a*.67)-y)*unwind
        k = open_up*(1-close)
        x = X+x*k
        y = Y+y*k
        scale = 1+.33*depth
        w = (479-385*open_up)*scale*(1-close)
        if abs(n) > 3+36*open_up or x < -w or x > W+w:
            continue
        cards.append((depth, n, x, y, w, -44*math.sin(a)*open_up))
    for depth, n, x, y, w, angle in sorted(cards):
        card(c, n % 10, x, y, w, angle, (n//10) % 4, .78+.22*depth)
    if close:
        mark(c, X, Y, 382*close, -71*(1-close))


def punch(c, t):
    p = move(t, 15.63, 16.19)
    glow(c, X, Y, 630, LIME, .23*(1-p))
    for i in range(5, -1, -1):
        size = 382+3520*max(0, p-i*.04)**2
        if i:
            c.saveLayerAlpha(None, 26)
        mark(c, X, Y, size, 86*p-i*2)
        if i:
            c.restore()


def sparks(c, t, col=None):
    for i in range(70):
        p = ramp(t, (i % 5)*.019, .49+(i % 8)*.043)
        if not 0 < p < 1:
            continue
        a = i*2.4
        d = (1-(1-p)**3)*(265+(i*37 % 472))
        x, y = X+math.cos(a)*d, Y+math.sin(a)*d*.53
        line(c, x, y, x+math.cos(a)*26*(1-p), y+math.sin(a)*26*(1-p),
             col or PALETTE[i % 6], 4+i % 11, (1-p)**.7)


def prompt_type(c, t):
    u = t-16.1
    sparks(c, u, "a8ddff")
    q = out(u, 0, .44)
    for i in range(3, 0, -1):
        title(c, "Prompt it.", 196, PALETTE[i], X-135*i*(1-q), Y+27*i*(1-q), .52*(1-q))
    title(c, "Prompt it.", 202-24*q, WHITE if u > .4 else "bdeaff")
    for n in range(6):
        enter = out(u, .62+n*.07, 1.23+n*.052)
        card(c, (0, 4, 9, 1, 6, 7)[n], X+(n-2.5)*194, 847+400*(1-enter),
             173, (n-2.5)*2)


def feature(c, t):
    """One visual verb per two beats, with a different transition for each."""
    n = int(t-17.6)
    p = t-17.6-n
    if n == 0:
        title(c, "Style it.", 181, y=319)
        pick = move(p, .23, .84)
        for i in range(6):
            d = i-2-2*pick
            card(c, (0, 4, 9, 1, 6, 7)[i], X+d*364, 705, 333-55*min(1, abs(d)), d*4,
                 alpha=max(.23, 1-abs(d)*.37))
    elif n == 1:
        z = .48+.59*out(p, 0, .76)
        panel(c, photo(6), X, Y, W*z, H*z, 70*(1-p), alpha=.66)
        title(c, "Zoom in.", 194)
    elif n == 2:
        position = 2*move(p, .06, .94)
        for i in range(-2, 5):
            d = i-position
            card(c, (6, 3, 8, 4, 5)[i % 5], X+414*d, 402, 507-164*min(1, abs(d)),
                 d*6, alpha=max(.17, 1-abs(d)*.67))
        title(c, "Swap it.", 172, y=874)
    elif n == 3:
        for i in range(5):
            a = (i-2)*1.72+p*5.8
            x, y = X+(i-2)*455, Y+202*math.sin(a)
            glow(c, x, y, 306, "6389bd", .2)
            c.save()
            c.clipRRect(sk.RRect.MakeOval(RECT(x-202, y-202, 404, 404)), doAntiAlias=True)
            panel(c, photo((7, 2, 5, 9, 4)[i]), x, y, 408, 408, alpha=.52)
            c.restore()
        c.save()
        c.rotate(-10*math.sin(p*6), X, Y)
        text(c, "Remix", X+174, Y+65, 199, WHITE, "bold", "right", -.06)
        text(c, "it.", X+213, Y+65, 199, LIME, "bold", track=-.06)
        c.restore()
    elif n == 4:
        cut = move(p, .45, .95)
        for side in (-1, 1):
            c.save()
            c.translate(X+side*(22+343*cut), Y+230*cut)
            c.rotate(side*20*cut)
            for i in range(3):
                x = side*(127+258*i)
                panel(c, photo((i+3*side) % 10), x, 0, 246, 251, 9, alpha=.46)
            title(c, "Cut" if side < 0 else "it.", 187, x=side*(147 if side < 0 else 76), y=0)
            c.restore()
        line(c, X, Y-171, X, Y+175, LIME, 5, 1-cut)
        sparks(c, p-.45, LIME)
    elif n == 5:
        z = 1-out(p, 0, .52)
        for i in range(4):
            card(c, 0, X+(i-1.5)*294, 682+509*z, 271, j=i)
        title(c, "Export it.", 161, y=298)
        title(c, ("PNG", "JPG", "PDF", "ZIP")[int(p*4)], 64, LIME, y=953)
    elif n == 6:
        sweep = move(p, .05, .93)
        panel(c, photo(9), X, Y, W, H, alpha=.45)
        c.save()
        c.clipRect(RECT(0, 0, W*sweep, H))
        panel(c, photo(9), X, Y, W, H, alpha=.91)
        c.restore()
        glow(c, W*sweep, Y, 285, LIME, .21)
        line(c, W*sweep, 0, W*sweep, H, LIME, 8)
        title(c, "No watermark.", 159)
    else:
        sparks(c, p)
        title(c, "Share it.", 201-37*out(p, 0, .45))


def menu(c, t):
    pos = 4*move(t, 27.02, 28.2)
    for n, label in enumerate(("Pick a style", "Edit text", "Swap photos", "Export", "Share")):
        d = n-pos
        y = Y+d*226
        alpha = max(.08, 1-abs(d)*.7)
        size = 132-22*min(1, abs(d))
        width = typeset(label, "bold", size, -.058)[1]
        panel(c, art((4, 1, 9, 0, 5)[n], 0, True), X-width/2-27, y,
              size, size, 26, alpha=alpha)
        title(c, label, size, PALETTE[n], X+81, y, alpha)


def draw(c, t):
    c.clear(color(BLACK))
    if t < 1.1:
        wordmark(c, t)
    elif t < 4.1:
        composer(c, t)
    elif t < 7.1:
        story(c, t)
    elif t < 9.1:
        lens(c, t)
    elif t < 11.1:
        timeline(c, t)
    elif t < 13.6:
        edit(c, t)
    elif t < 15.2:
        ribbon(c, t)
    elif t < 16.1:
        punch(c, t)
    elif t < 17.6:
        prompt_type(c, t)
    elif t < 25.1:
        feature(c, t)
    elif t < 27.1:
        wall(c, t-25.1, True)
    elif t < 28.1:
        menu(c, t)
    else:
        wordmark(c, t-28.1, True)
