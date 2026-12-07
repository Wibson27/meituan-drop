"""Meituan-Drop structural checks.

3D solid FEA (gmsh tetra mesh -> scikit-fem, quadratic P2 elements, linear elastic):
  A  motor plate: motor pulls up through its 4 countersunk screws, plate held by the 4 corner screws
  B  arm clamp (upper + lower half, clamped between the carbon plates): tube root bending reactions
  C  landing-gear socket: leg force from the hard-landing frame model below
Beam models (exact closed form / 1D finite elements, no mesh needed):
  D  arm tube: static tip deflection + natural frequencies vs motor rpm (1P) and blade pass (2P)
  E  landing gear: 3D frame model of legs + skids + braces, drop energy -> peak force, tube stress

Units inside: mm, N, MPa (= N/mm^2), tonne/mm^3 for dynamics.  Run: python fea.py
"""
import json, math, csv
import numpy as np
import cadquery as cq
import gmsh
import skfem as fem
from skfem.models.elasticity import linear_elasticity, lame_parameters
import pyvista as pv
import scipy.sparse.linalg as spla
try:
    import pyamg
except ImportError:
    pyamg = None

def linsolve(A, b):
    """Smoothed-aggregation AMG preconditioned CG (elasticity is symmetric positive definite); direct solve if pyamg is missing."""
    A = A.tocsr()
    if pyamg is None:
        return spla.spsolve(A, b)
    ml = pyamg.smoothed_aggregation_solver(A, B=None, max_coarse=2000)
    x, info = spla.cg(A, b, M=ml.aspreconditioner(), rtol=1e-10, maxiter=3000)
    r = np.linalg.norm(A @ x - b) / np.linalg.norm(b)
    print(f"    CG+AMG: info {info}, relative residual {r:.1e}, n {A.shape[0]}")
    return x
import md_build as mb

pv.OFF_SCREEN = True
G0 = 9.80665

# ------------------------------------------------------------------ materials (sources in the report)
PETG_CF = dict(E=2460.0, E_z=1340.0, nu=0.36, sig_xy=59.0, sig_z=38.0)      # Bambu PETG-CF TDS V2 (ISO 527)
CF_TUBE = dict(E=60000.0, E_hi=70000.0, G=4500.0, G_lo=3000.0, G_hi=8000.0, sig=500.0, rho=1.60e-9)   # 3K roll-wrapped, typical seller tables
T_MAX = 1.65 * G0        # N per motor, X2216 KV880 + 1045 on 4S (Parts tab)
Q_MAX = 0.36e3           # N mm, motor torque at max thrust (momentum estimate, see report)
CT, RHO, D_PROP = 0.115, 1.2, 0.254   # static thrust coefficient for a 10x4.5 prop (UIUC-type data), air density

def rpm_for(thrust_N):
    return 60.0 * math.sqrt(thrust_N / (CT * RHO * D_PROP ** 4))

# ================================================================== 3D solid helpers
def mesh_shape(wp, name, h):
    step = f"fea_{name}.step"
    cq.exporters.export(wp, step)
    gmsh.initialize(); gmsh.option.setNumber("General.Terminal", 0)
    gmsh.model.add(name); gmsh.model.occ.importShapes(step); gmsh.model.occ.synchronize()
    gmsh.option.setNumber("Mesh.MeshSizeMax", h); gmsh.option.setNumber("Mesh.MeshSizeMin", h / 4)
    gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 16)
    gmsh.option.setNumber("Mesh.Algorithm3D", 1)
    gmsh.model.mesh.generate(3)
    tags, xyz, _ = gmsh.model.mesh.getNodes()
    et, _, en = gmsh.model.mesh.getElements(3)
    gmsh.finalize()
    tet = np.array(en[list(et).index(4)], dtype=np.int64).reshape(-1, 4)
    idx = np.full(int(tags.max()) + 1, -1, dtype=np.int64); idx[tags.astype(np.int64)] = np.arange(len(tags))
    t = idx[tet]
    used = np.unique(t); remap = np.full(len(tags), -1); remap[used] = np.arange(len(used))
    p = xyz.reshape(-1, 3)[used]
    return fem.MeshTet(p.T.copy(), remap[t].T.copy())

def solve_elastic(m, mat, fixed, loads):
    """fixed: facet indices clamped in all 3 directions.
    loads: list of (facets, fn) where fn(x) -> traction (3, ...) in N/mm^2 at points x (3, ...)."""
    e = fem.ElementVector(fem.ElementTetP2())
    ib = fem.Basis(m, e, intorder=3)
    lam, mu = lame_parameters(mat["E"], mat["nu"])
    K = fem.asm(linear_elasticity(lam, mu), ib)
    f = np.zeros(ib.N)
    for facets, fn in loads:
        fb = fem.FacetBasis(m, e, facets=facets, intorder=3)
        @fem.LinearForm
        def lf(v, w, fn=fn):
            t = fn(w.x)
            return t[0] * v.value[0] + t[1] * v.value[1] + t[2] * v.value[2]
        f += fem.asm(lf, fb)
    D = ib.get_dofs(fixed).all()
    u = fem.solve(*fem.condense(K, f, D=D), solver=linsolve)
    # von Mises at every quadrature point, kept per element as the max
    ui = ib.interpolate(u)
    g = ui.grad
    eps = 0.5 * (g + np.einsum("ij...->ji...", g))
    tr = eps[0, 0] + eps[1, 1] + eps[2, 2]
    s = 2 * mu * eps
    for i in range(3):
        s[i, i] += lam * tr
    vm = np.sqrt(0.5 * ((s[0, 0] - s[1, 1]) ** 2 + (s[1, 1] - s[2, 2]) ** 2 + (s[2, 2] - s[0, 0]) ** 2) + 3 * (s[0, 1] ** 2 + s[1, 2] ** 2 + s[2, 0] ** 2))
    szz = s[2, 2]
    vm_el = vm.max(axis=1); szz_el = szz.max(axis=1)
    disp = u[ib.nodal_dofs].T[: m.p.shape[1]]          # vertex displacements (N, 3)
    vol = np.abs(np.linalg.det(np.stack([m.p[:, m.t[i]] - m.p[:, m.t[0]] for i in (1, 2, 3)], axis=-1).transpose(1, 0, 2))) / 6
    return dict(u=disp, vm=vm_el, szz=szz_el, vol=vol, ndof=ib.N, nel=m.t.shape[1], F=f)

def area_of(m, facets):
    fb = fem.FacetBasis(m, fem.ElementTetP1(), facets=facets)
    return fem.asm(fem.Functional(lambda w: 1.0 + 0 * w.x[0]), fb)

def stats(r):
    """Peak is at a sharp corner or load patch (a mesh singularity); the 99.5th percentile by volume is the design value."""
    o = np.argsort(r["vm"]); cv = np.cumsum(r["vol"][o]) / r["vol"].sum()
    p995 = float(r["vm"][o][np.searchsorted(cv, 0.995)])
    return dict(vm_peak=float(r["vm"].max()), vm_p995=p995, umax=float(np.linalg.norm(r["u"], axis=1).max()), ndof=int(r["ndof"]), nel=int(r["nel"]))

def plot_case(m, r, title, fname, cam, scale, clim, note):
    grid = pv.UnstructuredGrid({pv.CellType.TETRA: m.t.T}, m.p.T.copy())
    grid.cell_data["von Mises (MPa)"] = r["vm"]
    surf = grid.extract_surface()
    defo = grid.copy(); defo.points = grid.points + scale * r["u"]; defo.point_data["displacement (mm)"] = np.linalg.norm(r["u"], axis=1)
    pl = pv.Plotter(off_screen=True, window_size=(1500, 900), shape=(1, 2), border=False)
    pl.set_background("white")
    for k, (g, lab) in enumerate(((grid, "stress"), (defo, f"deformed x{scale:g}"))):
        pl.subplot(0, k)
        if k == 0:
            pl.add_mesh(g.extract_surface(), scalars="von Mises (MPa)", cmap="turbo", clim=clim, show_edges=False,
                        scalar_bar_args=dict(title="von Mises stress (MPa)", vertical=False, position_x=0.12, position_y=0.04, width=0.76, height=0.07,
                                             title_font_size=16, label_font_size=14, color="black", fmt="%.0f"))
        else:
            pl.add_mesh(surf, color="#bbbbbb", opacity=0.25, style="wireframe")
            pl.add_mesh(defo.extract_surface(), scalars="displacement (mm)", cmap="viridis", show_edges=False,
                        scalar_bar_args=dict(title="displacement (mm)", vertical=False, position_x=0.12, position_y=0.04, width=0.76, height=0.07,
                                             title_font_size=16, label_font_size=14, color="black", fmt="%.3f"))
        pl.add_text(title if k == 0 else lab, font_size=12, color="black", position="upper_left")
        if k == 0:
            pl.add_text(note, font_size=9, color="#333333", position="upper_right")
        pl.camera_position = cam
    pl.screenshot(fname); pl.close()

results = {}

# ================================================================== A  motor plate
af = mb.AIRFRAMES["quad"]; RM = af["RM"]
_, _, mpl = mb.motor_mount(af)
mpl = mpl.translate((-RM, 0, -12))                     # plate local: motor axis at origin, plate z 0..5
mA = mesh_shape(mpl, "motor_plate", 1.2)
holes_m = [(8, 0), (-8, 0), (0, 9.5), (0, -9.5)]       # 16 x 19 mm motor pattern
corners = [(sx * 15, sy * 15) for sx in (-1, 1) for sy in (-1, 1)]
def near(x, pts, r0, r1):
    d = np.min([np.hypot(x[0] - a, x[1] - b) for a, b in pts], axis=0)
    return (d > r0) & (d < r1)
fixA = mA.facets_satisfying(lambda x: (near(x, corners, 1.6, 2.9) & (x[2] > 4.99)) | (near(x, corners, 1.6, 1.8) & (x[2] < 5)), boundaries_only=True)
cone = mA.facets_satisfying(lambda x: near(x, holes_m, 1.55, 3.15) & (x[2] < 1.81) & (x[2] > 0.0), boundaries_only=True)
Acone = area_of(mA, cone)
FA = 2.0 * T_MAX                                      # factor 2 on max thrust (dynamic + safety)
QA = 2.0 * Q_MAX
r_h = 8.8                                             # mean screw radius of the 16/19 pattern
def tA(x):
    rr = np.hypot(x[0], x[1]) + 1e-9
    ft = QA / (4 * r_h) / (Acone / 4)                 # tangential traction from the torque
    return np.stack([-ft * x[1] / rr, ft * x[0] / rr, np.full_like(x[0], FA / Acone)])
rA = solve_elastic(mA, PETG_CF, fixA, [(cone, tA)])
sA = stats(rA); sA.update(load=f"{FA:.1f} N up + {QA / 1e3:.2f} N m torque (2x max)", SF_z=PETG_CF["sig_z"] / sA["vm_p995"])
results["A_motor_plate"] = sA
plot_case(mA, rA, "A  Motor plate: 2 x max thrust + torque", "fea_A_motor_plate.png",
          [(70, -90, 80), (0, 0, 2), (0, 0, 1)], 200, (0, max(5, round(sA["vm_p995"] * 1.4))),
          f"P2 tets: {sA['nel']} elements, {sA['ndof']} DOF\n99.5% stress {sA['vm_p995']:.1f} MPa (peak {sA['vm_peak']:.1f})\nlayer strength 38 MPa -> SF {sA['SF_z']:.1f}")
print("A", sA)

# ================================================================== B  arm clamp (octo: longest lever)
ret = {}
for kind in ("quad", "octo"):
    af = mb.AIRFRAMES[kind]
    x_in = af["ARM_IN"] + 8; x_out = x_in + 46.0
    L = af["RM"] - x_out                                # lever from clamp mouth to the motor
    clamp = mb.arm_clamp_half(af).union(mb.arm_clamp_half(af).mirror("XY")).translate((-x_in, 0, 0))
    mB = mesh_shape(clamp, f"clamp_{kind}", 1.4)
    fixB = mB.facets_satisfying(lambda x: (np.abs(x[2] - 12) < 1e-3) | (np.abs(x[2] + 12) < 1e-3), boundaries_only=True)
    P = 2.0 * T_MAX
    Ro, Ri = P * (1 + L / 46.0), P * L / 46.0           # bearing reactions at the clamp mouth / inner end
    bore = lambda x: np.abs(np.hypot(x[1], x[2]) - 10.15) < 0.25
    outer = mB.facets_satisfying(lambda x: bore(x) & (x[0] > 46 - 8) & (x[2] > 0), boundaries_only=True)
    inner = mB.facets_satisfying(lambda x: bore(x) & (x[0] < 8) & (x[2] < 0), boundaries_only=True)
    # bearing pressure acts on the projected area (8 mm x 20.3 mm): use z-traction over the true curved area
    Ao, Ai = area_of(mB, outer), area_of(mB, inner)
    rB = solve_elastic(mB, PETG_CF, fixB, [(outer, lambda x, a=Ao, R=Ro: np.stack([0 * x[0], 0 * x[0], np.full_like(x[0], R / a)])),
                                           (inner, lambda x, a=Ai, R=Ri: np.stack([0 * x[0], 0 * x[0], np.full_like(x[0], -R / a)]))])
    sB = stats(rB); sB.update(lever_mm=L, mouth_reaction_N=Ro, inner_reaction_N=Ri, SF_z=PETG_CF["sig_z"] / sB["vm_p995"],
                              bearing_MPa=Ro / (8 * 20.3), load=f"2 x max thrust ({P:.1f} N) at {L:.0f} mm")
    results[f"B_arm_clamp_{kind}"] = sB
    plot_case(mB, rB, f"B  Arm clamp, {kind}: tube bending at 2 x max thrust", f"fea_B_clamp_{kind}.png",
              [(110, -120, 90), (23, 0, 0), (0, 0, 1)], 100, (0, max(5, round(sB["vm_p995"] * 1.4))),
              f"lever {L:.0f} mm; mouth reaction {Ro:.0f} N\n99.5% stress {sB['vm_p995']:.1f} MPa (peak {sB['vm_peak']:.1f})\nlayer strength 38 MPa -> SF {sB['SF_z']:.1f}")
    print("B", kind, sB)

# ================================================================== D  arm tube: stiffness + vibration
def arm_beam(kind, E=CF_TUBE["E"]):
    af = mb.AIRFRAMES[kind]; a0 = math.radians(af["ANG"][0])
    x_out = af["ARM_IN"] + 8 + 46.0; RM = af["RM"]
    I = math.pi / 64 * (20 ** 4 - 18 ** 4); A = math.pi / 4 * (20 ** 2 - 18 ** 2)
    # nodes every 5 mm from the clamp mouth to the tube end; saddle region (RM +-20) is stiffened x20
    xs = np.arange(x_out, RM + 14 + 1e-6, 5.0); n = len(xs)
    K = np.zeros((2 * n, 2 * n)); M = np.zeros_like(K)
    for i in range(n - 1):
        l = xs[i + 1] - xs[i]; xm = 0.5 * (xs[i] + xs[i + 1])
        EI = E * I * (20.0 if abs(xm - RM) < 20 else 1.0)
        k = EI / l ** 3 * np.array([[12, 6 * l, -12, 6 * l], [6 * l, 4 * l * l, -6 * l, 2 * l * l], [-12, -6 * l, 12, -6 * l], [6 * l, 2 * l * l, -6 * l, 4 * l * l]])
        mu = CF_TUBE["rho"] * A
        mm = mu * l / 420 * np.array([[156, 22 * l, 54, -13 * l], [22 * l, 4 * l * l, 13 * l, -3 * l * l], [54, 13 * l, 156, -22 * l], [-13 * l, -3 * l * l, -22 * l, 4 * l * l]])
        d = [2 * i, 2 * i + 1, 2 * i + 2, 2 * i + 3]
        K[np.ix_(d, d)] += k; M[np.ix_(d, d)] += mm
    rows = list(csv.DictReader(open(f"meituan_drop_{kind}_final_parts.csv", encoding="utf-8")))
    tip_m = 0.0; Jt = 0.0
    for r in rows:
        if not (r["group"] in ("arms/arm_1", "propulsion/motor_1", "propulsion/prop_1")):
            continue
        if "tube" in r["part"]:
            continue
        x, y, z, m = float(r["x"]), float(r["y"]), float(r["z"]), float(r["mass_g"]) * 1e-6     # tonne
        rad = x * math.cos(a0) + y * math.sin(a0); lat = -x * math.sin(a0) + y * math.cos(a0)
        if rad < x_out:
            continue                                     # carried by the clamp/body
        j = int(np.argmin(np.abs(xs - rad)))
        M[2 * j, 2 * j] += m
        M[2 * j + 1, 2 * j + 1] += m * z * z            # rotary inertia of masses above/below the tube axis
        if rad > RM - 30:
            tip_m += m; Jt += m * (lat * lat + z * z)
    Jt += 0.5 * (15.7e-6 * 254.0 ** 2 / 12)              # spinning prop: average of its two diameter inertias
    free = np.arange(2, 2 * n)                           # clamped at the mouth
    Kf, Mf = K[np.ix_(free, free)], M[np.ix_(free, free)]
    w2 = np.sort(np.real(np.linalg.eigvals(np.linalg.solve(Mf, Kf))))
    f_bend = np.sqrt(np.abs(w2[:3])) / (2 * math.pi)
    # static tip load 2 x max thrust at the motor node
    F = np.zeros(2 * n); jm = int(np.argmin(np.abs(xs - RM))); F[2 * jm] = 2 * T_MAX
    u = np.zeros(2 * n); u[free] = np.linalg.solve(Kf, F[free])
    Lm = RM - x_out
    sig_root = 2 * T_MAX * Lm * 10.0 / I
    # torsion of the free length, motor + prop on top of the tube twist it about the tube axis
    J = 2 * I
    def f_tor(G):
        return math.sqrt(G * J / Lm / Jt) / (2 * math.pi)
    return dict(free_len_mm=Lm, tip_mass_g=tip_m * 1e6, f_bend_Hz=[round(v, 1) for v in f_bend], tip_defl_2x_mm=float(u[2 * jm]),
                root_stress_2x_MPa=sig_root, SF_tube=CF_TUBE["sig"] / sig_root,
                f_torsion_Hz={"G=3GPa": f_tor(3000), "G=4.5GPa": f_tor(4500), "G=8GPa": f_tor(8000)}, J_tip_kgmm2=Jt * 1e3)

mass = {k: json.load(open(f"meituan_drop_{k}_final_summary.json"))["total_g"] for k in ("quad", "octo")}
for kind, N in (("quad", 4), ("octo", 8)):
    d = arm_beam(kind); d70 = arm_beam(kind, CF_TUBE["E_hi"])
    d["f_bend_Hz_E70"] = d70["f_bend_Hz"]
    hover_e = mass[kind] * 1e-3 * G0 / N; hover_b = (mass[kind] + 800) * 1e-3 * G0 / N
    d["rpm_hover_empty"] = rpm_for(hover_e); d["rpm_hover_bag"] = rpm_for(hover_b); d["rpm_max"] = rpm_for(T_MAX)
    d["band_1P_Hz"] = [d["rpm_hover_empty"] / 60 * 0.8, d["rpm_max"] / 60]       # 0.8: throttle dips while manoeuvring
    d["band_2P_Hz"] = [2 * v for v in d["band_1P_Hz"]]
    results[f"D_arm_{kind}"] = d
    print("D", kind, json.dumps(d, default=float)[:400])

# ================================================================== E  landing gear: 3D frame + drop
def frame_k(nodes, elems, fixed, load_nodes, direction):
    """3D Euler-Bernoulli frame. elems: (i, j, E, G, A, Iy, Iz, J). Returns the stiffness matrix, solver and element forces."""
    nn = len(nodes); K = np.zeros((6 * nn, 6 * nn)); T_all = []
    for (i, j, E, Gm, A, Iy, Iz, J) in elems:
        p, q = np.array(nodes[i]), np.array(nodes[j]); L = np.linalg.norm(q - p); ex = (q - p) / L
        ref = np.array([0, 0, 1.0]) if abs(ex[2]) < 0.9 else np.array([1.0, 0, 0])
        ey = np.cross(ref, ex); ey /= np.linalg.norm(ey); ez = np.cross(ex, ey)
        R = np.array([ex, ey, ez]); T = np.kron(np.eye(4), R)
        k = np.zeros((12, 12))
        k[0, 0] = k[6, 6] = E * A / L; k[0, 6] = k[6, 0] = -E * A / L
        k[3, 3] = k[9, 9] = Gm * J / L; k[3, 9] = k[9, 3] = -Gm * J / L
        for (a, b, I_, s) in ((1, 5, Iz, 1), (2, 4, Iy, -1)):
            c = E * I_ / L ** 3
            idx = [a, b, a + 6, b + 6]
            kb = c * np.array([[12, 6 * L * s, -12, 6 * L * s], [6 * L * s, 4 * L * L, -6 * L * s, 2 * L * L], [-12, -6 * L * s, 12, -6 * L * s], [6 * L * s, 2 * L * L, -6 * L * s, 4 * L * L]])
            k[np.ix_(idx, idx)] += kb
        kg = T.T @ k @ T
        d = list(range(6 * i, 6 * i + 6)) + list(range(6 * j, 6 * j + 6))
        K[np.ix_(d, d)] += kg; T_all.append((i, j, T, k, L))
    return K, T_all

def gear_model(kind, friction):
    af = mb.AIRFRAMES[kind]; Zb = mb.Z_BOT
    E, Gm = CF_TUBE["E"], CF_TUBE["G"]
    def tube(od, idd):
        return (math.pi / 4 * (od ** 2 - idd ** 2), math.pi / 64 * (od ** 4 - idd ** 4))
    A12, I12 = tube(12, 10); A10, I10 = tube(10, 8)
    nodes, elems, sock, feet = [], [], [], []
    def add(p):
        nodes.append(tuple(p)); return len(nodes) - 1
    skid_nodes = {1: [], -1: []}
    for (sx, sy) in af["SOCKETS"]:
        top = np.array([sx, sy, Zb - 6.0])
        bot = np.array([math.copysign(af["SKID_X"], sx), math.copysign(af["SKID_Y"], sy), Zb - af["GEAR_H"]])
        nt = add(top); sock.append(nt)
        mid = add(top + 0.5 * (bot - top)); nb = add(bot)
        for a, b in ((nt, mid), (mid, nb)):
            elems.append((a, b, E, Gm, A12, I12, I12, 2 * I12))
        skid_nodes[int(math.copysign(1, sy))].append((nb, mid))
    for s in (1, -1):
        (n1, m1), (n2, m2) = skid_nodes[s]
        y = nodes[n1][1]; z = nodes[n1][2]
        e1 = add((af["SKID_L"] / 2, y, z)); e2 = add((-af["SKID_L"] / 2, y, z))
        xs = sorted([(nodes[n1][0], n1), (nodes[n2][0], n2)])
        chain = [e2, xs[0][1], xs[1][1], e1]
        for a, b in zip(chain[:-1], chain[1:]):
            elems.append((a, b, E, Gm, A12, I12, I12, 2 * I12))
        elems.append((m1, m2, E, Gm, A10, I10, I10, 2 * I10))          # brace at mid-height
        feet += chain
    K, T_all = frame_k(nodes, elems, None, None, None)
    nd = len(nodes)
    fixed = []
    for n_ in sock:
        fixed += list(range(6 * n_, 6 * n_ + 6))                      # socket is a rigid clamp on the body
    # ground: every skid node is a contact point; friction=True -> x, y, z held; False -> only z held
    ground = []
    for n_ in feet:
        ground += [6 * n_ + 2] + ([6 * n_, 6 * n_ + 1] if friction else [])
    # Load the body (socket nodes) downward = equivalently push the ground up. Do it by prescribing the
    # body moving down by 1 mm (rigid) with the feet held: reaction sum = vertical stiffness.
    u = np.zeros(6 * nd)
    for n_ in sock:
        u[6 * n_ + 2] = -1.0
    known = sorted(set(fixed + ground)); free = np.setdiff1d(np.arange(6 * nd), known)
    u[free] = np.linalg.solve(K[np.ix_(free, free)], -K[np.ix_(free, known)] @ u[known])
    R = K @ u
    k_vert = -sum(R[6 * n_ + 2] for n_ in sock)                          # N per mm of body travel
    # element end forces for the 1 mm case -> per-mm moment at the socket
    out = []
    for (i, j, T, k, L) in T_all:
        de = np.concatenate([u[6 * i: 6 * i + 6], u[6 * j: 6 * j + 6]])
        fl = k @ (T @ de)
        out.append((i, j, fl))
    sock_force = []
    for n_ in sock:
        for (i, j, fl) in out:
            if i == n_:
                N_ax = -fl[0]; My, Mz = fl[4], fl[5]
                sock_force.append((N_ax, math.hypot(My, Mz), math.hypot(fl[1], fl[2])))
    # worst tube stress per mm of travel
    smax = 0.0
    for (i, j, fl), el in zip(out, elems):
        A_, I_ = el[4], el[5]; c = 6.0 if A_ > 30 else 5.0
        for (N_, My_, Mz_) in ((fl[0], fl[4], fl[5]), (fl[6], fl[10], fl[11])):
            smax = max(smax, abs(N_) / A_ + math.hypot(My_, Mz_) * c / I_)
    return dict(k_N_per_mm=k_vert, socket_per_mm=sock_force[0], tube_stress_per_mm=smax)

landing = {}
for kind in ("quad", "octo"):
    m_kg = (mass[kind] + 800) / 1000.0                     # landing with the bag still on is the worst case
    for fr in (True, False):
        g = gear_model(kind, fr)
        for v in (0.5, 1.0, 2.0, 3.0):
            k = g["k_N_per_mm"] * 1e3                     # N/m
            # energy: 1/2 m v^2 + m g d = 1/2 k d^2
            mg = m_kg * G0
            d = (mg + math.sqrt(mg ** 2 + k * m_kg * v * v)) / k
            F = k * d
            dmm = d * 1e3
            landing[f"{kind}|{'stuck' if fr else 'sliding'}|{v}"] = dict(k_N_mm=g["k_N_per_mm"], travel_mm=dmm, F_total_N=F, g_load=F / mg,
                                                                      leg_axial_N=g["socket_per_mm"][0] * dmm, socket_moment_Nmm=g["socket_per_mm"][1] * dmm,
                                                                      socket_shear_N=g["socket_per_mm"][2] * dmm, tube_stress_MPa=g["tube_stress_per_mm"] * dmm,
                                                                      SF_tube=CF_TUBE["sig"] / max(1e-9, g["tube_stress_per_mm"] * dmm))
results["E_landing"] = landing
for k_, v_ in landing.items():
    print("E", k_, {a: round(b, 2) for a, b in v_.items()})

# ================================================================== C  landing-gear socket with the 2 m/s 'sliding' load
for kind in ("quad", "octo"):
    af = mb.AIRFRAMES[kind]
    sx, sy = af["SOCKETS"][0]
    top = np.array([sx, sy, mb.Z_BOT - 6.0]); bot = np.array([math.copysign(af["SKID_X"], sx), math.copysign(af["SKID_Y"], sy), mb.Z_BOT - af["GEAR_H"]])
    v = (bot - top) / np.linalg.norm(bot - top)
    sock = mb.gear_socket(tuple(v))
    mC = mesh_shape(sock, f"socket_{kind}", 1.2)
    fixC = mC.facets_satisfying(lambda x: np.abs(x[2]) < 1e-3, boundaries_only=True)          # top face bolted to the plate
    Ld = landing[f"{kind}|sliding|2.0"]
    Nax, Mb, Vs = abs(Ld["leg_axial_N"]), abs(Ld["socket_moment_Nmm"]), abs(Ld["socket_shear_N"])
    # leg inside the bore from 6 mm to 30 mm along v: axial push on the bore bottom ring, moment as a linear
    # pressure couple on the bore wall, acting in the vertical plane that contains the leg
    c0 = np.array([0, 0, -6.0])
    def rel(x):
        return x - c0.reshape((3,) + (1,) * (x.ndim - 1))
    def along(x):
        return np.einsum("i...,i->...", rel(x), v)
    def radial(x):
        return np.linalg.norm(np.cross(rel(x), v, axisa=0), axis=-1)
    bore_f = mC.facets_satisfying(lambda x: (np.abs(radial(x) - 6.15) < 0.3) & (along(x) > 6.2), boundaries_only=True)
    bot_f = mC.facets_satisfying(lambda x: (np.abs(along(x) - 6.0) < 0.3) & (radial(x) < 6.1), boundaries_only=True)
    w = np.cross(v, [0, 0, 1.0]); w /= np.linalg.norm(w); b_dir = np.cross(w, v)        # bending plane: vertical plane of the leg
    Ab, Abot = area_of(mC, bore_f), area_of(mC, bot_f)
    Lb, rb = 24.0, 6.15
    def t_bore(x):
        s_ = along(x)                                                    # 6..30 mm along the leg
        side = np.einsum("i...,i->...", rel(x), b_dir)
        q = 6 * Mb / Lb ** 2 * (2 * (s_ - 6) / Lb - 1) + Vs / Lb           # N/mm lateral line load: resultant Vs, couple Mb
        on = ((q > 0) & (side > 0)) | ((q < 0) & (side < 0))
        mag = np.where(on, q / (math.pi * rb), 0.0)
        return np.stack([b_dir[i] * mag for i in range(3)])
    def t_bot(x):
        return np.stack([-v[i] * np.full_like(x[0], abs(Nax) / Abot) for i in range(3)])
    rC = solve_elastic(mC, PETG_CF, fixC, [(bore_f, t_bore), (bot_f, t_bot)])
    sC = stats(rC); sC.update(SF_z=PETG_CF["sig_z"] / sC["vm_p995"], load=f"2 m/s touchdown, skids sliding: leg {Nax:.0f} N axial, {Mb / 1e3:.1f} N m bending")
    results[f"C_gear_socket_{kind}"] = sC
    plot_case(mC, rC, f"C  Landing-gear socket, {kind}: 2 m/s touchdown", f"fea_C_socket_{kind}.png",
              [(80, -110, 40), (5, 0, -15), (0, 0, 1)], 20, (0, max(5, round(sC["vm_p995"] * 1.4))),
              f"leg {Nax:.0f} N axial, {Mb / 1e3:.1f} N m bending\n99.5% stress {sC['vm_p995']:.1f} MPa (peak {sC['vm_peak']:.1f})\nlayer strength 38 MPa -> SF {sC['SF_z']:.1f}")
    print("C", kind, sC)

json.dump(results, open("fea_results.json", "w"), indent=1, default=float)
print("done")
