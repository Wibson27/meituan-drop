"""Gust video: Blender frames + live simulation overlay (drift chart, gust speed, gap to the door) + captions -> MP4.
Usage: python gust_encode.py quad8k   (reads frames_<kind>_gust/####.png and gust_sim_<kind>.json)"""
import os, sys, subprocess, shutil
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from gust_timeline import Timeline, DUR, FPS, A0, A1, B0, B1, SLOW

kind = sys.argv[1] if len(sys.argv) > 1 else "quad8k"
TL = Timeline(f"meituan_drop_{kind}_final_scene.json")
g, R = TL.g, TL.runs
CLR = g["clearance_mm"]
COL = {"default": (217, 72, 15), "tight": (28, 126, 214)}
F = lambda s, b=False: ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf" if b else "C:/Windows/Fonts/segoeui.ttf", s)
INK, MUTED = (33, 37, 41), (92, 99, 106)

# ------------------------------------------------------------------ chart base (matplotlib), then curves drawn per frame with PIL
CW, CH, DPI = 580, 310, 100
TMAX = (A1 - A0) * SLOW
fig = plt.figure(figsize=(CW / DPI, CH / DPI), dpi=DPI)
fig.patch.set_alpha(0.0)
ax = fig.add_axes([0.14, 0.17, 0.82, 0.70])
ax.set_facecolor((1, 1, 1, 0.0))
YMIN = min(float(R[k]["drift_mm"][R[k]["t"] <= TMAX].min()) for k in R) - 15
ax.set_xlim(0, TMAX); ax.set_ylim(min(-30, YMIN), 280)
ax.axvspan(g["gust_start_s"], g["gust_start_s"] + 2 * g["gust_rise_s"], color="0.85", lw=0)
ax.text(g["gust_start_s"] + g["gust_rise_s"], 262, "gust", ha="center", va="top", fontsize=8, color="0.35")
ax.axhline(CLR, color="#c92a2a", lw=1.2, ls="--")
ax.text(TMAX - 0.05, CLR + 6, "prop reaches the door edge", ha="right", va="bottom", fontsize=8, color="#c92a2a")
ax.axhline(0, color="0.6", lw=0.8)
ax.set_xlabel("simulation time (s)", fontsize=8.5); ax.set_ylabel("drift toward the door (mm)", fontsize=8.5)
ax.tick_params(labelsize=8)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
ax.set_title("Drift toward the door (from the wind simulation)", fontsize=9, loc="left")
fig.canvas.draw()
base_chart = Image.frombuffer("RGBA", fig.canvas.get_width_height(), bytes(fig.canvas.buffer_rgba())).copy()
def to_px(t, y):
    px = ax.transData.transform(np.column_stack([t, y]))
    return [(float(a), float(CH - b)) for a, b in px]
plt.close(fig)

def curve(name, t_upto):
    r = R[name]; m = r["t"] <= t_upto + 1e-9
    if m.sum() < 2:
        return None
    return to_px(r["t"][m], r["drift_mm"][m])

def chart(t):
    im = Image.new("RGBA", (CW, CH), (255, 255, 255, 235)); im.alpha_composite(base_chart)
    d = ImageDraw.Draw(im)
    name, ts = TL.run_at(t)
    if t >= A0:
        upto = TMAX if (t >= A1) else ts
        pts = curve("default", upto)
        if pts:
            d.line(pts, fill=COL["default"] + ((110,) if t >= B0 else (255,)), width=3)
    if t >= B0:
        pts = curve("tight", ts)
        if pts:
            d.line(pts, fill=COL["tight"] + (255,), width=3)
    if A0 <= t < A1 + 0.5 * (B0 - A1) or t >= B0:
        x, y = to_px([ts], [TL.sample(t, "drift_mm")])[0]
        c = COL[name]; d.ellipse((x - 6, y - 6, x + 6, y + 6), fill=c + (255,), outline=(255, 255, 255, 255), width=2)
    # legend
    for i, (nm, lab) in enumerate((("default", "default tune"), ("tight", "tight tune"))):
        y0 = 40 + 18 * i
        d.line([(CW - 175, y0), (CW - 150, y0)], fill=COL[nm] + (255,), width=3); d.text((CW - 144, y0 - 9), lab, font=F(14), fill=INK)
    return im

def readout(t):
    name, ts = TL.run_at(t)
    gust = TL.sample(t, "gust_ms"); drift = TL.sample(t, "drift_mm"); gap = CLR - drift
    im = Image.new("RGBA", (470, 190), (255, 255, 255, 235)); d = ImageDraw.Draw(im)
    run = {"default": "Run 1: default tune", "tight": "Run 2: tight tune + 20 ms position data"}[name] if (t >= A0) else "Holding at box 7-2"
    d.text((16, 10), run, font=F(20, True), fill=COL[name] if t >= A0 else INK)
    d.text((16, 46), "gust from behind", font=F(18), fill=MUTED)
    L = 16 + gust * 38                                     # arrow length grows with gust speed (toward the locker = right)
    d.line([(190, 58), (190 + L, 58)], fill=INK, width=5)
    if L > 2:
        d.polygon([(190 + L + 14, 58), (190 + L, 50), (190 + L, 66)], fill=INK)
    d.text((190 + L + 22, 45), f"{gust:.1f} m/s", font=F(20, True), fill=INK)
    d.text((16, 84), f"drift toward the door: {drift:.0f} mm" if drift >= -0.5 else f"swung back: {-drift:.0f} mm away from the door", font=F(20), fill=INK)
    if gap >= 0:
        d.text((16, 120), f"gap to the door: {gap:.0f} mm", font=F(24, True), fill=(47, 158, 68))
    else:
        d.text((16, 120), f"prop {-gap:.0f} mm past the door edge", font=F(24, True), fill=(201, 42, 42))
    d.text((16, 156), f"real time x {SLOW:g} (slowed down)" if t >= A0 else "door open, prop tips 150 mm clear", font=F(15), fill=MUTED)
    return im

def caption(t):
    for a, b, txt in TL.cap:
        if a <= t < b:
            alpha = min(1.0, (t - a) / 0.3, (b - t) / 0.3)
            return txt, max(0.0, alpha)
    return "", 0.0

src = f"frames_{kind}_gust"; dst = f"frames_{kind}_gust_comp"
shutil.rmtree(dst, ignore_errors=True); os.makedirs(dst)
title = f"MEITUAN-DROP  |  QUAD + CNHL 8000  |  a gust at the locker (simulation)"
n = int(DUR * FPS)
PREVIEW = [int(x) for x in os.environ.get("GUST_PREVIEW", "").split(",") if x]
for f in (PREVIEW or range(n)):
    t = f / FPS
    im = Image.open(os.path.join(src, f"{f:04d}.png")).convert("RGBA")
    d = ImageDraw.Draw(im)
    tw = d.textlength(title, font=F(26, True)); d.rounded_rectangle((24, 22, 24 + tw + 28, 22 + 46), 8, fill=(33, 37, 41, 160)); d.text((38, 28), title, font=F(26, True), fill=(255, 255, 255))
    im.alpha_composite(chart(t), (30, 86))
    im.alpha_composite(readout(t), (30, 760))
    txt, a = caption(t)
    if txt and a > 0:
        fs = 34 if len(txt) <= 80 else 30
        w = d.textlength(txt, font=F(fs)); x0 = (1920 - w) / 2
        ov = Image.new("RGBA", im.size, (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
        od.rounded_rectangle((x0 - 20, 980, x0 + w + 20, 980 + fs + 26), 8, fill=(0, 0, 0, int(140 * a)))
        od.text((x0, 988), txt, font=F(fs), fill=(255, 255, 255, int(255 * a)))
        im.alpha_composite(ov)
    im.convert("RGB").save(os.path.join(dst, f"{f:04d}.png"))
if PREVIEW:
    sys.exit(0)
out = f"meituan_drop_{kind}_gust_at_locker.mp4"
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-start_number", "0", "-i", os.path.join(dst, "%04d.png"),
                "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-map_metadata", "-1", out], check=True)
print("wrote", out, os.path.getsize(out) // 1024, "KB")
