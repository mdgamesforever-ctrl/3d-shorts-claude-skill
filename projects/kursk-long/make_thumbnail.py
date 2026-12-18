"""Thumbnail for the Kursk long video: 1280x720, a rendered frame plus at most 4 big words.
(Named make_* on purpose: every other .py in the project folder counts as hero code and would change the render signatures.)

    .venv/bin/python projects/kursk-long/make_thumbnail.py <frame.png> [out.jpg]

Used: out/kursk-long/final_1920x1080_dn/frames/flash/f_00022.png

The frame should be the hero at its most telling moment (the second blast tearing the bow open on the seabed).
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FONT = os.path.join(ROOT, "assets", "fonts", "Barlow-Bold.ttf")
W, H = 1280, 720
LINES = [("FIRST AID", (255, 255, 255)), ("SANK IT", (255, 150, 60))]


def main(src, dst):
    im = Image.open(src).convert("RGB")
    s = max(W / im.width, H / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    x0 = (im.width - W) // 2
    y0 = (im.height - H) // 2
    im = im.crop((x0, y0, x0 + W, y0 + H))
    # darken the left side so the words read on a phone
    shade = Image.new("L", (W, H))
    sd = ImageDraw.Draw(shade)
    for x in range(W):
        sd.line([(x, 0), (x, H)], fill=int(170 * max(0.0, 1.0 - x / (W * 0.62))))
    im = Image.composite(Image.new("RGB", (W, H), (0, 0, 0)), im, shade)
    d = ImageDraw.Draw(im)
    font = ImageFont.truetype(FONT, 132)
    y = H // 2 - 150
    for text, col in LINES:
        d.text((64, y), text, font=font, fill=col, stroke_width=6, stroke_fill=(0, 0, 0))
        y += 150
    im.save(dst, quality=93)
    print("thumbnail:", dst)


if __name__ == "__main__":
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "out", "kursk-long", "thumbnail.jpg")
    main(src, dst)
