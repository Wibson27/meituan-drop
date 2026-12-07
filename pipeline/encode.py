"""Frames -> captioned MP4 (H.264) with ffmpeg. Usage: python encode.py quad|octo"""
import sys, os, subprocess
from anim_timeline import Timeline, FPS

kind = sys.argv[1]
TL = Timeline(f"meituan_drop_{kind}_final_scene.json")
font = "C\\:/Windows/Fonts/segoeui.ttf"
bold = "C\\:/Windows/Fonts/segoeuib.ttf"
filters = []
for i, (a, b, txt) in enumerate(TL.cap):
    fn = f"cap_{kind}_{i}.txt"
    open(fn, "w", encoding="utf-8").write(txt)
    # fade each caption in and out over 0.3 s
    alpha = f"if(lt(t,{a}+0.3),(t-{a})/0.3,if(gt(t,{b}-0.3),({b}-t)/0.3,1))"
    filters.append(f"drawtext=fontfile='{font}':textfile='{fn}':fontsize={40 if len(txt) <= 70 else 33}:fontcolor=white:alpha='{alpha}':"
                   f"box=1:boxcolor=black@0.55:boxborderw=18:x=(w-text_w)/2:y=h-text_h-70:enable='between(t,{a},{b})'")
title = f"MEITUAN-DROP  |  {'QUAD 550' if kind == 'quad' else 'OCTO 1.2 m'}  |  locker pickup demo (rod mount left empty)"
open(f"title_{kind}.txt", "w", encoding="utf-8").write(title)
filters.append(f"drawtext=fontfile='{bold}':textfile='title_{kind}.txt':fontsize=26:fontcolor=white@0.9:box=1:boxcolor=0x212529@0.6:boxborderw=12:x=36:y=34")
vf = ",".join(filters)
out = f"meituan_drop_{kind}_locker_demo.mp4"
cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-start_number", "0", "-i", os.path.join(f"frames_{kind}", "%04d.png"),
       "-vf", vf, "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out]
subprocess.run(cmd, check=True)
print("wrote", out, os.path.getsize(out) // 1024, "KB")
