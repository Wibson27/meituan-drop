"""Mission energy for the v2 (final-design) masses, same method as the Sheet's 'Mass and power' tab,
plus the weight and battery options that could close the gap.  Run: python energy.py"""
import json, math, csv
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

G0, RHO, FOM, ETA = 9.80665, 1.225, 0.62, 0.80
A1 = math.pi * 0.127 ** 2
BAG = 0.800
# mission legs from the Sheet: transit 360 s both ways, vertical 55 s, locker hover 90 s, home hover 45 s
OUT_S = 180 + 27.5 + 90          # outbound + locker wait: no bag yet
BACK_S = 180 + 27.5 + 45         # return + home hover: bag on

def P(mass_kg, N, V=0.0, area=0.04):
    """Electrical power to hover (V = 0) or fly at airspeed V: Glauert inflow + drag, same model as setups.py."""
    W = mass_kg * G0; T = W; D = 0.0
    for _ in range(50):
        D = 0.5 * RHO * V * V * 1.1 * area + 0.03 * T * V
        T = math.hypot(W, D)
    th = math.atan2(D, W); vh = math.sqrt(T / N / (2 * RHO * A1)); vi = vh
    for _ in range(200):
        vi = 0.5 * vi + 0.5 * vh * vh / math.sqrt((V * math.cos(th)) ** 2 + (V * math.sin(th) + vi) ** 2 + 1e-12)
    Pi_h = N * (W / N) ** 1.5 / math.sqrt(2 * RHO * A1)
    return (T * (vi + V * math.sin(th)) + Pi_h * (1 / FOM - 1)) / ETA

AREA = {k: v["area_m2"]["front"] for k, v in json.load(open("wind_results.json"))["areas_inertia"].items()}

def parts(kind):
    return list(csv.DictReader(open(f"meituan_drop_{kind}_final_parts.csv", encoding="utf-8")))

def light_savings(kind):
    """Grams removed by the lighter build: titanium screws and nuts, and 2 walls + 15% gyroid on the low-stress prints
    (measured per part from the CAD, md_build.light_savings)."""
    import md_build
    return md_build.light_savings(kind)

LIPO = dict(name="Gens Ace 4S 5200 LiPo (Parts tab)", mass=0.414, Wh=77.0)
LIION = dict(name="4S2P 21700 Li-ion (8 x Molicel P45B, 4.5 Ah)", mass=0.600, Wh=14.4 * 9.0)

res = {}
for kind, N in (("quad", 4), ("octo", 8)):
    empty = json.load(open(f"meituan_drop_{kind}_final_summary.json"))["total_g"] / 1000
    ss, sp = light_savings(kind)
    light = empty - (ss + sp) / 1000
    for opt, m0, bat in (("as designed", empty, LIPO), ("lighter build", light, LIPO),
                         ("Li-ion pack", empty - LIPO["mass"] + LIION["mass"], LIION), ("lighter + Li-ion", light - LIPO["mass"] + LIION["mass"], LIION)):
        pe, pb = P(m0, N), P(m0 + BAG, N)
        pef, pbf = P(m0, N, 2.0, AREA[kind]), P(m0 + BAG, N, 2.0, AREA[kind])
        usable = 0.8 * bat["Wh"]
        e_back = (pe * (27.5 + 90) + pef * 180 + pb * (27.5 + 45) + pbf * 180) / 3600
        e_whole = (pb * (55 + 90 + 45) + pbf * 360) / 3600
        res[f"{kind}|{opt}"] = dict(empty_g=1000 * m0, takeoff_g=1000 * (m0 + BAG), P_empty_W=pe, P_bag_W=pb, usable_Wh=usable,
                                     E_bag_back_Wh=e_back, share_bag_back=e_back / usable, E_bag_whole_Wh=e_whole, share_bag_whole=e_whole / usable,
                                     hover_min_bag=usable / pb * 60, battery=bat["name"])
    res[f"{kind}|savings_g"] = dict(titanium_screws=ss, lighter_prints=sp)
    # heaviest empty mass that keeps the realistic trip under 70 % of the LiPo
    lo, hi = 0.5, 6.0
    for _ in range(60):
        m = 0.5 * (lo + hi)
        e = (P(m, N) * OUT_S + P(m + BAG, N) * BACK_S) / 3600
        lo, hi = (m, hi) if e < 0.7 * 0.8 * LIPO["Wh"] else (lo, m)
    res[f"{kind}|max_empty_for_70pct_g"] = 1000 * lo
json.dump(res, open("energy_results.json", "w"), indent=1)
for k, v in res.items():
    print(k, {a: (round(b, 2) if isinstance(b, float) else b) for a, b in v.items()} if isinstance(v, dict) else round(v))

plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 150})
opts = ["as designed", "lighter build", "Li-ion pack", "lighter + Li-ion"]
fig, ax = plt.subplots(figsize=(9, 4.2))
y = 0; ticks = []; labels = []
for kind, col in (("quad", "#2a6fdb"), ("octo", "#d9480f")):
    for o in opts:
        r = res[f"{kind}|{o}"]
        ax.barh(y, 100 * r["share_bag_whole"], color=col, alpha=0.25, height=0.7)
        ax.barh(y, 100 * r["share_bag_back"], color=col, height=0.7)
        ax.text(100 * r["share_bag_whole"] + 2, y, f"{100 * r['share_bag_back']:.0f}% / {100 * r['share_bag_whole']:.0f}%   ({r['takeoff_g'] / 1000:.2f} kg)",
                va="center", fontsize=7.5)
        ticks.append(y); labels.append(f"{kind}: {o}"); y += 1
    y += 0.6
ax.axvline(70, color="0.35", lw=1, ls="--"); ax.text(69, y - 0.2, "70% target", fontsize=8, color="0.3", ha="right")
ax.axvline(100, color="#c92a2a", lw=1.2); ax.text(101, y - 0.2, "usable energy used up", fontsize=8, color="#c92a2a")
ax.set_yticks(ticks, labels); ax.invert_yaxis(); ax.set_xlim(0, 270); ax.set_ylim(y + 0.3, -0.7)
ax.set_xlabel("share of usable battery used by one trip (%):  dark = bag on the way back only,  light = bag both ways")
ax.set_title("One dorm-locker-dorm trip (550 s, Sheet method): does the battery hold?")
fig.tight_layout(); fig.savefig("energy_share.png"); plt.close(fig)
