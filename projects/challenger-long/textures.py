"""Draws the flat artwork the Challenger sets put on their surfaces (thermometer face, charts, memo, fax, report cover,
calendar pages) as PNG files.
Run by lib.texture() with the project's Python (Blender's own Python has no imaging library):
    python textures.py <out.png> <json spec>
"""
import json, math, os, sys
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, "..", "..", "assets", "fonts", "Barlow-Bold.ttf")


def font(px):
    return ImageFont.truetype(FONT, int(px))


def annunciator(sp):
    W, H = 512, 220
    im = Image.new("RGB", (W, H), (235, 235, 230))
    d = ImageDraw.Draw(im)
    lines = sp["text"].split("\n")
    f = font(H * (0.34 if len(lines) > 1 else 0.42))
    for i, ln in enumerate(lines):
        tw = d.textlength(ln, font=f)
        y = H / 2 + (i - (len(lines) - 1) / 2) * H * 0.38 - H * 0.2
        d.text(((W - tw) / 2, y), ln, font=f, fill=(15, 15, 15))
    return im


def dial(sp):
    W = H = 512
    lo, hi = sp["lo"], sp["hi"]
    im = Image.new("RGB", (W, H), (20, 21, 22))
    d = ImageDraw.Draw(im)
    cx = cy = W / 2
    d.ellipse([4, 4, W - 4, H - 4], fill=(18, 19, 20))
    if sp.get("red"):
        a0 = -135 + 270 * (sp["red"][0] - lo) / (hi - lo)
        a1 = -135 + 270 * (sp["red"][1] - lo) / (hi - lo)
        d.arc([60, 60, W - 60, H - 60], a0 - 90, a1 - 90, fill=(200, 40, 30), width=26)
    f = font(W * 0.075)
    for v in sp["ticks"]:
        a = math.radians(-135 + 270 * (v - lo) / (hi - lo))
        r0, r1 = W * 0.36, W * 0.44
        d.line([(cx + r0 * math.sin(a), cy - r0 * math.cos(a)), (cx + r1 * math.sin(a), cy - r1 * math.cos(a))], fill=(236, 236, 230), width=8)
        t = f"{v:g}"
        tw = d.textlength(t, font=f)
        d.text((cx + W * 0.27 * math.sin(a) - tw / 2, cy - W * 0.27 * math.cos(a) - W * 0.045), t, font=f, fill=(236, 236, 230))
    f2 = font(W * 0.07)
    lines = sp["title"].split("\n") + ([sp["unit"]] if sp.get("unit") else [])
    for i, ln in enumerate(lines):
        tw = d.textlength(ln, font=f2)
        d.text(((W - tw) / 2, cy + W * 0.12 + i * W * 0.08), ln, font=f2, fill=(236, 236, 230))
    return im


def label(sp):
    """Plain printed text on a plate (stencils, rating plates)."""
    W, H = sp.get("size", (1024, 256))
    im = Image.new("RGB", (W, H), tuple(sp.get("bg", (230, 230, 225))))
    d = ImageDraw.Draw(im)
    lines = sp["text"].split("\n")
    f = font(H * sp.get("scale", 0.5) / max(1, len(lines)))
    for i, ln in enumerate(lines):
        tw = d.textlength(ln, font=f)
        y = H / 2 + (i - (len(lines) - 1) / 2) * H * sp.get("scale", 0.5) / max(1, len(lines)) * 1.15 - f.size * 0.6
        d.text(((W - tw) / 2, y), ln, font=f, fill=tuple(sp.get("fg", (20, 20, 20))))
    return im




def _paper(W, H, tint=(238, 234, 222), seed=1):
    import random
    rnd = random.Random(seed)
    im = Image.new("RGB", (W, H), tint)
    px = im.load()
    for _ in range(W * H // 60):
        x, y = rnd.randrange(W), rnd.randrange(H)
        c = px[x, y]
        k = rnd.randint(-7, 4)
        px[x, y] = (c[0] + k, c[1] + k, c[2] + k)
    return im


def mono(px):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf"):
        if os.path.exists(p):
            return ImageFont.truetype(p, int(px))
    return font(px)


def thermo(sp):
    """Outdoor dial thermometer: white face, Fahrenheit outer scale -20..120 over 270 deg, Celsius inner scale."""
    S_ = 1024
    im = Image.new("RGB", (S_, S_), (242, 241, 236))
    d = ImageDraw.Draw(im)
    c = S_ / 2
    lo, hi = -20.0, 120.0

    def ang(f):
        return math.radians(-135 + 270 * (f - lo) / (hi - lo))
    fb, fs = font(64), font(40)
    for v in range(-20, 121, 2):
        a = ang(v)
        big = v % 20 == 0
        mid = v % 10 == 0
        r0 = 380 if big else (395 if mid else 410)
        d.line([(c + r0 * math.sin(a), c - r0 * math.cos(a)), (c + 440 * math.sin(a), c - 440 * math.cos(a))], fill=(20, 20, 20),
               width=9 if big else (5 if mid else 3))
        if big:
            t = str(v)
            w = d.textlength(t, font=fb)
            d.text((c + 320 * math.sin(a) - w / 2, c - 320 * math.cos(a) - 36), t, font=fb, fill=(20, 20, 20))
    # the freezing point and the Celsius scale inside
    for cv in range(-25, 50, 5):
        f = cv * 9 / 5 + 32
        if f < lo or f > hi:
            continue
        a = ang(f)
        d.line([(c + 215 * math.sin(a), c - 215 * math.cos(a)), (c + 245 * math.sin(a), c - 245 * math.cos(a))], fill=(170, 30, 25), width=5)
        if cv % 10 == 0:
            t = str(cv)
            w = d.textlength(t, font=fs)
            d.text((c + 180 * math.sin(a) - w / 2, c - 180 * math.cos(a) - 22), t, font=fs, fill=(170, 30, 25))
    a32 = ang(32)
    d.line([(c + 250 * math.sin(a32), c - 250 * math.cos(a32)), (c + 440 * math.sin(a32), c - 440 * math.cos(a32))], fill=(30, 70, 170), width=7)
    for t, y, f_, col in (("°F", 640, font(84), (20, 20, 20)), ("°C", 740, font(56), (170, 30, 25))):
        w = d.textlength(t, font=f_)
        d.text((c - w / 2, y), t, font=f_, fill=col)
    return im


def chart(sp):
    """A hand-made engineering chart (1986 style: typed title, hand-written table) with 53 °F ringed."""
    W, H = 1100, 850
    im = _paper(W, H, (244, 242, 236), 3)
    d = ImageDraw.Draw(im)
    tf, bf, hf = font(54), mono(34), font(62)
    t = sp.get("title", "O-RING TEMPERATURE")
    d.text(((W - d.textlength(t, font=tf)) / 2, 50), t, font=tf, fill=(25, 25, 30))
    d.line([(80, 130), (W - 80, 130)], fill=(25, 25, 30), width=4)
    rows = sp.get("rows", [["FLIGHT", "O-RING TEMP", "BLOW-BY"], ["A", "75 °F", "NONE"], ["B", "70 °F", "NONE"],
                           ["C", "53 °F", "SOOT PAST PRIMARY"], ["NEXT", "29 °F ?", "?"]])
    for i, r in enumerate(rows):
        y = 175 + i * 92
        for j, cell in enumerate(r):
            x = [100, 330, 640][j]
            d.text((x, y), cell, font=bf if i else font(36), fill=(30, 30, 40))
        d.line([(80, y + 70), (W - 80, y + 70)], fill=(150, 150, 160), width=2)
    # the recommendation, and 53 °F ringed in red
    rec = sp.get("rec", "NOT BELOW 53 °F (12 °C)")
    w = d.textlength(rec, font=hf)
    d.text(((W - w) / 2, H - 150), rec, font=hf, fill=(25, 25, 30))
    yr = 175 + 3 * 92
    d.ellipse([310, yr - 22, 560, yr + 62], outline=(200, 30, 25), width=7)
    return im


def fax(sp):
    """Thermal fax paper page with typed lines."""
    W, H = 900, 1160
    im = _paper(W, H, (240, 238, 228), 5)
    d = ImageDraw.Draw(im)
    f = mono(38)
    y = 90
    for ln in sp["lines"]:
        big = ln.startswith("!")
        ln = ln.lstrip("!")
        ff = mono(48) if big else f
        d.text((80, y), ln, font=ff, fill=(35, 35, 45))
        y += 72 if big else 56
    return im


def memo(sp):
    """A typed office memo; the line sp["mark"] is highlighted in yellow when sp["hl"] is true."""
    W, H = 1240, 1600
    im = _paper(W, H, (242, 239, 228), 8)
    d = ImageDraw.Draw(im)
    f = mono(40)
    y = 110
    for ln in sp["lines"]:
        if ln == "":
            y += 46
            continue
        big = ln.startswith("!")
        ln = ln.lstrip("!")
        ff = mono(54) if big else f
        if sp.get("hl") and sp.get("mark") and sp["mark"] in ln:
            w = d.textlength(ln, font=ff)
            d.rectangle([94, y - 6, 106 + w, y + 50], fill=(250, 232, 90))
        d.text((100, y), ln, font=ff, fill=(28, 28, 34))
        y += 76 if big else 58
    return im


def cover(sp):
    """Plain government report cover: a field of colour, centred title lines, a thin rule."""
    W, H = 1100, 1420
    bg = tuple(sp.get("bg", (32, 52, 96)))
    im = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(im)
    y = 260
    for ln in sp["lines"]:
        big = ln.startswith("!")
        ln = ln.lstrip("!")
        ff = font(86 if big else 52)
        w = d.textlength(ln, font=ff)
        d.text(((W - w) / 2, y), ln, font=ff, fill=(235, 230, 214))
        y += 120 if big else 78
    d.line([(200, y + 40), (W - 200, y + 40)], fill=(235, 230, 214), width=4)
    return im


def calendar(sp):
    """A wall calendar month page: big month and year, a day grid."""
    W, H = 1000, 1100
    im = _paper(W, H, (246, 245, 240), sp.get("seed", 2))
    d = ImageDraw.Draw(im)
    m, yv = sp["month"], sp["year"]
    t = f"{m.upper()} {yv}"
    ff = font(110)
    d.text(((W - d.textlength(t, font=ff)) / 2, 60), t, font=ff, fill=(150, 30, 28))
    import calendar as C
    mi = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November",
          "December"].index(m) + 1
    first, nd = C.monthrange(yv, mi)
    first = (first + 1) % 7
    f2 = font(46)
    for i, dn in enumerate("SMTWTFS"):
        d.text((80 + i * 125, 240), dn, font=f2, fill=(70, 70, 70))
    for day in range(1, nd + 1):
        k = first + day - 1
        x, y = 70 + (k % 7) * 125, 320 + (k // 7) * 125
        d.rectangle([x - 8, y - 8, x + 110, y + 110], outline=(200, 200, 200), width=2)
        d.text((x + 6, y + 4), str(day), font=f2, fill=(40, 40, 40))
    return im


if __name__ == "__main__":
    out, sp = sys.argv[1], json.loads(sys.argv[2])
    globals()[sp["kind"]](sp).save(out)
