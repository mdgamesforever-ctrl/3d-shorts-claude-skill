"""Draws the flat artwork the 3D sets put on their surfaces (meter faces, caution-light legends) as PNG files.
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


def tank_gauge(sp):
    S_ = 1024
    im = Image.new("RGB", (S_, S_), (236, 233, 222))
    d = ImageDraw.Draw(im)
    f1, f2 = font(62), font(54)
    c = S_ / 2
    for v in range(-300, 81, 20):
        a = math.radians(-135 + 270 * (v + 300) / 380.0)
        big = v % 100 == 0 or v == 80
        r0, r1 = (330 if big else 365), 410
        d.line([(c + r0 * math.sin(a), c - r0 * math.cos(a)), (c + r1 * math.sin(a), c - r1 * math.cos(a))], fill=(25, 25, 25),
               width=10 if big else 5)
        if big:
            t = str(v)
            w = d.textlength(t, font=f1)
            d.text((c + 262 * math.sin(a) - w / 2, c - 262 * math.cos(a) - 34), t, font=f1, fill=(25, 25, 25))
    d.arc([c - 410, c - 410, c + 410, c + 410], -135 - 90, 135 - 90, fill=(25, 25, 25), width=6)
    t = "TEMP °F"
    d.text((c - d.textlength(t, font=f2) / 2, c + 120), t, font=f2, fill=(40, 40, 40))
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


CYR = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def cfont(px):
    return ImageFont.truetype(CYR, int(px))


def rpm(sp):
    """Round speed gauge, white face, 0..max over 270 degrees (needle drawn in 3D)."""
    W = H = 512
    im = Image.new("RGB", (W, H), (226, 224, 214))
    d = ImageDraw.Draw(im)
    c = W / 2
    d.ellipse([0, 0, W, H], fill=(232, 230, 220), outline=(30, 30, 30), width=10)
    mx = sp["max"]
    step = mx / 10
    f = font(W * 0.07)
    for i in range(0, 51):
        v = mx * i / 50
        a = math.radians(-135 + 270 * i / 50)
        big = i % 5 == 0
        r0, r1 = (W * 0.33 if big else W * 0.37), W * 0.42
        d.line([(c + r0 * math.sin(a), c - r0 * math.cos(a)), (c + r1 * math.sin(a), c - r1 * math.cos(a))], fill=(25, 25, 25), width=7 if big else 3)
        if big and i % 10 == 0:
            t = f"{int(v)}"
            tw = d.textlength(t, font=f)
            d.text((c + W * 0.25 * math.sin(a) - tw / 2, c - W * 0.25 * math.cos(a) - W * 0.04), t, font=f, fill=(25, 25, 25))
    t = sp.get("label", "")
    f2 = font(W * 0.08)
    d.text((c - d.textlength(t, font=f2) / 2, c + W * 0.15), t, font=f2, fill=(40, 40, 40))
    return im


def minute(sp):
    """One-minute dial: 60 seconds round the face, big numbers every 10 s."""
    W = H = 1024
    im = Image.new("RGB", (W, H), (238, 236, 228))
    d = ImageDraw.Draw(im)
    c = W / 2
    d.ellipse([0, 0, W, H], fill=(240, 238, 230), outline=(30, 30, 30), width=16)
    f = font(W * 0.1)
    for i in range(60):
        a = math.radians(6 * i)
        big = i % 5 == 0
        r0, r1 = (W * 0.36 if big else W * 0.41), W * 0.46
        d.line([(c + r0 * math.sin(a), c - r0 * math.cos(a)), (c + r1 * math.sin(a), c - r1 * math.cos(a))], fill=(20, 20, 20), width=14 if big else 5)
        if i % 10 == 0:
            t = str(i if i else 60)
            tw = d.textlength(t, font=f)
            d.text((c + W * 0.28 * math.sin(a) - tw / 2, c - W * 0.28 * math.cos(a) - W * 0.06), t, font=f, fill=(20, 20, 20))
    f2 = font(W * 0.06)
    t = "SECONDS"
    d.text((c - d.textlength(t, font=f2) / 2, c + W * 0.16), t, font=f2, fill=(60, 60, 60))
    return im


def plate(sp):
    """Engraved label plate (Cyrillic allowed): dark text on a light plate."""
    W, H = sp.get("size", (512, 192))
    im = Image.new("RGB", (W, H), tuple(sp.get("bg", (214, 210, 196))))
    d = ImageDraw.Draw(im)
    f = cfont(H * sp.get("scale", 0.55))
    t = sp["text"]
    tw = d.textlength(t, font=f)
    d.text(((W - tw) / 2, H / 2 - f.size * 0.62), t, font=f, fill=tuple(sp.get("fg", (25, 25, 25))))
    d.rectangle([3, 3, W - 4, H - 4], outline=(90, 88, 80), width=5)
    return im


def power(sp):
    """Vertical-scale power meter face (percent of design power), the needle is drawn in 3D."""
    W, H = 512, 1024
    im = Image.new("RGB", (W, H), (226, 224, 214))
    d = ImageDraw.Draw(im)
    f = font(46)
    for i in range(0, 101, 2):
        y = H * 0.92 - (H * 0.84) * i / 100
        big = i % 10 == 0
        d.line([(W * 0.55 if big else W * 0.65, y), (W * 0.8, y)], fill=(25, 25, 25), width=6 if big else 3)
        if big:
            t = str(i)
            d.text((W * 0.5 - d.textlength(t, font=f) - 10, y - 26), t, font=f, fill=(25, 25, 25))
    d.rectangle([W * 0.8, H * 0.08, W * 0.84, H * 0.92], fill=(30, 30, 30))
    t = "%"
    d.text((W * 0.2, H * 0.02), "POWER %", font=font(40), fill=(40, 40, 40))
    return im


def clock(sp):
    W = H = 512
    im = Image.new("RGB", (W, H), tuple(sp.get("bg", (238, 236, 228))))
    d = ImageDraw.Draw(im)
    c = W / 2
    d.ellipse([0, 0, W, H], fill=(240, 238, 230), outline=(25, 25, 25), width=12)
    for i in range(60):
        a = math.radians(6 * i)
        big = i % 5 == 0
        r0, r1 = (W * 0.38 if big else W * 0.43), W * 0.47
        d.line([(c + r0 * math.sin(a), c - r0 * math.cos(a)), (c + r1 * math.sin(a), c - r1 * math.cos(a))], fill=(20, 20, 20), width=10 if big else 3)
    return im


def europe(sp):
    """Map of northern / eastern Europe (equirectangular about 54 N, lon 8..36 E, lat 44..64 N): sea, land, borders.
    Natural Earth 1:110m countries (public domain), read from sp["shp"]."""
    lon0, lon1, lat0, lat1 = 8.0, 36.0, 44.0, 64.0
    k = math.cos(math.radians(54.0))
    H = sp.get("height", 2400)
    W = int(round(H * (lon1 - lon0) * k / (lat1 - lat0)))
    S = 2                                                    # supersample, then shrink: smooth coastlines
    im = Image.new("RGB", (W * S, H * S), tuple(sp.get("sea", (28, 46, 60))))
    d = ImageDraw.Draw(im)

    def xy(lon, lat):
        return ((lon - lon0) / (lon1 - lon0) * W * S, (lat1 - lat) / (lat1 - lat0) * H * S)
    polys = _read_shp(sp["shp"])
    for rings in polys:
        for ring in rings:
            d.polygon([xy(a, b) for a, b in ring], fill=tuple(sp.get("land", (86, 92, 80))))
    for rings in polys:                                      # borders and coasts on top
        for ring in rings:
            d.line([xy(a, b) for a, b in ring] + [xy(*ring[0])], fill=tuple(sp.get("border", (150, 156, 142))), width=3 * S)
    for lat in range(45, 64, 5):                             # faint graticule
        d.line([xy(lon0, lat), xy(lon1, lat)], fill=(52, 70, 84), width=S)
    for lon in range(10, 36, 5):
        d.line([xy(lon, lat0), xy(lon, lat1)], fill=(52, 70, 84), width=S)
    return im.resize((W, H), Image.LANCZOS)


def _read_shp(path):
    """Minimal ESRI shapefile polygon reader (type 5)."""
    import struct
    data = open(path, "rb").read()
    out = []
    i = 100
    while i < len(data):
        rec_len = struct.unpack(">i", data[i + 4:i + 8])[0] * 2
        rec = data[i + 8:i + 8 + rec_len]
        i += 8 + rec_len
        st = struct.unpack("<i", rec[:4])[0]
        if st != 5:
            continue
        nparts, npts = struct.unpack("<ii", rec[36:44])
        parts = list(struct.unpack(f"<{nparts}i", rec[44:44 + 4 * nparts]))
        pts = struct.unpack(f"<{2 * npts}d", rec[44 + 4 * nparts:44 + 4 * nparts + 16 * npts])
        P = [(pts[2 * k], pts[2 * k + 1]) for k in range(npts)]
        rings = []
        for a, b in zip(parts, parts[1:] + [npts]):
            rings.append(P[a:b])
        out.append(rings)
    return out


def polar(sp):
    """North-polar map (azimuthal equidistant, centre the pole, out to latitude sp["lat_min"]): sea, land, coasts, a faint
    graticule.  Rotated so longitude sp["lon_down"] points straight down.  Natural Earth 1:110m (public domain)."""
    S_ = sp.get("size", 2400)
    lat_min, lon_down = sp.get("lat_min", 40.0), sp.get("lon_down", 30.0)
    SS = 2
    W = S_ * SS
    im = Image.new("RGB", (W, W), tuple(sp.get("sea", (22, 40, 52))))
    d = ImageDraw.Draw(im)

    def xy(lon, lat):
        r = (90.0 - lat) / (90.0 - lat_min) * W / 2
        a = math.radians(lon - lon_down)
        return (W / 2 + r * math.sin(a), W / 2 + r * math.cos(a))
    polys = _read_shp(sp["shp"])
    for rings in polys:
        for ring in rings:
            if max(b for a, b in ring) < lat_min - 8:
                continue
            pts = [xy(a, max(b, lat_min - 12)) for a, b in ring]
            d.polygon(pts, fill=tuple(sp.get("land", (84, 92, 80))))
    for rings in polys:
        for ring in rings:
            if max(b for a, b in ring) < lat_min - 8:
                continue
            pts = [xy(a, max(b, lat_min - 12)) for a, b in ring]
            d.line(pts + [pts[0]], fill=tuple(sp.get("border", (140, 150, 134))), width=2 * SS)
    for lat in range(50, 90, 10):
        r = (90.0 - lat) / (90.0 - lat_min) * W / 2
        d.ellipse([W / 2 - r, W / 2 - r, W / 2 + r, W / 2 + r], outline=(46, 66, 80), width=SS)
    for lon in range(0, 360, 30):
        d.line([xy(lon, 88), xy(lon, lat_min)], fill=(46, 66, 80), width=SS)
    return im.resize((S_, S_), Image.LANCZOS)


def note(sp):
    """A page of lined notebook paper, water-stained and smudged; the handwriting is illegible pencil scribble except
    one number (sp["num"]).  Drawn without any real words."""
    import random
    rnd = random.Random(sp.get("seed", 3))
    W, H = 1024, 1400
    im = Image.new("RGB", (W, H), (226, 220, 200))
    d = ImageDraw.Draw(im)
    for y in range(160, H - 60, 62):
        d.line([(40, y), (W - 40, y)], fill=(160, 178, 196), width=3)
    d.line([(130, 0), (130, H)], fill=(196, 130, 130), width=3)
    # scribble lines: pencil strokes that look like hurried writing but spell nothing
    for li, y in enumerate(range(150, H - 120, 62)):
        if li > 16:
            break
        x = 150 + rnd.randint(0, 30)
        end = W - 60 - rnd.randint(0, 260)
        while x < end:
            wlen = rnd.randint(40, 140)
            pts = []
            for k in range(wlen // 6):
                pts.append((x + k * 6, y - 8 - rnd.randint(0, 26) * (0.5 + 0.5 * math.sin(k * 1.7 + li))))
            if len(pts) > 1:
                d.line(pts, fill=(70, 70, 76), width=4)
            x += wlen + rnd.randint(18, 40)
    # the one readable number, in the same pencil hand: drawn as strokes
    def digits(dd, x0, y0, h, col, wdt):
        def arc(cx, cy, r, a0, a1, n=24):
            return [(cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a))) for a in np.linspace(a0, a1, n)]
        two = arc(x0 + h * 0.28, y0 + h * 0.27, h * 0.26, 200, 380) + [(x0 + h * 0.04, y0 + h * 0.98), (x0 + h * 0.6, y0 + h * 0.95)]
        three = arc(x0 + h * 0.98, y0 + h * 0.25, h * 0.24, 200, 450) + arc(x0 + h * 0.98, y0 + h * 0.72, h * 0.27, 270, 520)
        for st in (two, three):
            dd.line([(a + rnd.uniform(-2, 2), b + rnd.uniform(-2, 2)) for a, b in st], fill=col, width=wdt, joint="curve")
    import numpy as np
    NX, NY = 150, 160
    d.rectangle([NX - 10, NY - 6, NX + 300, NY + 120], fill=(226, 220, 200))
    for y in (212,):
        d.line([(NX - 10, y), (NX + 300, y)], fill=(160, 178, 196), width=3)
    digits(d, NX, NY - 40, 130, (52, 52, 60), 11)
    # water stains: blotches that darken and smear
    st = Image.new("L", (W, H), 0)
    ds = ImageDraw.Draw(st)
    for k in range(14):
        cx, cy, r = rnd.randint(0, W), rnd.randint(0, H), rnd.randint(80, 320)
        ds.ellipse([cx - r, cy - r * 0.8, cx + r, cy + r * 0.8], fill=rnd.randint(40, 110))
    from PIL import ImageFilter
    st = st.filter(ImageFilter.GaussianBlur(40))
    dark = Image.new("RGB", (W, H), (176, 164, 132))
    im = Image.composite(dark, im, st)
    # keep the number readable: re-draw it slightly faded over the stain
    # the stain lies over the number too, but pencil (graphite) survives water: darken it back slightly
    d = ImageDraw.Draw(im)
    digits(d, NX, NY - 40, 130, (58, 58, 66), 9)
    return im


def drum_paper(sp):
    """Seismograph drum paper: off-white with a fine time grid (the trace itself is drawn in 3D by the pen)."""
    W, H = 2048, 1024
    im = Image.new("RGB", (W, H), (232, 228, 214))
    d = ImageDraw.Draw(im)
    for x in range(0, W, 32):
        d.line([(x, 0), (x, H)], fill=(200, 196, 184) if x % 160 else (170, 166, 154), width=2)
    for y in range(0, H, 64):
        d.line([(0, y), (W, y)], fill=(214, 210, 198), width=2)
    return im


def bottle_label(sp):
    """A plain pharmacy label: HYDROGEN PEROXIDE 3% / TOPICAL SOLUTION (no brand)."""
    W, H = 1600, 640
    im = Image.new("RGB", (W, H), (240, 238, 232))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 70], fill=(36, 70, 130))
    d.rectangle([0, H - 70, W, H], fill=(36, 70, 130))
    for i, (t, px) in enumerate(((sp.get("l1", "HYDROGEN PEROXIDE"), 120), (sp.get("l2", "3% TOPICAL SOLUTION"), 82), (sp.get("l3", "FIRST AID ANTISEPTIC"), 64))):
        f = font(px)
        tw = d.textlength(t, font=f)
        d.text(((W - tw) / 2, 120 + i * 150), t, font=f, fill=(30, 40, 60))
    return im


if __name__ == "__main__":
    out, sp = sys.argv[1], json.loads(sys.argv[2])
    globals()[sp["kind"]](sp).save(out)
