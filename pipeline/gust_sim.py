"""Gust at the locker, for the video: the same planar simulation as wind.py (same model, same tunes), run for one gust
with the default and the tight tune.  Writes gust_sim_<kind>.json.  Run: python gust_sim.py quad8k 3.0"""
import ast, json, math, sys
import numpy as np

kind = sys.argv[1] if len(sys.argv) > 1 else "quad8k"
U = float(sys.argv[2]) if len(sys.argv) > 2 else 3.0
src = open("wind.py", encoding="utf-8").read()
tree = ast.parse(src)
keep = {"G0", "RHO", "T_MAX", "FOM", "ETA", "PROP_D", "A_DISC", "BAG", "CD_BODY", "K_ROTOR", "CLEAR", "TUNES", "AF"}
nodes = []
for n in tree.body:
    names = [x.id for t in getattr(n, "targets", []) for x in ([t] if isinstance(t, ast.Name) else getattr(t, "elts", [])) if isinstance(x, ast.Name)]
    if isinstance(n, ast.Assign) and any(nm in keep for nm in names):
        nodes.append(n)
    elif isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Subscript) and ast.unparse(n.targets[0]).startswith("AF["):
        nodes.append(n)
    elif isinstance(n, ast.FunctionDef) and n.name in ("motor_x", "simulate", "one_minus_cos"):
        nodes.append(n)
ns = {"math": math, "np": np}
exec(compile(ast.Module(body=nodes, type_ignores=[]), "wind.py", "exec"), ns)
W = json.load(open("wind_results_8k.json" if kind == "quad8k" else "wind_results.json"))["areas_inertia"]
ns["res"] = {kind: W[kind]}
out = dict(kind=kind, gust_peak_ms=U, gust_start_s=1.0, gust_rise_s=1.0, clearance_mm=1000 * ns["CLEAR"], runs={})
for tune in ("default", "tight"):
    r = ns["simulate"](kind, ns["one_minus_cos"](U), Tend=8.0, tune=tune)
    out["runs"][tune] = dict(t=r[:, 0].round(3).tolist(), gust_ms=r[:, 1].round(3).tolist(), drift_mm=(1000 * r[:, 2]).round(2).tolist(),
                             dz_mm=(1000 * r[:, 3]).round(2).tolist(), pitch_deg=r[:, 4].round(3).tolist(), thrust_frac=r[:, 5].round(3).tolist(),
                             max_drift_mm=float(1000 * r[:, 2].max()), t_max_s=float(r[np.argmax(r[:, 2]), 0]), max_tilt_deg=float(np.abs(r[:, 4]).max()))
    print(tune, round(out["runs"][tune]["max_drift_mm"]), "mm at", out["runs"][tune]["t_max_s"], "s; tilt", round(out["runs"][tune]["max_tilt_deg"], 1))
json.dump(out, open(f"gust_sim_{kind}.json", "w"))
