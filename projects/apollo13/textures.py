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


if __name__ == "__main__":
    out, sp = sys.argv[1], json.loads(sys.argv[2])
    globals()[sp["kind"]](sp).save(out)
