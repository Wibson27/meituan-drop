"""Report figures that combine several result files: arm vibration map, mass breakdown, locker geometry."""
import json, csv, math
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, FancyArrowPatch

plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 150})
C = {"quad": "#2a6fdb", "octo": "#d9480f"}
R = json.load(open("fea_results.json"))

# ------------------------------------------------------------------ 1  arm vibration vs motor speed bands
fig, ax = plt.subplots(figsize=(10, 3.6))
for i, kind in enumerate(("quad", "octo")):
    d = R[f"D_arm_{kind}"]; y = 1 - i
    hov_e, hov_b, mx = d["rpm_hover_empty"] / 60, d["rpm_hover_bag"] / 60, d["rpm_max"] / 60
    ax.add_patch(Rectangle((0.8 * hov_e, y - 0.32), mx - 0.8 * hov_e, 0.64, color=C[kind], alpha=0.13, lw=0))
    ax.add_patch(Rectangle((hov_e, y - 0.32), hov_b - hov_e, 0.64, color=C[kind], alpha=0.35, lw=0))
    ax.add_patch(Rectangle((1.6 * hov_e, y - 0.32), 2 * mx - 1.6 * hov_e, 0.64, fill=False, hatch="///", ec=C[kind], alpha=0.35, lw=0))
    fb = d["f_bend_Hz"][0]; fb70 = d["f_bend_Hz_E70"][0]
    ax.plot([fb, fb70], [y, y], color="k", lw=4, solid_capstyle="butt")
    ax.text(fb70 + 4, y + 0.36, f"arm bending {fb:.0f}-{fb70:.0f} Hz", fontsize=8, va="center")
    ft = d["f_torsion_Hz"]
    ax.plot([ft["G=3GPa"], ft["G=8GPa"]], [y - 0.12, y - 0.12], color="#7048e8", lw=4, solid_capstyle="butt")
    ax.text(ft["G=8GPa"] + 4, y - 0.38, f"arm twist {ft['G=3GPa']:.0f}-{ft['G=8GPa']:.0f} Hz", fontsize=8, va="center", color="#7048e8")
    ax.text(-8, y, f"{kind}\n{d['free_len_mm']:.0f} mm free arm", ha="right", va="center", fontsize=9, color=C[kind], fontweight="bold")
ax.set_xlim(0, 360); ax.set_ylim(-0.6, 1.6); ax.set_yticks([])
ax.set_xlabel("frequency (Hz)")
ax.set_title("Arm natural frequencies vs what the motors shake them at")
from matplotlib.patches import Patch
ax.legend(handles=[Patch(color="0.4", alpha=0.35, label="hover, empty to with bag (1 x rpm)"), Patch(color="0.4", alpha=0.13, label="manoeuvring range (1 x rpm)"),
                   Patch(fill=False, hatch="///", ec="0.4", label="blade passing (2 x rpm)")], fontsize=8, frameon=False, loc="upper right", ncol=3, bbox_to_anchor=(1.0, 1.02))
fig.tight_layout(); fig.savefig("fig_arm_vibration.png"); plt.close(fig)

# ------------------------------------------------------------------ 2  mass breakdown (same grouping as the Sheet)
def groups(kind):
    rows = list(csv.DictReader(open(f"meituan_drop_{kind}_final_parts.csv", encoding="utf-8")))
    G = {k: 0.0 for k in ("Frame, arms, clamps, motor mounts", "Motors and props", "ESCs, pods and wiring", "Flight controller, power, GPS, radio, battery tray",
                          "Battery", "Sensors and camera", "Rod rail (rod left out) and winch", "Landing gear", "Covers: canopy, windows, skirts", "Allowance")}
    for r in rows:
        g, c, p, m = r["group"], r["category"], r["part"], float(r["mass_g"])
        if g == "misc":
            k = "Allowance"
        elif g.startswith("propulsion"):
            k = "Motors and props"
        elif g.startswith("arms"):
            k = "ESCs, pods and wiring" if (c in ("esc", "wiring") or "esc_pod" in p) else "Frame, arms, clamps, motor mounts"
        elif g == "frame":
            k = "Frame, arms, clamps, motor mounts"
        elif g == "power/wiring":
            k = "ESCs, pods and wiring"
        elif g.startswith("avionics") or (g == "power/battery" and c != "battery"):
            k = "Flight controller, power, GPS, radio, battery tray"
        elif g == "power/battery":
            k = "Battery"
        elif g.startswith("sensors"):
            k = "Sensors and camera"
        elif g.startswith("payload"):
            k = "Rod rail (rod left out) and winch"
        elif g.startswith("landing"):
            k = "Landing gear"
        elif g.startswith("covers"):
            k = "Covers: canopy, windows, skirts"
        else:
            raise KeyError(g)
        G[k] += m
    return G
Gq, Go = groups("quad"), groups("octo")
json.dump({"quad": Gq, "octo": Go, "quad8k": groups("quad8k")}, open("mass_groups.json", "w"), indent=1)
fig, ax = plt.subplots(figsize=(10, 4.2))
names = list(Gq)[::-1]
ys = range(len(names))
ax.barh([y + 0.2 for y in ys], [Gq[n] for n in names], height=0.38, color=C["quad"], label=f"quad 550: {sum(Gq.values()):,.0f} g")
ax.barh([y - 0.2 for y in ys], [Go[n] for n in names], height=0.38, color=C["octo"], label=f"octo 1.2 m: {sum(Go.values()):,.0f} g")
for y, n in zip(ys, names):
    ax.text(Gq[n] + 8, y + 0.2, f"{Gq[n]:.0f}", va="center", fontsize=7.5); ax.text(Go[n] + 8, y - 0.2, f"{Go[n]:.0f}", va="center", fontsize=7.5)
ax.set_yticks(list(ys), names); ax.set_xlabel("mass (g)"); ax.legend(frameon=False, loc="lower right")
ax.set_title("Where the weight is (final-design CAD, without the bag)")
fig.tight_layout(); fig.savefig("fig_mass_breakdown.png"); plt.close(fig)

# ------------------------------------------------------------------ 3  plan view of the hold point, both drones
fig, axs = plt.subplots(1, 2, figsize=(12, 4.6))
for ax, kind in zip(axs, ("quad", "octo")):
    sc = json.load(open(f"meituan_drop_{kind}_final_scene.json"))
    s, tip, door = sc["stand_off_mm"], sc["front_prop_tip_mm"], sc["door_w_mm"]
    hx, hy = -s, sc["hold_xyz_mm"][1]
    ax.add_patch(Rectangle((0, -330), 400, 660, color="#dee2e6"))                         # cabinet
    ax.text(200, -300, "locker\n(660 wide)", ha="center", fontsize=8)
    yc = sc["target"]["yc_mm"]
    ax.plot([0, -door], [yc + 150, yc + 150], color="#f59f00", lw=5)                       # open door
    ax.text(-door / 2, yc + 175, "open door 300", ha="center", fontsize=8, color="#e67700")
    RM = 275 if kind == "quad" else 600; ANG = [45 + 90 * k for k in range(4)] if kind == "quad" else [22.5 + 45 * k for k in range(8)]
    for a in ANG:
        x, y = hx + RM * math.cos(math.radians(a)), hy + RM * math.sin(math.radians(a))
        ax.plot([hx, x], [hy, y], color="0.15", lw=2)
        ax.add_patch(Circle((x, y), 127, fill=False, ec=C[kind], lw=1.2))
    ax.add_patch(Circle((hx, hy), 60, color="#ffd43b", zorder=3))
    ax.plot([hx, hx + sc["reach_needed_mm"]], [hy - 45, hy - 45], color="#c92a2a", lw=1.5, ls="--")
    ax.text(hx + tip + 25, hy - 120, "rod would need" + chr(10) + f"{sc['reach_needed_mm']:.0f} mm (ordered: 900)", fontsize=8, color="#c92a2a")
    ax.annotate("", xy=(-door, yc + 230), xytext=(hx + tip, yc + 230), arrowprops=dict(arrowstyle="<->", color="k", lw=0.8))
    ax.text((hx + tip - door) / 2, yc + 255, "150 clear", ha="center", fontsize=8)
    yd = hy - RM - 127 - 90
    ax.annotate("", xy=(0, yd), xytext=(hx, yd), arrowprops=dict(arrowstyle="<->", color="k", lw=0.8))
    ax.plot([hx, hx], [yd - 20, hy], color="0.6", lw=0.6, ls=":"); ax.plot([0, 0], [yd - 20, -330], color="0.6", lw=0.6, ls=":")
    ax.text(hx / 2, yd - 60, f"stand-off {s:.0f} mm (centre to locker face)", ha="center", fontsize=8)
    ax.set_aspect("equal"); ax.set_xlim(hx - RM - 200, 450); ax.set_ylim(hy - RM - 260, hy + RM + 180); ax.axis("off")
    ax.set_title(f"{kind}: seen from above at the hold point", color=C[kind])
fig.tight_layout(); fig.savefig("fig_hold_plan.png"); plt.close(fig)
print("figs ok", {k: round(sum(v.values())) for k, v in (("quad", Gq), ("octo", Go))})
