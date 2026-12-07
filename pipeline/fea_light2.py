"""Arm clamp printed with few walls and sparse infill: does it still hold?  (lighter build check)

Same load case as fea.py case B (tube root bending at 2 x max thrust, clamp held between the carbon plates),
but the clamp is no longer one solid material: elements within n_walls x 0.45 mm of the skin are solid PETG-CF
perimeters, the rest is gyroid infill.  Gyroid stiffness and crush strength scale as (infill)^1.5 of solid
(Gibson-Ashby open-cell scaling; FDM gyroid tests fall near it).  Mesh refined to 0.6 mm within 0.6 mm of the skin, 1.5 mm in the core.
Writes fea_light2_results.json and fea_light2_clamp_<kind>.png.  Run: python fea_light2.py"""
import json, math, numpy as np, gmsh, cadquery as cq
import skfem as fem
from skfem.models.elasticity import linear_elasticity, lame_parameters
from scipy.spatial import cKDTree
import scipy.sparse.linalg as spla
import pyamg, pyvista as pv
import md_build as mb
pv.OFF_SCREEN = True
G0 = 9.80665
PETG_CF = dict(E=2460.0, nu=0.36, sig_z=38.0)
T_MAX = 1.65 * G0

def mesh_graded(wp, name, h_skin=0.6, h_core=1.5):
    step = f"fea_{name}.step"; cq.exporters.export(wp, step)
    gmsh.initialize(); gmsh.option.setNumber("General.Terminal", 0)
    gmsh.model.add(name); gmsh.model.occ.importShapes(step); gmsh.model.occ.synchronize()
    surfs = [t for (_, t) in gmsh.model.getEntities(2)]
    f1 = gmsh.model.mesh.field.add("Distance"); gmsh.model.mesh.field.setNumbers(f1, "SurfacesList", surfs); gmsh.model.mesh.field.setNumber(f1, "Sampling", 60)
    f2 = gmsh.model.mesh.field.add("Threshold"); gmsh.model.mesh.field.setNumber(f2, "InField", f1)
    for k, v in (("SizeMin", h_skin), ("SizeMax", h_core), ("DistMin", 0.6), ("DistMax", 2.5)):
        gmsh.model.mesh.field.setNumber(f2, k, v)
    gmsh.model.mesh.field.setAsBackgroundMesh(f2)
    for k in ("Mesh.MeshSizeExtendFromBoundary", "Mesh.MeshSizeFromPoints", "Mesh.MeshSizeFromCurvature"):
        gmsh.option.setNumber(k, 0)
    gmsh.option.setNumber("Mesh.Algorithm3D", 1); gmsh.model.mesh.generate(3)
    tags, xyz, _ = gmsh.model.mesh.getNodes(); et, _, en = gmsh.model.mesh.getElements(3); gmsh.finalize()
    tet = np.array(en[list(et).index(4)], dtype=np.int64).reshape(-1, 4)
    idx = np.full(int(tags.max()) + 1, -1, dtype=np.int64); idx[tags.astype(np.int64)] = np.arange(len(tags))
    t = idx[tet]; used = np.unique(t); remap = np.full(len(tags), -1); remap[used] = np.arange(len(used))
    return fem.MeshTet(xyz.reshape(-1, 3)[used].T.copy(), remap[t].T.copy())

def skin_distance(m):
    P = m.p.T; tet = m.t.T
    F = np.sort(np.concatenate([tet[:, [0, 1, 2]], tet[:, [0, 1, 3]], tet[:, [0, 2, 3]], tet[:, [1, 2, 3]]]), axis=1)
    u, cnt = np.unique(F, axis=0, return_counts=True); sk = u[cnt == 1]
    a, b, c = P[sk[:, 0]], P[sk[:, 1]], P[sk[:, 2]]
    samp = np.concatenate([a, (a + b) / 2, (b + c) / 2, (a + c) / 2, (a + b + c) / 3])
    d, _ = cKDTree(samp).query(P[tet].mean(axis=1)); return d

def area_of(m, facets):
    return fem.asm(fem.Functional(lambda w: 1.0 + 0 * w.x[0]), fem.FacetBasis(m, fem.ElementTetP1(), facets=facets))

def solve_two(m, is_wall, E_core, fixed, loads):
    e = fem.ElementVector(fem.ElementTetP2())
    els = {"wall": np.nonzero(is_wall)[0], "core": np.nonzero(~is_wall)[0]}
    Es = {"wall": PETG_CF["E"], "core": E_core}
    K = None; bases = {}
    for k, el in els.items():
        if len(el) == 0: continue
        ib = fem.Basis(m, e, intorder=3, elements=el); bases[k] = ib
        lam, mu = lame_parameters(Es[k], PETG_CF["nu"])
        Kk = fem.asm(linear_elasticity(lam, mu), ib); K = Kk if K is None else K + Kk
    ibf = fem.Basis(m, e, intorder=3)
    f = np.zeros(ibf.N)
    for facets, fn in loads:
        fb = fem.FacetBasis(m, e, facets=facets, intorder=3)
        @fem.LinearForm
        def lf(v, w, fn=fn):
            t = fn(w.x); return t[0] * v.value[0] + t[1] * v.value[1] + t[2] * v.value[2]
        f += fem.asm(lf, fb)
    D = ibf.get_dofs(fixed).all()
    def linsolve(A, b):
        A = A.tocsr(); ml = pyamg.smoothed_aggregation_solver(A, max_coarse=2000)
        x, info = spla.cg(A, b, M=ml.aspreconditioner(), rtol=1e-9, maxiter=4000)
        print(f"    CG+AMG info {info}, n {A.shape[0]}"); return x
    u = fem.solve(*fem.condense(K, f, D=D), solver=linsolve)
    vm = np.zeros(m.t.shape[1])
    for k, ib in bases.items():
        lam, mu = lame_parameters(Es[k], PETG_CF["nu"])
        g = ib.interpolate(u).grad; eps = 0.5 * (g + np.einsum("ij...->ji...", g)); tr = eps[0, 0] + eps[1, 1] + eps[2, 2]
        s = 2 * mu * eps
        for i in range(3): s[i, i] += lam * tr
        v = np.sqrt(0.5 * ((s[0, 0] - s[1, 1]) ** 2 + (s[1, 1] - s[2, 2]) ** 2 + (s[2, 2] - s[0, 0]) ** 2) + 3 * (s[0, 1] ** 2 + s[1, 2] ** 2 + s[2, 0] ** 2))
        vm[els[k]] = v.max(axis=1)
    vol = np.abs(np.linalg.det(np.stack([m.p[:, m.t[i]] - m.p[:, m.t[0]] for i in (1, 2, 3)], axis=-1).transpose(1, 0, 2))) / 6
    disp = u[ibf.nodal_dofs].T[: m.p.shape[1]]
    return vm, vol, disp

def p995(vm, vol, sel):
    o = np.argsort(vm[sel]); cv = np.cumsum(vol[sel][o]) / vol[sel].sum()
    return float(vm[sel][o][np.searchsorted(cv, 0.995)])

SETTINGS = [("5 walls, 60% gyroid (design)", 5, 0.60), ("2 walls, 15% gyroid", 2, 0.15)]
res = {}
for kind in ("quad", "octo"):
    af = mb.AIRFRAMES[kind]; x_in = af["ARM_IN"] + 8; L = af["RM"] - (x_in + 46.0)
    clamp = mb.arm_clamp_half(af).union(mb.arm_clamp_half(af).mirror("XY")).translate((-x_in, 0, 0))
    m = mesh_graded(clamp, f"clampL2_{kind}")
    d = skin_distance(m)
    print(kind, m.t.shape[1], "elements", flush=True)
    fix = m.facets_satisfying(lambda x: (np.abs(x[2] - 12) < 1e-3) | (np.abs(x[2] + 12) < 1e-3), boundaries_only=True)
    P = 2.0 * T_MAX; Ro, Ri = P * (1 + L / 46.0), P * L / 46.0
    bore = lambda x: np.abs(np.hypot(x[1], x[2]) - 10.15) < 0.25
    outer = m.facets_satisfying(lambda x: bore(x) & (x[0] > 46 - 8) & (x[2] > 0), boundaries_only=True)
    inner = m.facets_satisfying(lambda x: bore(x) & (x[0] < 8) & (x[2] < 0), boundaries_only=True)
    Ao, Ai = area_of(m, outer), area_of(m, inner)
    loads = [(outer, lambda x, a=Ao, R=Ro: np.stack([0 * x[0], 0 * x[0], np.full_like(x[0], R / a)])),
             (inner, lambda x, a=Ai, R=Ri: np.stack([0 * x[0], 0 * x[0], np.full_like(x[0], -R / a)]))]
    for (lab, nw, inf) in SETTINGS:
        wall = d < nw * 0.45
        Ec = PETG_CF["E"] * inf ** 1.5; sc = PETG_CF["sig_z"] * inf ** 1.5
        vm, vol, u = solve_two(m, wall, Ec, fix, loads)
        sw, sc_ = p995(vm, vol, wall), p995(vm, vol, ~wall)
        r = dict(setting=lab, walls=nw, infill=inf, wall_share=float(vol[wall].sum() / vol.sum()), vm_wall_p995=sw, vm_core_p995=sc_, core_strength=sc,
                 SF_wall=PETG_CF["sig_z"] / sw, SF_core=sc / sc_, SF=min(PETG_CF["sig_z"] / sw, sc / sc_), umax_mm=float(np.linalg.norm(u, axis=1).max()),
                 lever_mm=L, mouth_reaction_N=Ro)
        res[f"{kind}|{nw}w_{int(100 * inf)}"] = r
        print(kind, lab, flush=True); print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items() if k not in ("setting",)})
        if nw == 2:
            grid = pv.UnstructuredGrid({pv.CellType.TETRA: m.t.T}, m.p.T.copy()); grid.cell_data["vm"] = vm; grid.cell_data["wall"] = wall.astype(float)
            pl = pv.Plotter(off_screen=True, window_size=(1500, 820), shape=(1, 2), border=False); pl.set_background("white")
            pl.subplot(0, 0)
            pl.add_mesh(grid.clip(normal=(1, 0, 0), origin=(42, 0, 0)), scalars="wall", cmap=["#f2c14e", "#3d3d3d"], show_scalar_bar=False)
            pl.add_text(f"{kind} clamp cut across the tube, 4 mm inside its mouth: dark = 2 solid walls (0.9 mm), yellow = 15% gyroid", font_size=10, color="black")
            pl.camera_position = [(150, 75, 55), (30, 0, 0), (0, 0, 1)]
            pl.subplot(0, 1)
            pl.add_mesh(grid.clip(normal=(1, 0, 0), origin=(42, 0, 0)), scalars="vm", cmap="turbo", clim=(0, max(2.0, round(1.3 * sw, 1))),
                        scalar_bar_args=dict(title="von Mises stress (MPa)", vertical=False, position_x=0.15, position_y=0.04, width=0.7, height=0.07, color="black", fmt="%.1f"))
            pl.add_text(f"2 x max thrust at {L:.0f} mm: walls {sw:.1f} MPa (SF {38 / sw:.0f}), core {sc_:.2f} of {sc:.2f} MPa (SF {sc / sc_:.1f})", font_size=10, color="black")
            pl.camera_position = [(150, 75, 55), (30, 0, 0), (0, 0, 1)]
            pl.screenshot(f"fea_light2_clamp_{kind}.png"); pl.close()
json.dump(res, open("fea_light2_results.json", "w"), indent=1)
print("done")
