"""Draw part labels with leader lines on a Blender still, from the anchors blender_hero.py projected.
Usage: python annotate.py hero_quad_xray  ->  hero_quad_xray_labelled.png"""
import sys, json
from PIL import Image, ImageDraw, ImageFont

name = sys.argv[1]
img = Image.open(name + ".png").convert("RGB")
J = json.load(open(name + "_labels.json"))
W, H = img.size
d = ImageDraw.Draw(img)
font = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 34)
bold = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 34)
pts = [(L["text"], L["uv"][0] * W, L["uv"][1] * H) for L in J["labels"] if 0 < L["uv"][0] < 1 and 0 < L["uv"][1] < 1]
left = sorted([p for p in pts if p[1] < W / 2], key=lambda p: p[2])
right = sorted([p for p in pts if p[1] >= W / 2], key=lambda p: p[2])
INK, LINE = (33, 37, 41), (73, 80, 87)
def column(items, x_text, align):
    if not items:
        return
    n = len(items); top, bot = 0.10 * H, 0.92 * H
    ys = [top + (bot - top) * (i + 0.5) / n for i in range(n)]
    # pull each label toward its anchor height but keep at least 95 px apart
    ys = [0.5 * y + 0.5 * p[2] for y, p in zip(ys, items)]
    for i in range(1, n):
        ys[i] = max(ys[i], ys[i - 1] + 95)
    for i in range(n - 2, -1, -1):
        ys[i] = min(ys[i], ys[i + 1] - 95)
    for (text, ax, ay), y in zip(items, ys):
        words, lines, cur = text.split(), [], ""
        for w in words:                                   # wrap at ~26 characters
            if len(cur) + len(w) + 1 > 26 and cur:
                lines.append(cur); cur = w
            else:
                cur = (cur + " " + w).strip()
        lines.append(cur)
        tw = max(d.textlength(l, font=bold if k == 0 else font) for k, l in enumerate(lines)); th = 40 * len(lines)   # first line is bold: measure it bold
        x0 = x_text if align == "left" else x_text - tw
        y0 = y - th / 2
        d.rounded_rectangle((x0 - 14, y0 - 8, x0 + tw + 14, y0 + th + 8), 10, fill=(255, 255, 255), outline=(206, 212, 218), width=2)
        for k, l in enumerate(lines):
            d.text((x0, y0 + 40 * k), l, fill=INK, font=bold if k == 0 else font)
        sx = x0 + tw + 14 if align == "left" else x0 - 14
        d.line([(sx, y), (ax, ay)], fill=LINE, width=3)
        d.ellipse((ax - 9, ay - 9, ax + 9, ay + 9), fill=(201, 42, 42), outline=(255, 255, 255), width=3)
column(left, 40, "left")
column(right, W - 40, "right")
img.save(name + "_labelled.png")
print("labelled", name, len(pts))
