"""Small image steps the documents need after the renders and FEA runs:
  hero_<kind>_<view>_crop.png   studio renders cropped to the drone (16:10)
  fea_*_clean.png               FEA pictures without the PyVista title strip
  hero_quad_vs_8k.png           the quad for the 5200 and the quad for the 8000 side by side, labelled
Run: python post_images.py   (after blender_hero.py and fea.py)"""
import os
import numpy as np
from PIL import Image, ImageOps, ImageDraw, ImageFont

def crop_drone(src, dst):
    im = Image.open(src).convert("RGB"); a = np.asarray(im).astype(int)
    lum = a.mean(axis=2); sat = a.max(axis=2) - a.min(axis=2)
    ys, xs = np.where((lum < 170) | (sat > 60))
    x0, x1 = np.percentile(xs, 0.2), np.percentile(xs, 99.8); y0, y1 = np.percentile(ys, 0.2), np.percentile(ys, 99.8)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; w, h = (x1 - x0) * 1.14, (y1 - y0) * 1.18
    w, h = (h * 1.6, h) if w / h < 1.6 else (w, w / 1.6)
    H, W = a.shape[:2]; x0c, y0c = max(0, cx - w / 2), max(0, cy - h / 2)
    im.crop((int(x0c), int(y0c), int(min(W, x0c + w)), int(min(H, y0c + h)))).save(dst)

for k in ("quad", "octo", "quad8k"):
    for v in ("iso", "rear"):
        if os.path.exists(f"hero_{k}_{v}.png"):
            crop_drone(f"hero_{k}_{v}.png", f"hero_{k}_{v}_crop.png")

for f in ("fea_A_motor_plate", "fea_B_clamp_quad", "fea_B_clamp_octo"):
    if os.path.exists(f + ".png"):
        im = Image.open(f + ".png"); w, h = im.size
        im.crop((0, 70, w, h)).save(f + "_clean.png")

if os.path.exists("hero_quad_iso.png") and os.path.exists("hero_quad8k_iso.png"):
    def tight(fn):
        im = Image.open(fn).convert("RGB"); b = ImageOps.invert(im).getbbox()
        return im.crop((max(0, b[0] - 20), max(0, b[1] - 20), min(im.width, b[2] + 20), min(im.height, b[3] + 20)))
    a, b = tight("hero_quad_iso.png"), tight("hero_quad8k_iso.png")
    h = max(a.height, b.height); top = 110
    out = Image.new("RGB", (a.width + b.width + 60, h + top), "white")
    out.paste(a, (0, top + h - a.height)); out.paste(b, (a.width + 60, top + h - b.height))
    d = ImageDraw.Draw(out)
    bold, reg = ImageFont.truetype("segoeuib.ttf", 62), ImageFont.truetype("segoeui.ttf", 50)     # Windows fonts; swap for DejaVuSans on Linux
    d.text((20, 0), "Gens Ace 5200", fill=(33, 37, 41), font=bold); d.text((20, 62), "60 mm canopy, as designed", fill=(92, 99, 106), font=reg)
    d.text((a.width + 80, 0), "CNHL 8000 hard case", fill=(33, 37, 41), font=bold); d.text((a.width + 80, 62), "80 mm canopy, lighter build", fill=(92, 99, 106), font=reg)
    out.save("hero_quad_vs_8k.png")
print("post_images done")
