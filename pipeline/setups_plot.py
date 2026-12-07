"""One readable matrix per drone from setups_results.json (verdicts already computed by setups.py)."""
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Patch

D = json.load(open("setups_results.json"))
STATUS = {"PASS": "#2f9e44", "MARGINAL": "#f59f00", "FAIL": "#e03131"}
BATS = [b["id"] for b in D["batteries"]]
MIS = [m["id"] for m in D["missions"]]
MIS_LABEL = {"Sheet": "Sheet\nmission", "3 m/s": "3 m/s", "short hovers": "door open\non arrival", "both": "3 m/s +\ndoor open"}
for kind in ("quad", "octo"):
    rows = D[kind]["rows"]
    fig, ax = plt.subplots(figsize=(11, 8.4))
    rlab = [(b, w) for b in BATS for w in ("as designed", "lighter build")]
    clab = [(p, m) for p in ("10 in", "11 in") for m in MIS]
    for i, (bid, w) in enumerate(rlab):
        for j, (pid, mid) in enumerate(clab):
            r = next(x for x in rows if x["battery"] == bid and x["weight"] == w and x["props"] == pid and x["mission"] == mid)
            v = r["verdict"]
            blockers = [t for t, k in (("thrust", "thrust"), ("over 4 kg", "light"), ("current", "current")) if r[k] == "FAIL"]
            if r["fit"] == "FAIL":
                blockers.append("no fit")
            if blockers:
                sub = ", ".join(blockers)
            elif r["thrust"] == "MARGINAL":
                sub = f"T/W {r['tw_eff']:.2f}"
            elif v == "PASS":
                sub = f"+{r['retries']} tr{'y' if r['retries'] == 1 else 'ies'}"
            else:
                sub = ""
            if r["fit"] == "CAD" and not blockers:
                sub = (sub + "  CAD").strip()
            ink = "white" if v != "MARGINAL" else "#212529"
            ax.add_patch(Rectangle((j, i), 0.95, 0.9, color=STATUS[v], lw=0))
            ax.text(j + 0.475, i + 0.36, f"{100 * r['share']:.0f}%", ha="center", va="center", fontsize=11, color=ink, fontweight="bold")
            ax.text(j + 0.475, i + 0.70, sub, ha="center", va="center", fontsize=7.4, color=ink)
    ax.set_xlim(0, len(clab)); ax.set_ylim(len(rlab), -0.9)
    ax.set_xticks([j + 0.475 for j in range(len(clab))], [MIS_LABEL[m] for (_, m) in clab], fontsize=8.5)
    ax.xaxis.tick_top()
    ax.set_yticks([i + 0.45 for i in range(len(rlab))], [f"{b}  {'(lighter build)' if w == 'lighter build' else ''}" for (b, w) in rlab], fontsize=9)
    ax.text(2, -0.75, "10-inch props (chosen)", ha="center", fontsize=10, fontweight="bold")
    ax.text(6, -0.75, "11-inch props (option)", ha="center", fontsize=10, fontweight="bold")
    ax.axvline(4 - 0.025, color="white", lw=6)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.tick_params(length=0)
    fig.legend(handles=[Patch(color=STATUS["PASS"], label="works"), Patch(color=STATUS["MARGINAL"], label="marginal (70-85% battery, or thrust-to-weight 1.8-2.0)"),
                        Patch(color=STATUS["FAIL"], label="does not work")], loc="lower center", ncol=3, frameon=False, fontsize=9.5)
    fig.text(0.5, 0.045, "Big number: share of the usable battery for one trip.  Small text: spare locker tries left; T/W = thrust-to-weight with the pack's current limit; "
             "'CAD' = fits after a tray or canopy change; 'no fit', 'over 4 kg', 'thrust' = why it fails.", ha="center", fontsize=8, color="#495057", wrap=True)
    fig.suptitle(f"{kind}: all 96 setups", fontsize=13, fontweight="bold", x=0.02, ha="left")
    fig.tight_layout(rect=(0, 0.07, 1, 0.97)); fig.savefig(f"setups_matrix_{kind}.png", dpi=150); plt.close(fig)
print("ok")
