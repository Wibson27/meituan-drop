"""Render Meituan-Drop meshes with PyVista (offscreen). Usage: python md_render.py <prefix> [views...]"""
import sys, json
import numpy as np
import pyvista as pv

pv.OFF_SCREEN = True

def load(prefix):
    d = np.load(prefix + "_meshes.npz")
    J = json.load(open(prefix + "_instances.json"))
    keys = sorted({k.split("|")[0] for k in d.files})
    base = {}
    for k in keys:
        V, N, F = d[k + "|V"], d[k + "|N"], d[k + "|F"]
        faces = np.hstack([np.full((len(F), 1), 3, dtype=np.int64), F.astype(np.int64)]).ravel()
        m = pv.PolyData(V.astype(np.float64), faces)
        m.point_data["Normals"] = N
        base[k] = m
    return base, J

def make_plotter(size=(1600, 1000), bg="white"):
    pl = pv.Plotter(off_screen=True, window_size=size)
    pl.set_background(bg, top="#e8edf3")
    pl.enable_anti_aliasing("ssaa")
    return pl

def add_instances(pl, base, J, filt=None, extra_M=None):
    actors = []
    for it in J["instances"]:
        if filt and not filt(it):
            continue
        m = base.get(it["key"])
        if m is None:
            continue
        M = np.array(it["M"])
        if extra_M is not None:
            M = extra_M @ M
        mm = m.transform(M, inplace=False)
        c = J["colors"][it["color"]]
        spec = 0.5 if it["color"] in ("alu_silver", "steel", "brass", "gold", "canopy", "xt60_yellow") else 0.25
        a = pl.add_mesh(mm, color=c, smooth_shading=True, specular=spec, specular_power=25, ambient=0.18, diffuse=0.85)
        actors.append((a, it))
    return actors

VIEWS = {
    "iso": ((1.0, -1.0, 0.75), 1.0), "iso_rear": ((-1.0, 1.0, 0.6), 1.0), "top": ((0.0001, 0, 1), 1.0), "side": ((0, -1, 0.0001), 1.0),
    "front": ((1, 0.0001, 0.0001), 1.0), "under": ((0.7, -0.8, -0.65), 1.0),
}

def shot(prefix, name, direction, focus=None, dist=None, size=(1600, 1000), filt=None, up=(0, 0, 1)):
    base, J = load(prefix)
    pl = make_plotter(size)
    add_instances(pl, base, J, filt)
    pl.add_light(pv.Light(position=(2000, -1500, 3000), light_type="scene light", intensity=0.6))
    b = pl.bounds
    c = focus or ((b[0] + b[1]) / 2, (b[2] + b[3]) / 2, (b[4] + b[5]) / 2)
    D = dist or 1.9 * max(b[1] - b[0], b[3] - b[2], b[5] - b[4])
    d = np.array(direction, float); d /= np.linalg.norm(d)
    pl.camera.position = tuple(np.array(c) + d * D)
    pl.camera.focal_point = c
    pl.camera.up = up if abs(d[2]) < 0.99 else (1, 0, 0)
    pl.camera.view_angle = 30
    pl.screenshot(f"{prefix}_{name}.png")
    pl.close()

if __name__ == "__main__":
    prefix = sys.argv[1]
    which = sys.argv[2:] or list(VIEWS)
    for v in which:
        if v in VIEWS:
            shot(prefix, v, VIEWS[v][0])
        elif v == "centre":
            shot(prefix, v, (0.9, -0.8, 0.65), focus=(0, 0, 20), dist=650)
        elif v == "motor":
            shot(prefix, v, (0.6, -1.0, 0.5), focus=None, dist=None, filt=lambda it: it["group"].startswith(("propulsion/motor_1", "arms/arm_1")) and "loom" not in it["name"])
        elif v == "bottom_close":
            shot(prefix, v, (0.6, -0.7, -0.7), focus=(0, 0, -40), dist=750)
        elif v == "nocanopy":
            shot(prefix, v, (0.9, -0.8, 0.8), focus=(0, 0, 10), dist=700, filt=lambda it: not it["group"].startswith("covers/canopy"))
        elif v == "stack":
            shot(prefix, v, (0.8, -0.9, 0.9), focus=(0, 0, 0), dist=360,
                 filt=lambda it: it["group"].startswith(("avionics/stack", "avionics/power", "frame")) and "top_plate" not in it["name"])
    print("rendered", which)
