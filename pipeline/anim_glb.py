"""Animated glTF (GLB) of the locker demo: drone flies in, door pops open, drone backs off and leaves.

Opens in Blender (File > Import > glTF 2.0, then press Space), Windows 3D Viewer, or any glTF viewer.
Usage: python anim_glb.py quad|octo   ->  meituan_drop_<kind>_locker_demo.glb
"""
import sys, json, math, struct
import numpy as np
import pygltflib as gl
import os, importlib
_tl = importlib.import_module(os.environ.get("MD_TIMELINE", "anim_timeline")); Timeline, DUR = _tl.Timeline, _tl.DUR
TAG = os.environ.get("MD_TAG", "locker_demo")

kind = sys.argv[1]
pre = f"meituan_drop_{kind}_final"
TL = Timeline(pre + "_scene.json")

def load(prefix):
    d = np.load(prefix + "_meshes.npz")
    J = json.load(open(prefix + "_instances.json"))
    keys = sorted({k.split("|")[0] for k in d.files})
    return {k: (d[k + "|V"], d[k + "|N"], d[k + "|F"]) for k in keys}, J

dm, dJ = load(pre)
lm, lJ = load("locker_scene")
COL = dJ["colors"]; COL.update(lJ["colors"])

def lin(c):
    return [float(v) ** 2.2 for v in c]

METAL = {"alu_silver": (1.0, 0.30), "steel": (1.0, 0.35), "steel_dark": (1.0, 0.45), "brass": (1.0, 0.35), "gold": (1.0, 0.30), "copper": (1.0, 0.35)}
ROUGH = {"carbon": 0.30, "canopy": 0.35, "window": 0.10, "lens_glass": 0.05, "petg_cf": 0.75, "locker_body": 0.55, "locker_door": 0.40, "ground": 0.95,
         "tpu_orange": 0.80, "battery_wrap": 0.50, "prop_ccw": 0.45, "prop_cw": 0.45}

# ------------------------------------------------------------------ buffers
blob = bytearray()
G = gl.GLTF2(asset=gl.Asset(generator="Meituan-Drop anim_glb.py", version="2.0"))
G.scenes = [gl.Scene(nodes=[0])]; G.scene = 0
G.nodes, G.meshes, G.materials, G.accessors, G.bufferViews = [], [], [], [], []
mat_index = {}

def add_view(arr, target=None):
    global blob
    while len(blob) % 4:
        blob += b"\0"
    off = len(blob); data = arr.tobytes(); blob += data
    G.bufferViews.append(gl.BufferView(buffer=0, byteOffset=off, byteLength=len(data), target=target))
    return len(G.bufferViews) - 1

def add_acc(arr, ctype, typ, target=None, minmax=False):
    v = add_view(arr, target)
    acc = gl.Accessor(bufferView=v, componentType=ctype, count=len(arr), type=typ)
    if minmax:
        acc.min = np.atleast_1d(arr.min(axis=0)).astype(float).tolist(); acc.max = np.atleast_1d(arr.max(axis=0)).astype(float).tolist()
    G.accessors.append(acc); return len(G.accessors) - 1

def material(cname):
    if cname not in mat_index:
        c = lin(COL.get(cname, (0.5, 0.5, 0.5)))
        met, rough = METAL.get(cname, (0.0, ROUGH.get(cname, 0.6)))
        alpha = ALPHA.get(cname, 1.0)
        m = gl.Material(name=cname, pbrMetallicRoughness=gl.PbrMetallicRoughness(baseColorFactor=c + [alpha], metallicFactor=met, roughnessFactor=rough),
                        doubleSided=True, alphaMode="BLEND" if alpha < 1.0 else "OPAQUE")
        G.materials.append(m); mat_index[cname] = len(G.materials) - 1
    return mat_index[cname]

ALPHA = {"prop_disc": 0.16, "prop_ring": 0.9}
COL.update({"prop_disc": (1.0, 0.55, 0.15), "prop_ring": (1.0, 0.42, 0.05)})

def disc_parts(r_out=127.0, ring=5.0, n=96):
    """Swept prop disc in the prop's plane: a faint fill and a solid rim, so a viewer can see how far the blades reach."""
    out = {}
    for cname, (r0, r1) in (("prop_disc", (0.0, r_out - ring)), ("prop_ring", (r_out - ring, r_out))):
        a = np.linspace(0, 2 * math.pi, n, endpoint=False)
        inner = np.stack([r0 * np.cos(a), r0 * np.sin(a), np.zeros(n)], 1); outer = np.stack([r1 * np.cos(a), r1 * np.sin(a), np.zeros(n)], 1)
        V = np.concatenate([inner, outer]); F = []
        for i in range(n):
            j = (i + 1) % n
            F += [[i, n + i, n + j], [i, n + j, j]]
        out[cname] = [(V, np.tile([0.0, 0.0, 1.0], (2 * n, 1)), np.array(F, np.uint32))]
    return out

def mesh_from_buckets(name, buckets):
    prims = []
    for cname, parts in buckets.items():
        V = np.concatenate([p[0] for p in parts]).astype(np.float32)
        N = np.concatenate([p[1] for p in parts]).astype(np.float32)
        F, off = [], 0
        for p in parts:
            F.append(p[2] + off); off += len(p[0])
        F = np.concatenate(F).astype(np.uint32).ravel()
        a_p = add_acc(V, gl.FLOAT, gl.VEC3, gl.ARRAY_BUFFER, True)
        a_n = add_acc(N, gl.FLOAT, gl.VEC3, gl.ARRAY_BUFFER)
        a_i = add_acc(F, gl.UNSIGNED_INT, gl.SCALAR, gl.ELEMENT_ARRAY_BUFFER)
        prims.append(gl.Primitive(attributes=gl.Attributes(POSITION=a_p, NORMAL=a_n), indices=a_i, material=material(cname)))
    G.meshes.append(gl.Mesh(name=name, primitives=prims)); return len(G.meshes) - 1

def placed(mesh, M):
    V, N, F = mesh
    M = np.asarray(M, float)
    return (V @ M[:3, :3].T + M[:3, 3], N @ M[:3, :3].T, F)

def node(name, **kw):
    G.nodes.append(gl.Node(name=name, **kw)); return len(G.nodes) - 1

def quat_z(deg):
    a = math.radians(deg) / 2; return [0.0, 0.0, math.sin(a), math.cos(a)]

def qmul(a, b):
    x1, y1, z1, w1 = a; x2, y2, z2, w2 = b
    return [w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2, w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2, w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2, w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2]

def quat_ypr(yaw, pitch, roll):
    qy = quat_z(yaw)
    p = math.radians(pitch) / 2; qp = [0.0, math.sin(p), 0.0, math.cos(p)]
    r = math.radians(roll) / 2; qr = [math.sin(r), 0.0, 0.0, math.cos(r)]
    return qmul(qmul(qy, qp), qr)

# ------------------------------------------------------------------ scene graph
root = node("meituan_drop_scene", rotation=[-math.sqrt(0.5), 0.0, 0.0, math.sqrt(0.5)], scale=[0.001, 0.001, 0.001], children=[])

# locker + ground (static), except the target door
door_name = TL.door["name"]
static = {}
door_parts = {}
for it in lJ["instances"]:
    if it["key"] not in lm:
        continue
    if door_name in it["group"]:
        door_parts.setdefault(it["color"], []).append(lm[it["key"]])      # local door coordinates, hinge applied by nodes
        continue
    static.setdefault(it["color"], []).append(placed(lm[it["key"]], it["M"]))
n_locker = node("locker_and_ground", mesh=mesh_from_buckets("locker_and_ground", static))
s = TL.door["sign"]; hinge = TL.door["hinge"]
n_door_mesh = node(f"{door_name}_panel", mesh=mesh_from_buckets(door_name, door_parts), translation=[0.0, -s * 150.0, 0.0])
n_hinge = node(f"{door_name}_hinge", translation=[float(v) for v in hinge], children=[n_door_mesh])

# drone: one merged mesh for everything that does not move relative to the frame, one node per prop
body, props = {}, []
for it in dJ["instances"]:
    if it["key"] not in dm:
        continue
    if it.get("anim") and it["anim"].get("type") == "spin":
        props.append(it); continue
    body.setdefault(it["color"], []).append(placed(dm[it["key"]], it["M"]))
n_body = node(f"{kind}_airframe", mesh=mesh_from_buckets(f"{kind}_airframe", body))
prop_mesh = {}
prop_nodes = []
for it in props:
    if it["key"] not in prop_mesh:
        prop_mesh[it["key"]] = mesh_from_buckets(it["key"].replace(":", "_"), {it["color"]: [dm[it["key"]]]})
    M = np.array(it["M"]); base = math.degrees(math.atan2(M[1, 0], M[0, 0]))
    n = node(it["name"], mesh=prop_mesh[it["key"]], translation=M[:3, 3].tolist(), rotation=quat_z(base))
    prop_nodes.append((n, base, it["anim"]["dir"]))
disc_nodes = []
if TAG == "gust":
    disc_mesh = mesh_from_buckets("prop_disc", disc_parts())
    for it in props:
        M = np.array(it["M"])
        disc_nodes.append(node(it["name"] + "_swept_disc", mesh=disc_mesh, translation=(M[:3, 3] + np.array([0.0, 0.0, 2.0])).tolist()))
n_drone = node(f"drone_{kind}", children=[n_body] + [p[0] for p in prop_nodes] + disc_nodes)
G.nodes[root].children = [n_locker, n_hinge, n_drone]

# ------------------------------------------------------------------ animation
fps_pose, fps_prop = 30, 90
tp = np.arange(0, DUR + 1e-9, 1 / fps_pose).astype(np.float32)
tq = np.arange(0, DUR + 1e-9, 1 / fps_prop).astype(np.float32)
samplers, channels = [], []

def add_track(node_i, path, times, values, vtype):
    a_t = add_acc(times, gl.FLOAT, gl.SCALAR, minmax=True)
    a_v = add_acc(np.asarray(values, np.float32), gl.FLOAT, vtype)
    samplers.append(gl.AnimationSampler(input=a_t, output=a_v, interpolation="LINEAR"))
    channels.append(gl.AnimationChannel(sampler=len(samplers) - 1, target=gl.AnimationChannelTarget(node=node_i, path=path)))

poses = [TL.pose(float(t)) for t in tp]
add_track(n_drone, "translation", tp, [p[0] for p in poses], gl.VEC3)
add_track(n_drone, "rotation", tp, [quat_ypr(p[1], p[2], p[3]) for p in poses], gl.VEC4)
add_track(n_hinge, "rotation", tp, [quat_z(-s * TL.door_angle(float(t))) for t in tp], gl.VEC4)
for (n, base, d) in prop_nodes:
    add_track(n, "rotation", tq, [quat_z(base + TL.prop_angle(float(t), d)) for t in tq], gl.VEC4)
G.animations = [gl.Animation(name=f"{kind}_{TAG}", samplers=samplers, channels=channels)]

G.buffers = [gl.Buffer(byteLength=len(blob))]
G.set_binary_blob(bytes(blob))
out = f"meituan_drop_{kind}_{TAG}.glb"
G.save_binary(out)
print(out, f"{len(blob) / 1e6:.1f} MB", len(G.nodes), "nodes", len(prop_nodes), "props")
