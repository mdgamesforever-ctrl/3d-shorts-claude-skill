"""Apollo 13 thumbnail: 1280x720, the service module at the moment the bay 4 panel tears away,
with at most 4 big words. Usage: python thumbnail.py <frame.png> <out.jpg> [crop_x crop_y crop_w]"""
import sys
from PIL import Image, ImageDraw, ImageFont, ImageEnhance, ImageFilter

src, out = sys.argv[1], sys.argv[2]
cx, cy, cw = (int(v) for v in sys.argv[3:6]) if len(sys.argv) > 5 else (0, 0, 1920)
img = Image.open(src).convert("RGB")
img = img.crop((cx, cy, cx + cw, cy + cw * 9 // 16)).resize((1280, 720), Image.LANCZOS)
img = ImageEnhance.Contrast(ImageEnhance.Brightness(img).enhance(1.12)).enhance(1.08)

# darken the left side a little so the words read on a phone
shade = Image.new("L", (1280, 720), 0)
d = ImageDraw.Draw(shade)
for x in range(640):
    d.line([(x, 0), (x, 720)], fill=int(150 * (1 - x / 640) ** 1.5))
img = Image.composite(Image.new("RGB", img.size, (0, 0, 0)), img, shade)

font = "/usr/share/fonts/opentype/inter/InterDisplay-Black.otf"
lines = [("THE", 80, (255, 255, 255)), ("2-INCH", 150, (255, 196, 60)), ("DROP", 150, (255, 255, 255))]
draw = ImageDraw.Draw(img)
y = 200
for text, size, col in lines:
    f = ImageFont.truetype(font, size)
    glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).text((52, y), text, font=f, fill=(0, 0, 0, 230), stroke_width=10, stroke_fill=(0, 0, 0, 230))
    img.paste(glow.filter(ImageFilter.GaussianBlur(6)), (0, 0), glow.filter(ImageFilter.GaussianBlur(6)))
    draw.text((52, y), text, font=f, fill=col, stroke_width=4, stroke_fill=(0, 0, 0))
    y += int(size * 1.0)
img.save(out, quality=92)
print(out, img.size)
