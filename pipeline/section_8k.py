"""Cross-section through the battery bay (plane x = 0, looking from the nose) of the quad drawn for the Gens Ace 5200
and the quad drawn for the CNHL 8000, with the measured clearances around each pack.
Writes section_8k.png and section_8k.json.  Run: python section_8k.py"""
import json, numpy as np, pyvista as pv
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
from md_render import load

SHOW = ("covers/canopy", "power/battery", "frame", "sensors/top", "avionics", "power/wiring")
def is_pack(it): return it["group"] == "power/battery" and it["name"].startswith(("battery_cells", "battery_hard_case"))
def is_above(it): return it["name"] in ("canopy_shell", "up_lidar_cradle", "top_window_PC") or it["name"].startswith("lidar_up_TF-Luna")

def pts_of(base, it):
    return base[it["key"]].transform(np.array(it["M"]), inplace=False)

out = {}
fig, axs = plt.subplots(1, 2, figsize=(12.5, 5.2), sharey=True)
for ax, (kind, title) in zip(axs, (("quad", "Quad + Gens Ace 5200 (60 mm canopy)"), ("quad8k", "Quad + CNHL 8000 hard case (80 mm canopy)"))):
    base, J = load(f"meituan_drop_{kind}_final")
    col = J["colors"]
    pack = canopy = None; above = []
    for it in J["instances"]:
        if not it["group"].startswith(SHOW) or it["key"] not in base:
            continue
        m = pts_of(base, it)
        if is_pack(it): pack = m
        if is_above(it): above.append(m)
        sl = m.slice(normal="x", origin=(0, 0, 0))
        if sl.n_points == 0:
            continue
        sl = sl.strip()
        c = col[it["color"]]
        for i in range(sl.n_cells):
            p = sl.get_cell(i).points
            closed = np.linalg.norm(p[0] - p[-1]) < 0.5 and len(p) > 3
            if closed and it["color"] not in ("canopy",):
                ax.add_patch(Polygon(p[:, 1:], closed=True, fc=c, ec="none", alpha=0.85 if it["color"] != "window" else 0.4))
            ax.plot(p[:, 1], p[:, 2], color=c if it["color"] not in ("battery_wrap",) else "#111", lw=0.9 if it["color"] != "canopy" else 1.6)
    C = json.load(open("bay_clearance.json"))[kind]["clearances_mm"]
    txt = (f"pack to canopy: {C['pack to canopy shell']:.1f} mm" + chr(10) +
           f"pack to lidar and cradle: {min(C['pack to lidar cradle'], C['pack to upward lidar']):.1f} mm" + chr(10) +
           f"straps to lidar and cradle: {min(C['straps to lidar cradle'], C['straps to upward lidar']):.1f} mm" + chr(10) +
           f"leads to canopy: {C['leads to canopy shell']:.1f} mm")
    ax.text(-121, -24, txt, fontsize=8.3, va="top", ha="left", color="#212529", bbox=dict(fc="white", ec="#ced4da", lw=0.6, boxstyle="round,pad=0.35"))
    out[kind] = C
    ax.set_title(title, fontsize=10.5, loc="left")
    ax.set_aspect("equal"); ax.set_xlim(-125, 125); ax.set_ylim(-62, 100)
    ax.set_xlabel("y (mm); the lead end of the pack is on the left"); ax.grid(alpha=0.25)
axs[0].set_ylabel("z (mm) above the frame centre")
fig.suptitle("Section through the battery bay at x = 0, seen from the nose (clearances measured on the CAD solids, nominal pack size)", fontsize=12, x=0.01, ha="left")
fig.tight_layout(); fig.savefig("section_8k.png", dpi=170); plt.close(fig)
json.dump(out, open("section_8k.json", "w"), indent=1)
print(out)
