"""Real effective density of every structural PETG-CF print, for any wall count and infill.

Each part is tetra-meshed (gmsh, 0.7 mm); every element's distance to the skin is measured once.  Material within
n_walls x 0.45 mm of the skin is solid perimeter, the rest is infill at the given fraction.  (1 mm top/bottom skins are
thinner than the side walls, so this errs on the heavy side for flat parts.)
Writes print_density.json.  Run: python print_density.py quad8k"""
import sys, json, re, numpy as np, gmsh, cadquery as cq
from scipy.spatial import cKDTree
import md_build as mb

kind = sys.argv[1] if len(sys.argv) > 1 else "quad8k"
mb.load_print_density = lambda k: {}          # build with the flat densities, so the structural prints can be recognised by their mass
B, af = mb.build(kind)
PER_WALL = 0.45
SETTINGS = {"as designed": {}, "light": {}}
# print settings written in the design (the 'printed' notes); parts noted only "PETG-CF" get the slicer default 3 walls + 25% gyroid
def parse(note):
    if "100%" in note:
        return (99, 1.0)
    w = re.search(r"(\d+) walls", note); f = re.search(r"(\d+)% gyroid", note)
    return (int(w.group(1)) if w else 3, int(f.group(1)) / 100 if f else 0.25)
keys = {}
for it, row in zip(B.inst, B.bom):
    pass
# map shape key -> (part name, printed note) from the builder's records
name_to_note = {}
for it in B.inst:
    name_to_note[it["name"]] = it["key"]
struct = {}
for r, it in zip(B.bom, B.inst):
    if r["category"] != "printed":
        continue
    k = it["key"]
    if k in struct:
        struct[k]["count"] += 1; continue
    dens_struct = abs(r["mass_g"] - B.vol[k] * mb.DENS["PETG_CF_STRUCT"]) < 0.02 or abs(r["mass_g"] - B.vol[k] * mb.DENS["PETG_CF_LIGHT"]) < 0.02
    if not dens_struct:
        continue
    struct[k] = dict(part=r["part"], count=1, solid_g=B.vol[k] * 1.30e-3, cad_g=r["mass_g"])
print(len(struct), "structural print shapes")
if not struct:
    raise SystemExit("no structural prints recognised: table not written")

def distances(shape):
    cq.exporters.export(cq.Workplane().add(shape), "tmp_pd.step")
    gmsh.initialize(); gmsh.option.setNumber("General.Terminal", 0)
    gmsh.model.occ.importShapes("tmp_pd.step"); gmsh.model.occ.synchronize()
    gmsh.option.setNumber("Mesh.MeshSizeMax", 0.7); gmsh.option.setNumber("Mesh.MeshSizeMin", 0.2)
    gmsh.model.mesh.generate(3)
    tags, xyz, _ = gmsh.model.mesh.getNodes(); P = xyz.reshape(-1, 3)
    idx = np.full(int(tags.max()) + 1, -1); idx[tags.astype(int)] = np.arange(len(tags))
    et, _, en = gmsh.model.mesh.getElements(3); tet = idx[np.array(en[list(et).index(4)], dtype=np.int64).reshape(-1, 4)]
    gmsh.finalize()
    F = np.sort(np.concatenate([tet[:, [0, 1, 2]], tet[:, [0, 1, 3]], tet[:, [0, 2, 3]], tet[:, [1, 2, 3]]]), axis=1)
    u, cnt = np.unique(F, axis=0, return_counts=True); skin = u[cnt == 1]
    a, b, c = P[skin[:, 0]], P[skin[:, 1]], P[skin[:, 2]]
    samp = np.concatenate([a, (a + b) / 2, (b + c) / 2, (a + c) / 2, (a + b + c) / 3])
    cen = P[tet].mean(axis=1)
    vol = np.abs(np.einsum("ij,ij->i", P[tet[:, 1]] - P[tet[:, 0]], np.cross(P[tet[:, 2]] - P[tet[:, 0]], P[tet[:, 3]] - P[tet[:, 0]]))) / 6
    d, _ = cKDTree(samp).query(cen)
    return d, vol

out = {}
for k, s in struct.items():
    d, vol = distances(B.shapes[k])
    def factor(walls, infill):
        if walls >= 99: return 1.0
        fw = float(vol[d < walls * PER_WALL].sum() / vol.sum())
        return fw + infill * (1 - fw)
    table = {f"{w}w_{int(100*f)}": round(factor(w, f), 3) for w in (2, 3, 4, 5, 6) for f in (0.10, 0.15, 0.25, 0.40, 0.60, 0.80)}
    out[k] = dict(s, factors=table, solid_g=round(s["solid_g"], 2))
    print(k, s["part"], s["count"], "solid", round(s["solid_g"], 1), "g;", {t: table[t] for t in ("2w_15", "3w_25", "4w_15", "5w_60", "6w_80")})
json.dump(dict(kind=kind, per_wall_mm=PER_WALL, parts=out), open(f"print_density_{kind}.json", "w"), indent=1)
