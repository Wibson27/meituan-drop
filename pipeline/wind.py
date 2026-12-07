"""Meituan-Drop wind study, octo vs quad.

1  Projected areas from the CAD meshes (orthographic silhouettes, pixel count at a known scale).
2  Steady wind: drag, tilt, thrust and power vs wind speed (momentum theory with Glauert inflow).
3  Gust at the locker: planar (x, z, pitch) flight simulation with motor lag, saturation, a cascaded
   position -> velocity -> angle -> rate controller and a delayed position measurement.
   (a) 1-cos discrete gusts pushing the drone toward the open door, (b) Dryden turbulence Monte Carlo.
Outputs: wind_*.png figures and wind_results.json.  Run: python wind.py
"""
import json, math, csv, os
import numpy as np
import pyvista as pv
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from md_render import load

pv.OFF_SCREEN = True
G0, RHO = 9.80665, 1.20
T_MAX = 1.65 * G0                     # N per motor
FOM, ETA = 0.62, 0.80                 # same as the 'Mass and power' tab
PROP_D = 0.254
A_DISC = math.pi * (PROP_D / 2) ** 2
BAG = dict(m=0.80, A=0.30 * 0.25, Cd=1.05)     # assumed take-out bag 300 x 200 x 250 mm, frontal 300 x 250
CD_BODY = 1.1                          # bluff assembly of tubes, plates and canopy
K_ROTOR = 0.03                         # rotor drag per newton of thrust per m/s of airspeed (s/m); band 0.02-0.04
CLEAR = 0.150                          # m, prop tip to open door edge at the hold point

C = {"quad": "#2a6fdb", "octo": "#d9480f", "quad8k": "#7048e8"}
KINDS = tuple(os.environ.get("WIND_KINDS", "quad,octo").split(","))
SUF = os.environ.get("WIND_SUFFIX", "")
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.alpha": 0.3, "figure.dpi": 150})

# ------------------------------------------------------------------ 1  projected areas
def silhouette_area(prefix, view, include_props=False, px=900):
    base, J = load(prefix)
    pl = pv.Plotter(off_screen=True, window_size=(px, px)); pl.set_background("white")
    for it in J["instances"]:
        if not include_props and it["group"].startswith("propulsion/prop"):
            continue
        m = base.get(it["key"])
        if m is None:
            continue
        pl.add_mesh(m.transform(np.array(it["M"]), inplace=False), color="black", lighting=False)
    pl.enable_parallel_projection()
    half = 800.0
    d = {"front": (1, 0, 0), "side": (0, 1, 0), "top": (0, 0, 1)}[view]
    pl.camera.focal_point = (0, 0, -60); pl.camera.position = tuple(np.array((0, 0, -60)) + 5000 * np.array(d))
    pl.camera.up = (0, 0, 1) if view != "top" else (1, 0, 0)
    pl.camera.parallel_scale = half
    img = pl.screenshot(return_img=True); pl.close()
    dark = (img[..., :3].mean(axis=2) < 128).sum()
    mm_per_px = 2 * half / px
    return dark * mm_per_px ** 2 * 1e-6          # m^2

def inertia(kind):
    rows = list(csv.DictReader(open(f"meituan_drop_{kind}_final_parts.csv", encoding="utf-8")))
    m = np.array([float(r["mass_g"]) for r in rows]) * 1e-3
    xyz = np.array([[float(r["x"]), float(r["y"]), float(r["z"])] for r in rows]) * 1e-3
    cg = (m[:, None] * xyz).sum(0) / m.sum()
    d = xyz - cg
    Iyy = float((m * (d[:, 0] ** 2 + d[:, 2] ** 2)).sum())
    for r, mi in zip(rows, m):            # own inertia of the long and flat parts
        if "tube_CF20x18" in r["part"]:
            Iyy += mi * (0.55 if kind == "octo" else 0.24) ** 2 / 12 * 0.5
        if "plate_CF2mm" in r["part"]:
            Iyy += mi * 0.125 ** 2 / 4
    return m.sum(), Iyy, cg

AF = {"quad": dict(N=4, RM=0.275, ANG=[45 + 90 * k for k in range(4)]), "octo": dict(N=8, RM=0.600, ANG=[22.5 + 45 * k for k in range(8)])}
AF["quad8k"] = AF["quad"]
res = {}
for kind in KINDS:
    pre = f"meituan_drop_{kind}_final"
    A = {v: silhouette_area(pre, v) for v in ("front", "side", "top")}
    A["front_with_props"] = silhouette_area(pre, "front", True)
    mass, Iyy, cg = inertia(kind)
    res[kind] = dict(area_m2=A, mass_kg=mass, Iyy_kgm2=Iyy, cg_m=cg.tolist())
    print(kind, {k: round(v, 4) for k, v in A.items()}, round(mass, 3), "kg", round(Iyy, 4), "kg m2")

# ------------------------------------------------------------------ 2  steady wind
def steady(kind, V, with_bag):
    p = res[kind]; N = AF[kind]["N"]
    m = p["mass_kg"] + (BAG["m"] if with_bag else 0.0)
    W = m * G0
    A_b = p["area_m2"]["front"] + (BAG["A"] if with_bag else 0.0)
    Cd_A = CD_BODY * p["area_m2"]["front"] + (BAG["Cd"] * BAG["A"] if with_bag else 0.0)
    T = W
    for _ in range(60):                    # thrust and drag depend on each other through rotor drag
        D = 0.5 * RHO * V * V * Cd_A + K_ROTOR * T * V
        T = math.hypot(W, D)
    th = math.atan2(D, W)
    Tr = T / N
    vh = math.sqrt(Tr / (2 * RHO * A_DISC))
    vi = vh
    for _ in range(200):                   # Glauert inflow for a disc tilted forward by th
        vi_new = vh * vh / math.sqrt((V * math.cos(th)) ** 2 + (V * math.sin(th) + vi) ** 2 + 1e-12)
        vi = 0.5 * vi + 0.5 * vi_new
    Pi = T * (vi + V * math.sin(th))
    Pi_hover = N * (W / N) ** 1.5 / math.sqrt(2 * RHO * A_DISC)
    P0 = Pi_hover * (1 / FOM - 1)          # profile power, fixed so V = 0 gives the sheet's hover power
    P = (Pi + P0) / ETA
    return dict(V=V, drag_N=D, tilt_deg=math.degrees(th), thrust_frac=T / (N * T_MAX), P_W=P)

Vs = np.linspace(0, 12, 49)
steady_tab = {}
fig, ax = plt.subplots(1, 3, figsize=(13, 3.8))
for kind in KINDS:
    for bag, ls in ((False, "--"), (True, "-")):
        rows = [steady(kind, v, bag) for v in Vs]
        steady_tab[f"{kind}|{'bag' if bag else 'empty'}"] = rows
        lab = f"{kind}, {'with bag' if bag else 'empty'}"
        ax[0].plot(Vs, [r["tilt_deg"] for r in rows], ls, color=C[kind], label=lab)
        ax[1].plot(Vs, [100 * r["thrust_frac"] for r in rows], ls, color=C[kind], label=lab)
        ax[2].plot(Vs, [r["P_W"] for r in rows], ls, color=C[kind], label=lab)
ax[0].set(title="Lean angle needed to hold position", xlabel="wind speed (m/s)", ylabel="tilt (deg)")
ax[1].axhline(80, color="0.4", lw=0.8); ax[1].text(0.2, 81.5, "80%: keep 20% for steering", fontsize=8, color="0.3")
ax[1].set(title="Thrust used, % of all motors at full", xlabel="wind speed (m/s)", ylabel="% of max thrust")
ax[2].set(title="Electrical power to hold position", xlabel="wind speed (m/s)", ylabel="power (W)")
ax[0].legend(fontsize=8, frameon=False)
fig.tight_layout(); fig.savefig("wind_steady" + SUF + ".png"); plt.close(fig)

# ------------------------------------------------------------------ 3  gust simulation at the locker
def motor_x(kind):
    a = AF[kind]
    return np.array([a["RM"] * math.cos(math.radians(g)) for g in a["ANG"]])

TUNES = {'default': dict(Kr=20.0, Kri=10.0, Ka=6.0, Kv=2.2, Kvi=1.0, Kp=1.0, delay=0.040),
         'tight': dict(Kr=26.0, Kri=13.0, Ka=8.0, Kv=4.0, Kvi=2.0, Kp=2.0, delay=0.020)}

def simulate(kind, wind_fn, Tend=8.0, dt=1 / 1000, delay=None, seed=None, with_bag=False, tune='default'):
    p = res[kind]; N = AF[kind]["N"]; xm = motor_x(kind)
    m = p["mass_kg"] + (BAG["m"] if with_bag else 0); Iyy = p["Iyy_kgm2"]
    Cd_A = CD_BODY * p["area_m2"]["front"]
    tau = 0.050                                    # motor + 10-inch prop spin-up time constant
    # cascaded gains (same tune for both: what a careful PX4/ArduPilot tune reaches with 10-inch props)
    g_ = TUNES[tune]; Kr, Kri, Ka, Kv, Kvi, Kp = g_['Kr'], g_['Kri'], g_['Ka'], g_['Kv'], g_['Kvi'], g_['Kp']
    delay = g_['delay'] if delay is None else delay
    Kz, Kzv = 1.5, 3.0
    x = vx = z = vz = th = q = 0.0
    Ti = np.full(N, m * G0 / N)
    ivx = iq = 0.0
    nd = int(delay / dt); hist = [(0.0, 0.0)] * (nd + 1)
    rng = np.random.default_rng(seed)
    out = []
    for k in range(int(Tend / dt)):
        t = k * dt
        u = wind_fn(t)                               # wind toward +x (toward the locker), m/s
        hist.append((x, vx)); xm_meas, vx_meas = hist[-nd - 1]
        hist.pop(0)
        # position -> velocity -> acceleration -> tilt
        v_sp = np.clip(Kp * (0.0 - xm_meas), -1.5, 1.5)
        ev = v_sp - vx_meas; ivx += ev * dt; ivx = np.clip(ivx, -3, 3)
        a_sp = np.clip(Kv * ev + Kvi * ivx, -G0 * math.tan(math.radians(30)), G0 * math.tan(math.radians(30)))
        th_sp = math.atan2(a_sp, G0)
        q_sp = Ka * (th_sp - th)
        eq = q_sp - q; iq += eq * dt
        alpha = Kr * eq + Kri * iq
        M_cmd = Iyy * alpha                          # N m, nose-down positive
        Tz = m * (G0 + Kz * (0 - z) + Kzv * (0 - vz)) / max(0.5, math.cos(th))
        Tcmd = Tz / N - M_cmd * xm / np.sum(xm ** 2)
        Tcmd = np.clip(Tcmd, 0.05 * T_MAX, T_MAX)
        Ti += (Tcmd - Ti) * dt / tau
        T = Ti.sum()
        ur = u - vx                                   # air speed seen by the drone (along +x)
        D = 0.5 * RHO * Cd_A * ur * abs(ur) + K_ROTOR * T * ur
        ax_ = (T * math.sin(th) + D) / m
        az_ = (T * math.cos(th) - m * G0) / m
        qd = -np.sum(Ti * xm) / Iyy
        vx += ax_ * dt; x += vx * dt; vz += az_ * dt; z += vz * dt; q += qd * dt; th += q * dt
        if k % 10 == 0:
            out.append((t, u, x, z, math.degrees(th), T / (N * T_MAX), float(Tcmd.max() >= T_MAX - 1e-9)))
    return np.array(out)

def one_minus_cos(U, t0=1.0, rise=1.0):
    def f(t):
        if t < t0 or t > t0 + 2 * rise:
            return 0.0
        return 0.5 * U * (1 - math.cos(math.pi * (t - t0) / rise))
    return f

gust = {}
fig, axs = plt.subplots(1, 2, figsize=(12, 3.8), sharey=True)
for i, kind in enumerate(KINDS):
    for U, lw in ((3, 1.0), (5, 1.6), (7, 2.2)):
        r = simulate(kind, one_minus_cos(U))
        gust[f"{kind}|{U}"] = dict(max_toward_door_m=float(r[:, 2].max()), max_tilt_deg=float(np.abs(r[:, 4]).max()),
                                   max_thrust_frac=float(r[:, 5].max()), saturated_s=float(r[:, 6].sum() * 0.01))
        axs[i].plot(r[:, 0], 1000 * r[:, 2], color=C[kind], lw=lw, label=f"{U} m/s gust")
    axs[i].axhline(1000 * CLEAR, color="#c92a2a", lw=1.0, ls="--")
    axs[i].text(0.1, 1000 * CLEAR + 6, "prop tip reaches the open door (150 mm)", color="#c92a2a", fontsize=8)
    axs[i].set(title=f"{kind}: drift toward the door in a gust", xlabel="time (s)", ylabel="drift toward door (mm)" if i == 0 else None)
    axs[i].legend(fontsize=8, frameon=False, loc="upper right")
fig.tight_layout(); fig.savefig("wind_gust" + SUF + ".png"); plt.close(fig)

# gust amplitude sweep, default and tight tune
Us = np.arange(1, 10.5, 0.5)
sweep = {}
fig, ax = plt.subplots(figsize=(6.8, 3.9))
for kind in KINDS:
    for tune, ls in (("default", "-"), ("tight", "--")):
        mx = [simulate(kind, one_minus_cos(U), tune=tune)[:, 2].max() * 1000 for U in Us]
        crit = next((float(u) for u, d in zip(Us, mx) if d > 1000 * CLEAR), None)
        sweep[f"{kind}|{tune}"] = dict(U=Us.tolist(), drift_mm=mx, gust_that_reaches_door_ms=crit)
        ax.plot(Us, mx, ls, marker="o", ms=2.5, color=C[kind], label=f"{kind}, {'gentle tune (ArduPilot-like defaults)' if tune == 'default' else 'tight tune + 20 ms position data'}")
ax.axhline(1000 * CLEAR, color="#c92a2a", lw=1, ls="--"); ax.text(1.0, 1000 * CLEAR + 8, "150 mm clearance used up", color="#c92a2a", fontsize=8)
ax.set(title="Largest drift toward the door vs gust strength", xlabel="gust peak (m/s), rising over 1 s", ylabel="max drift (mm)")
ax.legend(frameon=False, fontsize=7.5); fig.tight_layout(); fig.savefig("wind_gust_sweep" + SUF + ".png"); plt.close(fig)

# Dryden turbulence Monte Carlo: mean wind toward the locker + random gusts
def dryden(Umean, sigma, Lu=8.0, Tend=60.0, dt=1 / 1000, seed=0):
    rng = np.random.default_rng(seed)
    V = max(Umean, 1.0)
    a = V / Lu
    n = int(Tend / dt) + 2
    w = rng.standard_normal(n)
    u = np.zeros(n)
    for k in range(1, n):                       # first-order Dryden longitudinal filter
        u[k] = u[k - 1] * (1 - a * dt) + sigma * math.sqrt(2 * a * dt) * w[k]
    return lambda t: Umean + u[min(int(t / dt), n - 1)]

mc = {}
fig, ax = plt.subplots(figsize=(6.5, 3.8))
for kind in KINDS:
    for (Um, sg) in ((2.0, 0.8), (4.0, 1.5), (6.0, 2.0)):
        peaks = []
        for sd in range(12):
            r = simulate(kind, dryden(Um, sg, seed=sd), Tend=40.0)
            peaks.append(float(r[200:, 2].max()))      # skip the first 2 s settling
        mc[f"{kind}|{Um}|{sg}"] = dict(mean_m=Um, sigma=sg, peak_drift_mm=[1000 * p for p in peaks],
                                       p_exceed=float(np.mean(np.array(peaks) > CLEAR)), median_mm=1000 * float(np.median(peaks)))
    xs = [2, 4, 6]
    ax.plot(xs, [mc[f"{kind}|{u}|{s}"]["median_mm"] for u, s in ((2.0, 0.8), (4.0, 1.5), (6.0, 2.0))], "o-", color=C[kind], label=f"{kind}, median of 12 x 40 s runs")
    ax.fill_between(xs, [min(mc[f"{kind}|{u}|{s}"]["peak_drift_mm"]) for u, s in ((2.0, 0.8), (4.0, 1.5), (6.0, 2.0))],
                    [max(mc[f"{kind}|{u}|{s}"]["peak_drift_mm"]) for u, s in ((2.0, 0.8), (4.0, 1.5), (6.0, 2.0))], color=C[kind], alpha=0.15)
ax.axhline(1000 * CLEAR, color="#c92a2a", lw=1, ls="--")
ax.set(title="Gusty wind at the locker (Dryden turbulence)", xlabel="mean wind toward the locker (m/s); gust sigma 0.8 / 1.5 / 2.0", ylabel="worst drift in 40 s (mm)")
ax.legend(frameon=False, fontsize=8); fig.tight_layout(); fig.savefig("wind_turbulence" + SUF + ".png"); plt.close(fig)

json.dump({"areas_inertia": res, "steady": {k: [{a: round(b, 3) for a, b in r.items()} for r in v[::4]] for k, v in steady_tab.items()},
           "gust": gust, "sweep": sweep, "turbulence": mc,
           "assumptions": dict(Cd_body=CD_BODY, k_rotor=K_ROTOR, bag=BAG, FoM=FOM, eta=ETA, motor_tau_s=0.05, meas_delay_s=0.04, clearance_m=CLEAR)},
          open("wind_results" + SUF + ".json", "w"), indent=1, default=float)
print({k: v["gust_that_reaches_door_ms"] for k, v in sweep.items()})
print({k: (round(v["max_toward_door_m"], 3), round(v["max_tilt_deg"], 1)) for k, v in gust.items()})
for k, v in steady_tab.items():
    print(k, [(r["V"], round(r["tilt_deg"], 1), round(100 * r["thrust_frac"]), round(r["P_W"])) for r in v[::8]])
for k, v in mc.items():
    print(k, round(v["median_mm"]), v["p_exceed"])
