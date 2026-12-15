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


if __name__ == "__main__":
    out, sp = sys.argv[1], json.loads(sys.argv[2])
    globals()[sp["kind"]](sp).save(out)
