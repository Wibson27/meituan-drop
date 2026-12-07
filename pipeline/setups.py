"""Which setups work, for each airframe.

Every combination of battery (6) x build weight (2) x mission profile (4) x prop size (2) is checked against:
  energy     one dorm-locker-dorm trip, bag on the way back: PASS <= 70% of usable, MARGINAL <= 85%, else FAIL
  thrust     thrust-to-weight with the bag: PASS >= 2.0, MARGINAL >= 1.8, else FAIL
  current    the pack's continuous rating must cover 1.84 x the hover current with the bag (enough to make 1.5 x hover thrust)
  light      the Sheet's light-class check: empty mass with battery <= 4,000 g, take-off <= 7,000 g (counselor to confirm the rule)
  fit        the pack box is placed on the tray in the CAD and intersected with every part around it
Writes setups_results.json and the figures setups_matrix.png, setups_ladder.png.  Run: python setups.py
"""
import json, math, csv, itertools
import numpy as np
import cadquery as cq
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import md_build as mb

G0, RHO, FOM, ETA = 9.80665, 1.225, 0.62, 0.80
BAG = 0.800
CD_BODY, K_ROTOR = 1.1, 0.03
T_MAX_KGF = 1.65
I_MOTOR_MAX = 25.2          # A per motor at 1.65 kgf on 4S, 10-inch (momentum estimate, see report)

BATTERIES = [
    dict(id="LiPo 5200", name="Gens Ace 4S 5200 LiPo (chosen)", mass=0.414, Wh=14.8 * 5.2, I_cont=5.2 * 50, V=14.8, dims=(132, 46, 33), chem="LiPo", note="listing"),
    dict(id="LiPo 6500", name="4S LiPo, 6500 mAh class", mass=0.545, Wh=14.8 * 6.5, I_cont=6.5 * 25, V=14.8, dims=(158, 46, 33), chem="LiPo", note="size and mass estimated from the Gens Ace pack"),
    dict(id="LiPo 8000", name="CNHL Racing 8000 mAh 4S 120C hard case (XT90)", mass=0.652, Wh=14.8 * 8.0, I_cont=8.0 * 120, V=14.8, dims=(139, 47, 48), chem="LiPo",
         note="chinahobbyline.com listing: 139 x 47 x 48 mm (+-1-5 mm), 652 g; soft 8000 mAh packs are 735-800 g and 155-170 mm long, too long to lie crosswise"),
    dict(id="2x LiPo 5200", name="Two Gens Ace 5200 in parallel", mass=0.848, Wh=2 * 14.8 * 5.2, I_cont=2 * 5.2 * 50, V=14.8, dims=(132, 92, 33), chem="LiPo", note="two packs side by side + parallel lead (20 g)"),
    dict(id="Li-ion 4S2P", name="4S2P 21700 Li-ion (8 x Molicel P45B)", mass=0.600, Wh=14.4 * 9.0, I_cont=2 * 45, V=14.4, dims=(142, 44, 44), chem="Li-ion", note="cells 70 g, 4.5 Ah, 45 A each (datasheet to verify); 40 g nickel, wire, wrap"),
    dict(id="Li-ion 4S3P", name="4S3P 21700 Li-ion (12 x Molicel P45B)", mass=0.890, Wh=14.4 * 13.5, I_cont=3 * 45, V=14.4, dims=(142, 65, 44), chem="Li-ion", note="as 4S2P, one more cell per group"),
]
MISSIONS = [
    dict(id="Sheet", name="Sheet mission: 2 m/s, 90 s at the locker, 45 s at home", V=2.0, t_locker=90, t_home=45),
    dict(id="3 m/s", name="3 m/s in the open stretches", V=3.0, t_locker=90, t_home=45),
    dict(id="short hovers", name="Door opened as it arrives: 45 s at the locker, 25 s at home", V=2.0, t_locker=45, t_home=25),
    dict(id="both", name="3 m/s and short hovers", V=3.0, t_locker=45, t_home=25),
]
PROPS = [dict(id="10 in", name="Gemfan 1045 (chosen)", r=0.127, mass=0.0157, dreach=0.0),
         dict(id="11 in", name="11 x 4.7 in (option: check the motor's current at 11 in)", r=0.1397, mass=0.0195, dreach=12.7)]
WEIGHTS = ["as designed", "lighter build"]
DIST_ONE_WAY, DETOUR, T_VERT = 300.0, 1.2, 55.0

def light_savings(kind):
    """kg removed by the lighter build (titanium screws and nuts; 2 walls + 15% gyroid on the low-stress prints), measured per part."""
    ti, pr = mb.light_savings(kind)
    return ti / 1000, pr / 1000

def power(m_kg, N, r, V=0.0, area=0.04):
    """Electrical power to hold or fly at airspeed V (Glauert inflow, profile power fixed by the hover figure of merit)."""
    A1 = math.pi * r * r; W = m_kg * G0
    T = W
    for _ in range(50):
        D = 0.5 * RHO * V * V * CD_BODY * area + K_ROTOR * T * V
        T = math.hypot(W, D)
    th = math.atan2(D, W); Tr = T / N
    vh = math.sqrt(Tr / (2 * RHO * A1)); vi = vh
    for _ in range(200):
        vi = 0.5 * vi + 0.5 * vh * vh / math.sqrt((V * math.cos(th)) ** 2 + (V * math.sin(th) + vi) ** 2 + 1e-12)
    Pi = T * (vi + V * math.sin(th))
    Pi_h = N * (W / N) ** 1.5 / math.sqrt(2 * RHO * A1)
    return (Pi + Pi_h * (1 / FOM - 1)) / ETA

areas = {k: v["area_m2"]["front"] for k, v in json.load(open("wind_results.json"))["areas_inertia"].items()}
try:
    areas.update({k: v["area_m2"]["front"] for k, v in json.load(open("wind_results_8k.json"))["areas_inertia"].items() if k not in areas})
except FileNotFoundError:
    pass

def evaluate(kind, N, m_empty_cad, sav, bat, wt, mis, pr, reach0):
    m = m_empty_cad - 0.414 + bat["mass"] + N * (pr["mass"] - 0.0157) - (sum(sav) if wt == "lighter build" else 0.0)
    mb_ = m + BAG
    t_tr = DIST_ONE_WAY * DETOUR / mis["V"]                  # one way
    Pe_h, Pb_h = power(m, N, pr["r"]), power(mb_, N, pr["r"])
    Pe_f, Pb_f = power(m, N, pr["r"], mis["V"], areas[kind]), power(mb_, N, pr["r"], mis["V"], areas[kind])
    E_back = (Pe_h * (T_VERT / 2 + mis["t_locker"]) + Pe_f * t_tr + Pb_h * (T_VERT / 2 + mis["t_home"]) + Pb_f * t_tr) / 3600
    E_both = (Pb_h * (T_VERT + mis["t_locker"] + mis["t_home"]) + Pb_f * 2 * t_tr) / 3600
    usable = 0.8 * bat["Wh"]
    share = E_back / usable
    retry_Wh = Pe_h * 120 / 3600                              # one more locker attempt: back off, re-approach, 90 s hold
    retries = max(0, int((usable - E_back) // retry_Wh)) if usable > E_back else 0
    tw = N * T_MAX_KGF / mb_
    I_hover = Pb_h / bat["V"]; I_need = 1.84 * I_hover; I_full = N * I_MOTOR_MAX * (1.0 if pr["id"] == "10 in" else 1.25)
    v_energy = "PASS" if share <= 0.70 else ("MARGINAL" if share <= 0.85 else "FAIL")
    tw_eff = min(tw, (bat["I_cont"] / I_hover) ** (2.0 / 3.0))     # thrust ~ power^(2/3) ~ current^(2/3) at fixed voltage
    v_tw = "PASS" if tw_eff >= 2.0 else ("MARGINAL" if tw_eff >= 1.8 else "FAIL")
    v_cur = "PASS" if bat["I_cont"] >= I_full else ("LIMIT" if bat["I_cont"] >= I_need else "FAIL")
    v_light = "PASS" if (m * 1000 <= 4000 and mb_ * 1000 <= 7000) else "FAIL"
    return dict(kind=kind, battery=bat["id"], weight=wt, mission=mis["id"], props=pr["id"], empty_g=1000 * m, takeoff_g=1000 * mb_,
                P_hover_bag_W=Pb_h, P_cruise_bag_W=Pb_f, E_back_Wh=E_back, E_both_Wh=E_both, usable_Wh=usable, share=share, share_both=E_both / usable,
                retries=retries, tw=tw, tw_eff=tw_eff, I_hover_A=I_hover, I_need_A=I_need, I_full_A=I_full, I_cont_A=bat["I_cont"], reach_mm=reach0 + pr["dreach"],
                energy=v_energy, thrust=v_tw, current=v_cur, light=v_light)

# ------------------------------------------------------------------ pack fit in the CAD
def fit_check(kind):
    rec = []
    orig = mb.Builder.place
    def place(self, group, name, key, loc, color, **kw):
        rec.append((group, name, key, loc, kw.get("category", "")))
        return orig(self, group, name, key, loc, color, **kw)
    mb.Builder.place = place
    B, af = mb.build(kind)
    mb.Builder.place = orig
    skip = ("battery_", "tray", "xt60_female", "main_lead")
    parts = []
    for (g, name, key, loc, cat) in rec:
        if cat in ("wiring",) or name.startswith(skip) or g == "power/battery":
            continue
        s = B.shapes[key].moved(loc)
        parts.append((name, s, s.BoundingBox()))
    def clashes(dx, dy, h, cx=0.0):
        b = cq.Workplane("XY").box(dx, dy, h, centered=(True, True, False)).edges("|Z").fillet(3).translate((cx, 0, mb.Z_TOP + 4.5)).val()
        bb = b.BoundingBox(); out = []
        for (name, s, sb) in parts:
            if sb.xmax < bb.xmin or bb.xmax < sb.xmin or sb.ymax < bb.ymin or bb.ymax < sb.ymin or sb.zmax < bb.zmin or bb.zmax < sb.zmin:
                continue
            v = b.intersect(s).Volume()
            if v > 0.5:
                out.append((name, round(v, 1)))
        return out
    res = {}
    for bat in BATTERIES:
        L, W, H = bat["dims"]
        layouts = [("crosswise", W, L, H)]
        if bat["id"] == "2x LiPo 5200":
            layouts.append(("stacked crosswise", 46, 132, 66))
        best = None
        for (lay, dx, dy, h) in layouts:
            c = clashes(dx, dy, h)
            # how much height and length are free for this footprint
            lo, hi = 5.0, h
            while hi - lo > 0.5:
                mid = 0.5 * (lo + hi)
                lo, hi = (mid, hi) if not clashes(dx, dy, mid) else (lo, mid)
            free_h = lo
            lo2, hi2 = 60.0, dy
            while hi2 - lo2 > 1.0:
                mid = 0.5 * (lo2 + hi2)
                lo2, hi2 = (mid, hi2) if not clashes(dx, mid, min(h, free_h)) else (lo2, mid)
            entry = dict(layout=lay, box_mm=[dx, dy, h], clashes=c, fits=not c, free_height_mm=round(free_h, 1), free_length_mm=round(lo2, 0),
                         new_tray=(dx > 48.5 or dy > 147))
            if best is None or (entry["fits"] and not best["fits"]):
                best = entry
        res[bat["id"]] = best
    return res

def main():
    global out
    out = {"rules": dict(energy="<= 70% of usable PASS, <= 85% MARGINAL", thrust=">= 2.0 PASS, >= 1.8 MARGINAL", current="continuous >= all motors at full: PASS; >= 1.84 x hover with bag: needs a current limit; else FAIL",
                         light="empty with battery <= 4,000 g and take-off <= 7,000 g (Sheet's light-class line)"),
           "batteries": BATTERIES, "missions": MISSIONS, "props": PROPS}
    for kind, N in (("quad", 4), ("octo", 8)):
        summ = json.load(open(f"meituan_drop_{kind}_final_summary.json")); sc = json.load(open(f"meituan_drop_{kind}_final_scene.json"))
        m0 = summ["total_g"] / 1000; sav = light_savings(kind)
        rows = [evaluate(kind, N, m0, sav, b, w, mi, p, sc["reach_needed_mm"]) for b, w, mi, p in itertools.product(BATTERIES, WEIGHTS, MISSIONS, PROPS)]
        fit = fit_check(kind)
        for r in rows:
            f = fit[r["battery"]]
            r["fit"] = "PASS" if (f["fits"] and not f["new_tray"]) else ("CAD" if f["free_length_mm"] >= f["box_mm"][1] - 1.0 else "FAIL")
        out[kind] = dict(empty_cad_g=1000 * m0, savings_g=dict(titanium_screws=1000 * sav[0], lighter_prints=1000 * sav[1]), rows=rows, fit=fit)
        ok = [r for r in rows if r["energy"] == "PASS" and r["thrust"] != "FAIL" and r["current"] != "FAIL" and r["light"] == "PASS"]
        print(kind, "empty", round(1000 * m0), "g; working setups:", len(ok), "of", len(rows))
        for b in BATTERIES:
            print("  fit", b["id"], fit[b["id"]]["layout"], fit[b["id"]]["fits"], "free h", fit[b["id"]]["free_height_mm"], "free L", fit[b["id"]]["free_length_mm"], fit[b["id"]]["clashes"][:4])
    json.dump(out, open("setups_results.json", "w"), indent=1, default=float)

    # ------------------------------------------------------------------ figure 1: the matrix
    STATUS = {"PASS": "#2f9e44", "MARGINAL": "#f59f00", "FAIL": "#e03131"}
    fig, axs = plt.subplots(1, 2, figsize=(15, 8.2))
    for ax, kind in zip(axs, ("quad", "octo")):
        rows = out[kind]["rows"]
        rlab = [(b["id"], w) for b in BATTERIES for w in WEIGHTS]
        clab = [(p["id"], m["id"]) for p in PROPS for m in MISSIONS]
        for i, (bid, w) in enumerate(rlab):
            for j, (pid, mid) in enumerate(clab):
                r = next(x for x in rows if x["battery"] == bid and x["weight"] == w and x["props"] == pid and x["mission"] == mid)
                blockers = [t for t, k in (("T/W", "thrust"), ("4 kg", "light"), ("amps", "current")) if r[k] == "FAIL"]
                if r["fit"] == "FAIL":
                    blockers.append("fit")
                verdict = "FAIL" if (blockers or r["energy"] == "FAIL") else ("MARGINAL" if "MARGINAL" in (r["energy"], r["thrust"]) else "PASS")
                r["verdict"] = verdict
                ax.add_patch(Rectangle((j, i), 0.96, 0.92, color=STATUS[verdict], alpha=0.85 if verdict != "MARGINAL" else 0.75, lw=0))
                ax.text(j + 0.48, i + 0.38, f"{100 * r['share']:.0f}%", ha="center", va="center", fontsize=8.5, color="white" if verdict != "MARGINAL" else "#212529", fontweight="bold")
                sub = ", ".join(blockers) if blockers else (f"T/W {r['tw_eff']:.2f}" if r["thrust"] == "MARGINAL" else (f"+{r['retries']} tries" if r["energy"] == "PASS" else ""))
                if r["fit"] == "CAD" and not blockers:
                    sub = (sub + " · CAD").strip(" ·")
                ax.text(j + 0.48, i + 0.70, sub, ha="center", va="center", fontsize=6.3, color="white" if verdict != "MARGINAL" else "#212529")
        ax.set_xlim(0, len(clab)); ax.set_ylim(len(rlab), 0)
        ax.set_xticks([j + 0.48 for j in range(len(clab))], [f"{m}" for (p, m) in clab], rotation=35, ha="right", fontsize=8)
        ax.set_yticks([i + 0.46 for i in range(len(rlab))], [f"{b}, {'light' if w == 'lighter build' else 'as drawn'}" for (b, w) in rlab], fontsize=8)
        ax.axvline(4 - 0.02, color="white", lw=4)
        ax.text(2, -0.35, "10-inch props (chosen)", ha="center", fontsize=9); ax.text(6, -0.35, "11-inch props (option)", ha="center", fontsize=9)
        ax.set_title(f"{kind}: one trip, share of usable battery", pad=22, fontsize=11)
        for s in ax.spines.values():
            s.set_visible(False)
        ax.tick_params(length=0)
    from matplotlib.patches import Patch
    fig.legend(handles=[Patch(color=STATUS["PASS"], label="works: 70% or less, every other check passes"), Patch(color=STATUS["MARGINAL"], label="marginal: 70-85% of the battery, or thrust-to-weight 1.8-2.0"),
                        Patch(color=STATUS["FAIL"], label="does not work (energy over 85%, or a named check fails)")], loc="lower center", ncol=3, frameon=False, fontsize=9)
    fig.text(0.5, 0.055, "Small text: '+n tries' = extra locker attempts the leftover energy allows; 'T/W' thrust-to-weight under 1.8; '4 kg' over the light-class line; 'amps' pack cannot supply the hover current margin; 'fit' pack cannot fit even with a new tray; 'CAD' fits after a CAD change (tray, canopy)",
             ha="center", fontsize=7.5, color="#495057", wrap=True)
    fig.tight_layout(rect=(0, 0.08, 1, 1)); fig.savefig("setups_matrix.png", dpi=150); plt.close(fig)
    json.dump(out, open("setups_results.json", "w"), indent=1, default=float)

    # ------------------------------------------------------------------ figure 2: the ladder, step by step from as-designed
    def pick(kind, bat, w, mis, pr="10 in"):
        return next(x for x in out[kind]["rows"] if x["battery"] == bat and x["weight"] == w and x["mission"] == mis and x["props"] == pr)
    ladders = {
        "quad": [("as designed", ("LiPo 5200", "as designed", "Sheet")), ("+ short hovers", ("LiPo 5200", "as designed", "short hovers")),
                 ("+ 3 m/s", ("LiPo 5200", "as designed", "both")), ("+ lighter build", ("LiPo 5200", "lighter build", "both")),
                 ("Li-ion 4S2P instead", ("Li-ion 4S2P", "as designed", "Sheet")), ("Li-ion 4S2P + lighter", ("Li-ion 4S2P", "lighter build", "Sheet"))],
        "octo": [("as designed", ("LiPo 5200", "as designed", "Sheet")), ("+ short hovers", ("LiPo 5200", "as designed", "short hovers")),
                 ("+ 3 m/s", ("LiPo 5200", "as designed", "both")), ("+ lighter build", ("LiPo 5200", "lighter build", "both")),
                 ("Li-ion 4S2P instead", ("Li-ion 4S2P", "as designed", "Sheet")), ("Li-ion 4S2P + lighter", ("Li-ion 4S2P", "lighter build", "Sheet")),
                 ("Li-ion 4S2P + lighter + short hovers", ("Li-ion 4S2P", "lighter build", "short hovers"))],
    }
    fig, axs = plt.subplots(1, 2, figsize=(14, 4.6), sharex=True)
    for ax, kind, col in zip(axs, ("quad", "octo"), ("#2a6fdb", "#d9480f")):
        L = ladders[kind]
        vals = [100 * pick(kind, *args).get("share") for (_, args) in L]
        ax.barh(range(len(L)), vals, color=[STATUS["PASS"] if v <= 70 else (STATUS["MARGINAL"] if v <= 85 else STATUS["FAIL"]) for v in vals], height=0.62)
        for i, v in enumerate(vals):
            ax.text(v + 1.5, i, f"{v:.0f}%", va="center", fontsize=9)
        ax.set_yticks(range(len(L)), [l for (l, _) in L], fontsize=9); ax.invert_yaxis()
        ax.axvline(70, color="#495057", lw=1, ls="--"); ax.axvline(100, color="#c92a2a", lw=1)
        ax.set_title(f"{kind}: what each change buys (one trip, bag on the way back)", fontsize=10)
        ax.set_xlim(0, 135); ax.set_xlabel("share of usable battery (%)")
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    fig.tight_layout(); fig.savefig("setups_ladder.png", dpi=150); plt.close(fig)
    print("done")

if __name__ == "__main__":
    main()
