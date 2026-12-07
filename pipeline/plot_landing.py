import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.alpha": 0.3, "figure.dpi": 150})
out = json.load(open("fea_gear_results.json"))
vels = [0.5, 1.0, 1.5, 2.0, 3.0]
fig, ax = plt.subplots(1, 2, figsize=(12, 4), sharey=True)
for i, kind in enumerate(("quad", "octo")):
    for ver, col, lab in (("v1", "#adb5bd", "socket v1 (18 mm boss, 2 bolts)"), ("v2", "#2a6fdb", "socket v2 (26 mm boss, 4 inserts)")):
        ax[i].plot(vels, [out[f"{kind}|{ver}"]["cases"][f"slide|{v}"]["SF_socket"] for v in vels], "-o", ms=4, color=col, lw=2, label=lab)
    ax[i].plot(vels, [out[f"{kind}|v2"]["cases"][f"slide|{v}"]["SF_tube"] for v in vels], ":", color="#d9480f", lw=2, label="12/10 mm carbon leg")
    ax[i].axhline(1.0, color="#c92a2a", lw=1); ax[i].axhline(1.5, color="0.5", lw=0.8, ls="--")
    ax[i].text(3.0, 1.06, "breaks below 1", color="#c92a2a", fontsize=8, ha="right"); ax[i].text(3.0, 1.56, "target 1.5", color="0.4", fontsize=8, ha="right")
    ax[i].set(title=f"{kind}: landing with the bag, skids sliding outward", xlabel="vertical speed at touchdown (m/s)", ylabel="safety factor" if i == 0 else None, ylim=(0, 6.2))
    ax[i].legend(fontsize=8, frameon=False, loc="upper right")
fig.tight_layout(); fig.savefig("fea_E_landing.png"); plt.close(fig)
print("ok")
