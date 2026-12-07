"""Landing gear, done properly: socket flexibility from 3D FEA feeds the frame model, frame loads feed back
into the socket stresses. Socket v1 (18 mm boss, 2 bolts) vs v2 (26 mm boss, 4 inserts).

1  For each socket: three unit load cases on the 3D mesh (axial push N, bending couple M, side shear V).
   From them: socket stiffness (axial k_N, rotation k_th, lateral k_V) and the stress tensor per unit load.
2  3D frame model of legs + skids + braces with those springs at the leg roots.
3  Touchdown at 0.5 / 1 / 1.5 / 2 / 3 m/s, skids gripping or skids sliding outward.
   Energy: 1/2 m v^2 + m g d = 1/2 k d^2. Socket stress = superposition of the unit cases.
Run: python fea_gear.py   ->  fea_gear_results.json, fea_C_socket_v1_v2.png, fea_E_landing.png
"""
import json, math
import numpy as np
import gmsh, cadquery as cq
import skfem as fem
from skfem.models.elasticity import linear_elasticity, lame_parameters
import scipy.sparse.linalg as spla
import pyamg
import pyvista as pv
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import md_build as mb

pv.OFF_SCREEN = True
G0 = 9.80665
PETG_CF = dict(E=2460.0, nu=0.36, sig_z=38.0, sig_xy=59.0)
CF = dict(E=60000.0, G=4500.0, sig=500.0)
LEG_OD, LEG_ID = 12.0, 10.0

def mesh_shape(wp, name, h):
    step = f"fea_{name}.step"; cq.exporters.export(wp, step)
    gmsh.initialize(); gmsh.option.setNumber("General.Terminal", 0)
    gmsh.model.add(name); gmsh.model.occ.importShapes(step); gmsh.model.occ.synchronize()
    gmsh.option.setNumber("Mesh.MeshSizeMax", h); gmsh.option.setNumber("Mesh.MeshSizeMin", h / 4)
    gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 16); gmsh.model.mesh.generate(3)
    tags, xyz, _ = gmsh.model.mesh.getNodes(); et, _, en = gmsh.model.mesh.getElements(3); gmsh.finalize()
    tet = np.array(en[list(et).index(4)], dtype=np.int64).reshape(-1, 4)
    idx = np.full(int(tags.max()) + 1, -1, dtype=np.int64); idx[tags.astype(np.int64)] = np.arange(len(tags))
    t = idx[tet]; used = np.unique(t); remap = np.full(len(tags), -1); remap[used] = np.arange(len(used))
    return fem.MeshTet(xyz.reshape(-1, 3)[used].T.copy(), remap[t].T.copy())

def linsolve(A, b):
    A = A.tocsr(); ml = pyamg.smoothed_aggregation_solver(A, max_coarse=2000)
    x, info = spla.cg(A, b, M=ml.aspreconditioner(), rtol=1e-10, maxiter=3000)
    return x

class Socket:
    def __init__(self, shape, v, name):
        self.v = np.asarray(v, float); self.name = name
        self.m = mesh_shape(shape, name, 1.3)
        e = fem.ElementVector(fem.ElementTetP2()); self.e = e
        self.ib = fem.Basis(self.m, e, intorder=3)
        lam, mu = lame_parameters(PETG_CF["E"], PETG_CF["nu"]); self.lam, self.mu = lam, mu
        self.K = fem.asm(linear_elasticity(lam, mu), self.ib)
        c0 = np.array([0, 0, -6.0]); v = self.v
        rel = lambda x: x - c0.reshape((3,) + (1,) * (x.ndim - 1))
        self.along = lambda x: np.einsum("i...,i->...", rel(x), v)
        self.radial = lambda x: np.linalg.norm(np.cross(rel(x), v, axisa=0), axis=-1)
        w = np.cross(v, [0, 0, 1.0]); w /= np.linalg.norm(w); self.b = np.cross(w, v); self.w = w
        self.side = lambda x: np.einsum("i...,i->...", rel(x), self.b)
        m = self.m
        self.fix = m.facets_satisfying(lambda x: np.abs(x[2]) < 1e-3, boundaries_only=True)
        self.bore = m.facets_satisfying(lambda x: (np.abs(self.radial(x) - 6.15) < 0.3) & (self.along(x) > 6.2) & (self.along(x) < 34), boundaries_only=True)
        self.bot = m.facets_satisfying(lambda x: (np.abs(self.along(x) - 6.0) < 0.3) & (self.radial(x) < 6.1), boundaries_only=True)
        fb = fem.FacetBasis(m, fem.ElementTetP1(), facets=self.bot)
        self.Abot = fem.asm(fem.Functional(lambda w_: 1.0 + 0 * w_.x[0]), fb)
        self.cases = {}

    def solve(self, key, facets, fn):
        fb = fem.FacetBasis(self.m, self.e, facets=facets, intorder=3)
        @fem.LinearForm
        def lf(v_, w_):
            t = fn(w_.x); return t[0] * v_.value[0] + t[1] * v_.value[1] + t[2] * v_.value[2]
        f = fem.asm(lf, fb)
        u = fem.solve(*fem.condense(self.K, f, D=self.ib.get_dofs(self.fix).all()), solver=linsolve)
        g = self.ib.interpolate(u).grad
        eps = 0.5 * (g + np.einsum("ij...->ji...", g)); tr = eps[0, 0] + eps[1, 1] + eps[2, 2]
        s = 2 * self.mu * eps
        for i in range(3):
            s[i, i] += self.lam * tr
        disp = u[self.ib.nodal_dofs].T
        self.cases[key] = dict(s=s, u=disp)

    def unit_cases(self, L=24.0, rb=6.15):
        v, b = self.v, self.b
        self.solve("N", self.bot, lambda x: np.stack([-v[i] * np.full_like(x[0], 1.0 / self.Abot) for i in range(3)]))          # 1 N push into the socket
        def couple(x, Mb=1.0, Vs=0.0):
            s_ = self.along(x); q = 6 * Mb / L ** 2 * (2 * (s_ - 6) / L - 1) + Vs / L
            on = ((q > 0) & (self.side(x) > 0)) | ((q < 0) & (self.side(x) < 0))
            mag = np.where(on, q / (math.pi * rb), 0.0); return np.stack([b[i] * mag for i in range(3)])
        self.solve("M", self.bore, lambda x: couple(x, 1.0, 0.0))     # 1 N mm couple
        self.solve("V", self.bore, lambda x: couple(x, 0.0, 1.0))     # 1 N side push
        p = self.m.p
        s_ = self.along(p); r_ = self.radial(p)
        mouth = (s_ > 27) & (s_ < 31) & (np.abs(r_ - 6.15) < 0.4); deep = (s_ > 6.5) & (s_ < 10) & (np.abs(r_ - 6.15) < 0.4)
        botn = (np.abs(s_ - 6) < 0.4) & (r_ < 6.1)
        uM, uV, uN = self.cases["M"]["u"], self.cases["V"]["u"], self.cases["N"]["u"]
        th = ((uM[mouth] @ b).mean() - (uM[deep] @ b).mean()) / (np.mean(s_[mouth]) - np.mean(s_[deep]))
        self.k_th = 1.0 / th                                  # N mm per rad
        self.k_V = 1.0 / (uV[mouth | deep] @ b).mean()        # N per mm
        self.k_N = 1.0 / (-(uN[botn] @ v).mean())             # N per mm
        return dict(k_N=self.k_N, k_V=self.k_V, k_th=self.k_th)

    def vm(self, N, M, V):
        s = N * self.cases["N"]["s"] + M * self.cases["M"]["s"] + V * self.cases["V"]["s"]
        vm = np.sqrt(0.5 * ((s[0, 0] - s[1, 1]) ** 2 + (s[1, 1] - s[2, 2]) ** 2 + (s[2, 2] - s[0, 0]) ** 2) + 3 * (s[0, 1] ** 2 + s[1, 2] ** 2 + s[2, 0] ** 2))
        return vm.max(axis=1)

    def p995(self, vm):
        m = self.m
        vol = np.abs(np.linalg.det(np.stack([m.p[:, m.t[i]] - m.p[:, m.t[0]] for i in (1, 2, 3)], axis=-1).transpose(1, 0, 2))) / 6
        o = np.argsort(vm); cv = np.cumsum(vol[o]) / vol.sum()
        return float(vm[o][np.searchsorted(cv, 0.995)])

# ------------------------------------------------------------------ frame model with root springs
def frame(kind, sock, friction):
    af = mb.AIRFRAMES[kind]; Zb = mb.Z_BOT
    A12 = math.pi / 4 * (LEG_OD ** 2 - LEG_ID ** 2); I12 = math.pi / 64 * (LEG_OD ** 4 - LEG_ID ** 4)
    A10 = math.pi / 4 * (100 - 64); I10 = math.pi / 64 * (10 ** 4 - 8 ** 4)
    nodes, elems, roots, springs = [], [], [], []
    add = lambda p: (nodes.append(tuple(p)), len(nodes) - 1)[1]
    sides = {1: [], -1: []}
    for (sx, sy) in af["SOCKETS"]:
        top = np.array([sx, sy, Zb - 6.0]); bot = np.array([math.copysign(af["SKID_X"], sx), math.copysign(af["SKID_Y"], sy), Zb - af["GEAR_H"]])
        v = (bot - top) / np.linalg.norm(bot - top)
        nf = add(top); nl = add(top + 0.0 * v)                 # fixed body point and leg root, joined by the socket spring
        roots.append((nf, nl, v))
        mid = add(top + 0.5 * (bot - top)); nb = add(bot)
        elems += [(nl, mid, A12, I12), (mid, nb, A12, I12)]
        sides[int(math.copysign(1, sy))].append((nb, mid))
    feet = []
    for s in (1, -1):
        (n1, m1), (n2, m2) = sides[s]
        y, z = nodes[n1][1], nodes[n1][2]
        e1 = add((af["SKID_L"] / 2, y, z)); e2 = add((-af["SKID_L"] / 2, y, z))
        chain = [e2] + [n for _, n in sorted([(nodes[n1][0], n1), (nodes[n2][0], n2)])] + [e1]
        elems += [(a, b, A12, I12) for a, b in zip(chain[:-1], chain[1:])]
        elems.append((m1, m2, A10, I10)); feet += chain
    nd = len(nodes); K = np.zeros((6 * nd, 6 * nd)); Ts = []
    def rot(ex):
        ref = np.array([0, 0, 1.0]) if abs(ex[2]) < 0.9 else np.array([1.0, 0, 0])
        ey = np.cross(ref, ex); ey /= np.linalg.norm(ey); return np.array([ex, ey, np.cross(ex, ey)])
    for (i, j, A, I) in elems:
        p, q = np.array(nodes[i]), np.array(nodes[j]); L = np.linalg.norm(q - p); R = rot((q - p) / L); T = np.kron(np.eye(4), R)
        k = np.zeros((12, 12)); E, Gm, J = CF["E"], CF["G"], 2 * I
        k[0, 0] = k[6, 6] = E * A / L; k[0, 6] = k[6, 0] = -E * A / L; k[3, 3] = k[9, 9] = Gm * J / L; k[3, 9] = k[9, 3] = -Gm * J / L
        for (a, b, sgn) in ((1, 5, 1), (2, 4, -1)):
            c = E * I / L ** 3; ix = [a, b, a + 6, b + 6]
            k[np.ix_(ix, ix)] += c * np.array([[12, 6 * L * sgn, -12, 6 * L * sgn], [6 * L * sgn, 4 * L * L, -6 * L * sgn, 2 * L * L], [-12, -6 * L * sgn, 12, -6 * L * sgn], [6 * L * sgn, 2 * L * L, -6 * L * sgn, 4 * L * L]])
        d = list(range(6 * i, 6 * i + 6)) + list(range(6 * j, 6 * j + 6)); K[np.ix_(d, d)] += T.T @ k @ T; Ts.append((i, j, T, k, A, I))
    for (nf, nl, v) in roots:                                      # socket spring, leg-local axes
        R = rot(v); ks = np.diag([sock.k_N, sock.k_V, sock.k_V, 1e9, sock.k_th, sock.k_th])
        T6 = np.kron(np.eye(2), R); kg = T6.T @ ks @ T6
        d1, d2 = list(range(6 * nf, 6 * nf + 6)), list(range(6 * nl, 6 * nl + 6))
        K[np.ix_(d1, d1)] += kg; K[np.ix_(d2, d2)] += kg; K[np.ix_(d1, d2)] -= kg; K[np.ix_(d2, d1)] -= kg
    known = []
    for (nf, nl, v) in roots:
        known += list(range(6 * nf, 6 * nf + 6))
    for n_ in feet:
        known += [6 * n_ + 2] + ([6 * n_, 6 * n_ + 1] if friction else [])
    known = sorted(set(known)); free = np.setdiff1d(np.arange(6 * nd), known)
    u = np.zeros(6 * nd)
    for (nf, nl, v) in roots:
        u[6 * nf + 2] = -1.0                                         # body moves down 1 mm
    u[free] = np.linalg.solve(K[np.ix_(free, free)], -K[np.ix_(free, known)] @ u[known])
    R_ = K @ u; k_vert = -sum(R_[6 * nf + 2] for (nf, nl, v) in roots)
    # socket loads per mm of travel (spring force = k * relative displacement, leg-local)
    nf, nl, v = roots[0]; Rr = rot(v)
    du = Rr @ (u[6 * nl: 6 * nl + 3] - u[6 * nf: 6 * nf + 3]); dth = Rr @ (u[6 * nl + 3: 6 * nl + 6] - u[6 * nf + 3: 6 * nf + 6])
    N1 = abs(sock.k_N * du[0]); V1 = sock.k_V * math.hypot(du[1], du[2]); M1 = sock.k_th * math.hypot(dth[1], dth[2])
    smax = 0.0
    for (i, j, T, k, A, I) in Ts:
        fl = k @ (T @ np.concatenate([u[6 * i: 6 * i + 6], u[6 * j: 6 * j + 6]])); c = LEG_OD / 2 if A > 30 else 5.0
        for (N_, My, Mz) in ((fl[0], fl[4], fl[5]), (fl[6], fl[10], fl[11])):
            smax = max(smax, abs(N_) / A + math.hypot(My, Mz) * c / I)
    return dict(k=k_vert, N=N1, V=V1, M=M1, tube=smax)

out = {}
socks = {}
fms = {}
for kind in ("quad", "octo"):
    af = mb.AIRFRAMES[kind]; sx, sy = af["SOCKETS"][0]
    top = np.array([sx, sy, mb.Z_BOT - 6.0]); bot = np.array([math.copysign(af["SKID_X"], sx), math.copysign(af["SKID_Y"], sy), mb.Z_BOT - af["GEAR_H"]])
    v = (bot - top) / np.linalg.norm(bot - top)
    mass = json.load(open(f"meituan_drop_{kind}_final_summary.json"))["total_g"] / 1000 + 0.8
    for ver, shape in (("v1", mb.gear_socket(tuple(v))), ("v2", mb.gear_socket2(tuple(v)))):
        S = Socket(shape, v, f"socket_{ver}_{kind}"); kk = S.unit_cases(); socks[(kind, ver)] = S
        rec = dict(stiffness=kk, cases={})
        for fr in (True, False):
            fm = frame(kind, S, fr); fms[(kind, ver, fr)] = fm
            for vel in (0.5, 1.0, 1.5, 2.0, 3.0):
                k = fm["k"] * 1e3; mg = mass * G0
                d = (mg + math.sqrt(mg ** 2 + k * mass * vel * vel)) / k; dmm = d * 1e3
                N, M, V = fm["N"] * dmm, fm["M"] * dmm, fm["V"] * dmm
                vm = S.vm(N, M, V); p = S.p995(vm)
                rec["cases"][f"{'grip' if fr else 'slide'}|{vel}"] = dict(k_N_mm=fm["k"], travel_mm=dmm, F_N=k * d, g=k * d / mg, leg_N=N, socket_Nm=M / 1e3, shear_N=V,
                                                                           socket_vm_p995=p, socket_vm_peak=float(vm.max()), SF_socket=PETG_CF["sig_z"] / p,
                                                                           tube_MPa=fm["tube"] * dmm, SF_tube=CF["sig"] / (fm["tube"] * dmm))
        out[f"{kind}|{ver}"] = rec
        print(kind, ver, {a: round(b) for a, b in kk.items()}, {c: (round(r["F_N"]), round(r["socket_vm_p995"], 1), round(r["SF_socket"], 2), round(r["SF_tube"], 2)) for c, r in rec["cases"].items()})
# quad drawn for the 8000 mAh pack: same legs, sockets and skids as the quad, only the mass differs
m8 = json.load(open("meituan_drop_quad8k_final_summary.json"))["total_g"] / 1000 + 0.8
S = socks[("quad", "v2")]; rec = dict(stiffness=out["quad|v2"]["stiffness"], cases={}, mass_with_bag_kg=m8)
for fr in (True, False):
    fm = fms[("quad", "v2", fr)]
    for vel in (0.5, 1.0, 1.5, 2.0, 3.0):
        k = fm["k"] * 1e3; mg = m8 * G0
        d = (mg + math.sqrt(mg ** 2 + k * m8 * vel * vel)) / k; dmm = d * 1e3
        N, M, V = fm["N"] * dmm, fm["M"] * dmm, fm["V"] * dmm
        vm = S.vm(N, M, V); p = S.p995(vm)
        rec["cases"][f"{'grip' if fr else 'slide'}|{vel}"] = dict(k_N_mm=fm["k"], travel_mm=dmm, F_N=k * d, g=k * d / mg, leg_N=N, socket_Nm=M / 1e3, shear_N=V,
                                                                   socket_vm_p995=p, socket_vm_peak=float(vm.max()), SF_socket=PETG_CF["sig_z"] / p,
                                                                   tube_MPa=fm["tube"] * dmm, SF_tube=CF["sig"] / (fm["tube"] * dmm))
out["quad8k|v2"] = rec
print("quad8k v2", {c: (round(r["F_N"]), round(r["SF_socket"], 2), round(r["SF_tube"], 2)) for c, r in rec["cases"].items()})
json.dump(out, open("fea_gear_results.json", "w"), indent=1, default=float)

# ------------------------------------------------------------------ figures
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.alpha": 0.3, "figure.dpi": 150})
fig, ax = plt.subplots(1, 2, figsize=(12, 4), sharey=True)
vels = [0.5, 1.0, 1.5, 2.0, 3.0]
for i, kind in enumerate(("quad", "octo")):
    for ver, col in (("v1", "#adb5bd"), ("v2", "#2a6fdb")):
        for mode, ls in (("slide", "-"), ("grip", "--")):
            ax[i].plot(vels, [out[f"{kind}|{ver}"]["cases"][f"{mode}|{v}"]["SF_socket"] for v in vels], ls, marker="o", ms=3, color=col,
                       label=f"socket {ver}, skids {'sliding out' if mode == 'slide' else 'gripping'}")
    ax[i].plot(vels, [out[f"{kind}|v2"]["cases"][f"slide|{v}"]["SF_tube"] for v in vels], ":", color="#d9480f", label="carbon leg tube (v2, sliding)")
    ax[i].axhline(1.0, color="#c92a2a", lw=1); ax[i].axhline(1.5, color="0.5", lw=0.8, ls="--")
    ax[i].text(2.95, 1.03, "breaks below 1", color="#c92a2a", fontsize=8, ha="right"); ax[i].text(2.95, 1.53, "target 1.5", color="0.4", fontsize=8, ha="right")
    ax[i].set(title=f"{kind}: safety factor vs touchdown speed (with bag)", xlabel="vertical speed at touchdown (m/s)", ylabel="safety factor" if i == 0 else None, yscale="log")
    ax[i].legend(fontsize=7, frameon=False, loc="upper right")
fig.tight_layout(); fig.savefig("fea_E_landing.png"); plt.close(fig)

# stress maps: v1 vs v2 for the quad, 1.5 m/s sliding
pl = pv.Plotter(off_screen=True, window_size=(1500, 820), shape=(1, 2), border=False); pl.set_background("white")
for i, ver in enumerate(("v1", "v2")):
    S = socks[("quad", ver)]; r = out[f"quad|{ver}"]["cases"]["slide|1.5"]
    vm = S.vm(r["leg_N"], r["socket_Nm"] * 1e3, r["shear_N"])
    g = pv.UnstructuredGrid({pv.CellType.TETRA: S.m.t.T}, S.m.p.T.copy()); g.cell_data["von Mises (MPa)"] = vm
    pl.subplot(0, i)
    pl.add_mesh(g.extract_surface(), scalars="von Mises (MPa)", cmap="turbo", clim=(0, 60),
                scalar_bar_args=dict(title="von Mises stress (MPa); layer strength 38", vertical=False, position_x=0.1, position_y=0.04, width=0.8, height=0.07, color="black", fmt="%.0f"))
    pl.add_text(f"Socket {ver}: 1.5 m/s touchdown, skids sliding\nleg {r['leg_N']:.0f} N, bending {r['socket_Nm']:.1f} N m\n"
                f"99.5% stress {r['socket_vm_p995']:.0f} MPa -> SF {r['SF_socket']:.2f}", font_size=11, color="black", position="upper_left")
    pl.camera_position = [(90, -120, 10), (8, 0, -18), (0, 0, 1)]
pl.screenshot("fea_C_socket_v1_v2.png"); pl.close()
print("done")
