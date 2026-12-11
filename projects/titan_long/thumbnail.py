"""Run: python3 projects/titan_long/thumbnail.py (after the render).  Thumbnail 1280x720: Titan in the deep (L31b), a magnifier on the hull showing the cracked carbon layers (L49),
and IT WARNED THEM.  Built from rendered frames."""
from PIL import Image, ImageDraw, ImageFont, ImageEnhance, ImageFilter
R = "/home/user/3d-shorts-claude-skill"
F = f"{R}/out/titan_long/clip/frames"
W, H = 1280, 720
base = Image.open(f"{F}/L31b/f_00040.png").convert("RGB").resize((W, H), Image.LANCZOS)
base = ImageEnhance.Contrast(ImageEnhance.Brightness(base).enhance(1.25)).enhance(1.15)
# darken the top band so the words read
grad = Image.new("L", (1, H))
for y in range(H):
    grad.putpixel((0, y), int(200 * max(0.0, 1 - y / 260)))
shade = Image.new("RGB", (W, H), (2, 12, 18))
base = Image.composite(shade, base, grad.resize((W, H)))
# magnifier: cracked layers
crack = Image.open(f"{F}/L49/f_00140.png").convert("RGB")
cx, cy, r = 1000, 560, 300
crack = crack.crop((cx - r, cy - r, cx + r, cy + r))
crack = ImageEnhance.Brightness(crack).enhance(1.35)
D = 300
crack = crack.resize((D, D), Image.LANCZOS)
mask = Image.new("L", (D, D), 0); ImageDraw.Draw(mask).ellipse((0, 0, D - 1, D - 1), fill=255)
mx, my = 120, 330                                  # magnifier top-left
hx, hy = 640, 470                                  # point on the hull
d = ImageDraw.Draw(base)
CORAL = (255, 92, 72)
ccx, ccy = mx + D / 2, my + D / 2
d.line((ccx + D / 2 * 0.86, ccy - D / 2 * 0.5, hx, hy), fill=CORAL, width=5)
d.ellipse((hx - 11, hy - 11, hx + 11, hy + 11), fill=CORAL)
glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
ImageDraw.Draw(glow).ellipse((mx - 14, my - 14, mx + D + 14, my + D + 14), fill=(0, 0, 0, 170))
base = Image.alpha_composite(base.convert("RGBA"), glow.filter(ImageFilter.GaussianBlur(10)))
base.paste(crack, (mx, my), mask)
d = ImageDraw.Draw(base)
d.ellipse((mx - 4, my - 4, mx + D + 4, my + D + 4), outline=CORAL, width=8)
# words
f = ImageFont.truetype(f"{R}/assets/fonts/Barlow-Bold.ttf", 150)
words = [("IT ", (255, 255, 255)), ("WARNED ", CORAL), ("THEM", (255, 255, 255))]
tw = sum(d.textlength(w, font=f) for w, _ in words)
x, y = (W - tw) / 2, 10
for w, col in words:
    d.text((x + 4, y + 5), w, font=f, fill=(0, 0, 0, 200))
    d.text((x, y), w, font=f, fill=col + (255,))
    x += d.textlength(w, font=f)
base.convert("RGB").save(f"{R}/out/titan_long/thumbnail.png")
base.convert("RGB").save(f"{R}/out/titan_long/thumbnail.jpg", quality=92)
print("ok", base.size)
