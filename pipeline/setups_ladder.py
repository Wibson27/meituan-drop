"""Shortest paths to a working setup, coloured by the full verdict (energy, thrust with current limit, light class, fit)."""
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

D = json.load(open("setups_results.json"))
V8 = json.load(open("variant_8k_results.json"))            # the quad drawn for the CNHL 8000 (CAD mass, lighter build)
STATUS = {"PASS": "#2f9e44", "MARGINAL": "#f59f00", "FAIL": "#e03131"}
WORD = {"PASS": "works", "MARGINAL": "marginal", "FAIL": "does not work"}

def row(kind, bat, w, mis, pr="10 in"):
    if bat == "drawn 8000":
        return next(x for x in V8["cad"]["quad8k"]["rows"] if x["mission"] == mis and x["props"] == pr)
    return next(x for x in D[kind]["rows"] if x["battery"] == bat and x["weight"] == w and x["mission"] == mis and x["props"] == pr)

def why(r):
    bits = []
    if r["energy"] != "PASS":
        bits.append(f"energy {100 * r['share']:.0f}%")
    if r["thrust"] != "PASS":
        bits.append(f"thrust-to-weight {r['tw_eff']:.2f}")
    if r["light"] == "FAIL":
        bits.append(f"{r['empty_g'] / 1000:.2f} kg empty (over 4 kg)")
    if r["fit"] == "FAIL":
        bits.append("does not fit")
    if r.get("kind") == "quad8k":
        bits.append("drawn")
    elif r["fit"] == "CAD" and r["verdict"] != "FAIL":
        bits.append("CAD change")
    if r["verdict"] == "PASS":
        bits.append(f"+{r['retries']} spare {'try' if r['retries'] == 1 else 'tries'}")
    return ", ".join(bits)

PATHS = {
    "quad": [("As designed: chosen LiPo, Sheet mission", ("LiPo 5200", "as designed", "Sheet")),
             ("+ 3 m/s on the open stretches", ("LiPo 5200", "as designed", "3 m/s")),
             ("+ door opened as it arrives (short hovers)", ("LiPo 5200", "as designed", "both")),
             ("+ lighter build", ("LiPo 5200", "lighter build", "both")),
             (None, None),
             ("Sheet mission kept: CNHL 8000 + lighter build", ("drawn 8000", "lighter build", "Sheet")),
             ("Sheet mission kept: Li-ion 4S2P + lighter + 11 in", ("Li-ion 4S2P", "lighter build", "Sheet", "11 in"))],
    "octo": [("As designed: chosen LiPo, Sheet mission", ("LiPo 5200", "as designed", "Sheet")),
             ("+ 3 m/s on the open stretches", ("LiPo 5200", "as designed", "3 m/s")),
             ("+ door opened as it arrives (short hovers)", ("LiPo 5200", "as designed", "both")),
             ("+ lighter build", ("LiPo 5200", "lighter build", "both")),
             ("+ 11-inch props", ("LiPo 5200", "lighter build", "both", "11 in")),
             (None, None),
             ("CNHL 8000 + 3 m/s (canopy +12 mm)", ("LiPo 8000", "as designed", "3 m/s")),
             ("Sheet mission kept: 2 x LiPo 5200 + lighter build", ("2x LiPo 5200", "lighter build", "Sheet")),
             ("Sheet mission kept: Li-ion 4S3P + lighter build", ("Li-ion 4S3P", "lighter build", "Sheet")),
             ("Li-ion 4S2P + lighter (current too low)", ("Li-ion 4S2P", "lighter build", "Sheet"))],
}
fig, axs = plt.subplots(2, 1, figsize=(12, 9.8), gridspec_kw={"height_ratios": [7, 10]})
for ax, kind in zip(axs, ("quad", "octo")):
    labels, y = [], 0
    for lab, args in PATHS[kind]:
        if lab is None:
            y += 0.5; continue
        r = row(kind, *args)
        v = 100 * r["share"]
        ax.barh(y, v, color=STATUS[r["verdict"]], height=0.66)
        ax.text(v + 1.5, y, f"{v:.0f}%  {WORD[r['verdict']]}: {why(r)}", va="center", fontsize=8.5)
        labels.append((y, lab)); y += 1
    ax.set_yticks([a for a, _ in labels], [b for _, b in labels], fontsize=9); ax.invert_yaxis()
    ax.axvline(70, color="#495057", lw=1, ls="--"); ax.axvline(100, color="#c92a2a", lw=1)
    ax.text(70, -0.75, "70% target", fontsize=8, color="#495057", ha="center"); ax.text(100, -0.75, "battery empty", fontsize=8, color="#c92a2a", ha="center")
    ax.set_xlim(0, 200); ax.set_title(f"{kind}: one trip, share of usable battery, step by step", fontsize=11, loc="left", pad=20)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
axs[1].set_xlabel("share of usable battery (%), bag carried on the way back")
fig.tight_layout(); fig.savefig("setups_ladder.png", dpi=150); plt.close(fig)
print("ok")
