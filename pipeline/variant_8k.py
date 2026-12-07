"""The quad drawn for the CNHL 8000 mAh pack (lighter build): mission energy straight from its CAD mass, compared with the
quad drawn for the Gens Ace 5200 and with what the setups study predicted for this setup.
Reads the CAD outputs, setups_results.json, wind_results_8k.json, fea_gear_results.json, fea_light_results.json.
Writes variant_8k_results.json and variant_8k_trip.png.  Run: python variant_8k.py"""
import json, csv, collections
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import setups as S

def verdict(r):
    blockers = [k for k in ("thrust", "light", "current", "fit") if r.get(k) == "FAIL"]
    return "FAIL" if (blockers or r["energy"] == "FAIL") else ("MARGINAL" if "MARGINAL" in (r["energy"], r["thrust"]) else "PASS")

bat8 = next(b for b in S.BATTERIES if b["id"] == "LiPo 8000"); bat5 = next(b for b in S.BATTERIES if b["id"] == "LiPo 5200")
out = {"battery": bat8}
cad = {}
for kind, bat in (("quad", bat5), ("quad8k", bat8)):
    summ = json.load(open(f"meituan_drop_{kind}_final_summary.json")); sc = json.load(open(f"meituan_drop_{kind}_final_scene.json"))
    m = summ["total_g"] / 1000
    m_in = m + 0.414 - bat["mass"]                     # evaluate() swaps the 5200 for the pack given; the CAD already holds it
    rows = [S.evaluate(kind, 4, m_in, (0.0, 0.0), bat, "as designed", mi, p, sc["reach_needed_mm"]) for mi in S.MISSIONS for p in S.PROPS]
    for r in rows:
        r["fit"] = "PASS"; r["verdict"] = verdict(r)
        r["hover_min_bag"] = 0.8 * bat["Wh"] / r["P_hover_bag_W"] * 60
    cad[kind] = dict(total_g=summ["total_g"], cg_mm=summ["cg_mm"], rows=rows)
out["cad"] = cad

# what the setups study predicted for this setup (quad as designed - lighter-build savings + 8000 pack)
st = json.load(open("setups_results.json"))
pred = [r for r in st["quad"]["rows"] if r["battery"] == "LiPo 8000" and r["weight"] == "lighter build"]
out["setups_prediction"] = dict(empty_g=pred[0]["empty_g"], rows=pred)

# mass ledger quad -> quad8k
def ledger(kind):
    d = collections.defaultdict(float)
    for r in csv.DictReader(open(f"meituan_drop_{kind}_final_parts.csv", encoding="utf-8")):
        p, c, m = r["part"], r["category"], float(r["mass_g"])
        if c == "battery": g = "battery pack"
        elif p.startswith(("battery_tray", "battery_rubber", "battery_strap", "tray_")): g = "tray, pad, straps"
        elif "canopy_shell" in p: g = "canopy shell"
        elif c == "fastener": g = "screws, nuts, inserts"
        elif c == "printed": g = "other prints"
        elif c == "wiring": g = "wiring and plugs"
        else: g = "everything else"
        d[g] += m
    return d
L5, L8 = ledger("quad"), ledger("quad8k")
out["ledger_g"] = {g: dict(quad=round(L5[g], 1), quad8k=round(L8[g], 1), change=round(L8[g] - L5[g], 1)) for g in L5}

wind = json.load(open("wind_results_8k.json"))
out["wind"] = dict(areas={k: v["area_m2"] for k, v in wind["areas_inertia"].items()}, mass_kg={k: v["mass_kg"] for k, v in wind["areas_inertia"].items()},
                   Iyy={k: v["Iyy_kgm2"] for k, v in wind["areas_inertia"].items()}, gust_to_door={k: v["gust_that_reaches_door_ms"] for k, v in wind["sweep"].items()},
                   gust={k: v for k, v in wind["gust"].items()})
g = json.load(open("fea_gear_results.json"))
if "quad8k|v2" in g:
    out["landing"] = {k: {c: dict(F_N=v["F_N"], SF_socket=v["SF_socket"], SF_tube=v["SF_tube"]) for c, v in g[k]["cases"].items() if c.startswith("slide")} for k in ("quad|v2", "quad8k|v2")}
try:
    out["clamp_light"] = json.load(open("fea_light_results.json"))
except FileNotFoundError:
    pass
json.dump(out, open("variant_8k_results.json", "w"), indent=1, default=float)

for kind in ("quad", "quad8k"):
    print(kind, cad[kind]["total_g"], "g")
    for r in cad[kind]["rows"]:
        print(f"   {r['mission']:13s} {r['props']}: {100 * r['share']:5.1f}%  +{r['retries']} tries  T/W {r['tw_eff']:.2f}  I_hover {r['I_hover_A']:.1f} A  {r['verdict']}")
print("predicted", round(pred[0]["empty_g"]), "g:", [(r["mission"], r["props"], round(100 * r["share"], 1)) for r in pred])
print(json.dumps(out["ledger_g"], indent=0))

# ------------------------------------------------------------------ figure: one trip, both quads, 4 ways of flying it (10-inch props)
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 150})
MIS = [("Sheet", "Sheet mission\n2 m/s, 90 s + 45 s hovers"), ("3 m/s", "3 m/s in the\nopen stretches"), ("short hovers", "door opened\non arrival"), ("both", "3 m/s and\ndoor open")]
COL = {"quad": "#9aa5b1", "quad8k": "#2a6fdb"}
LAB = {"quad": f"quad + Gens Ace 5200, as designed ({cad['quad']['total_g']:,.0f} g)", "quad8k": f"quad + CNHL 8000, lighter build ({cad['quad8k']['total_g']:,.0f} g)"}
fig, ax = plt.subplots(figsize=(9.2, 4.4))
w = 0.36
for j, (mid, ml) in enumerate(MIS):
    for k, (kind, off) in enumerate((("quad", -w / 2 - 0.01), ("quad8k", w / 2 + 0.01))):
        r = next(x for x in cad[kind]["rows"] if x["mission"] == mid and x["props"] == "10 in")
        v = 100 * r["share"]
        ax.bar(j + off, v, width=w, color=COL[kind], label=LAB[kind] if j == 0 else None)
        tag = f"{v:.0f}%" + (f"\n+{r['retries']} tr{'y' if r['retries'] == 1 else 'ies'}" if r["share"] <= 0.85 else "")
        ax.text(j + off, v + 1.5, tag, ha="center", va="bottom", fontsize=8.5, color="#212529")
ax.axhline(70, color="#2f9e44", lw=1.2, ls="--"); ax.text(3.62, 71, "70%: works", color="#2b8a3e", fontsize=8.5, ha="right", va="bottom")
ax.axhline(85, color="#e8590c", lw=1.0, ls=":"); ax.text(3.62, 86, "85%: marginal above this", color="#d9480f", fontsize=8.5, ha="right", va="bottom")
ax.set_xticks(range(4), [m[1] for m in MIS], fontsize=9)
ax.set_ylabel("share of usable battery for one trip (%)"); ax.set_ylim(0, 112)
ax.set_title("One dorm-locker-dorm trip with the bag on the way back (10-inch props)", fontsize=11, loc="left")
ax.legend(frameon=False, fontsize=8.5, loc="upper right", bbox_to_anchor=(1.0, 1.0))
fig.tight_layout(); fig.savefig("variant_8k_trip.png"); plt.close(fig)
print("ok")
