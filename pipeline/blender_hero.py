"""Studio stills of one airframe (Cycles), plus 2D label anchors for the labelled figure.

blender -b -P blender_hero.py -- <quad|octo>
Writes hero_<kind>_<view>.png and hero_<kind>_<view>_labels.json
"""
import sys, os, math, json, csv
import bpy
from mathutils import Vector, Matrix
from bpy_extras.object_utils import world_to_camera_view

HERE = os.path.dirname(os.path.abspath(__file__))
kind = sys.argv[sys.argv.index("--") + 1]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = 30
bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, f"meituan_drop_{kind}_locker_demo.glb"))

# keep only the drone, parked on a studio floor with its skids touching it
for ob in list(bpy.data.objects):
    if ob.name.startswith(("locker_and_ground", "door_")):
        bpy.data.objects.remove(ob, do_unlink=True)
drone = bpy.data.objects[f"drone_{kind}"]
for ob in bpy.data.objects:
    if ob.animation_data:
        ob.animation_data_clear()
GEAR_BOTTOM = 14 + 230 + 2 + 6          # mm below the frame centre
CONV = Matrix.Rotation(math.radians(90), 4, "X")       # glTF (our Z-up mm data read as Y-up) -> Blender
def place_drone(z_mm):
    """Put the drone level at (0, 0, z_mm) in metres; undo the importer's axis change on the drone's own data."""
    drone.matrix_world = Matrix.Translation((0, 0, z_mm / 1000)) @ Matrix.Scale(0.001, 4) @ CONV.inverted()
    bpy.context.view_layer.update()
place_drone(GEAR_BOTTOM)
bpy.context.view_layer.update()

def bsdf(m):
    return next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
def setin(b, names, val):
    for n in names:
        if n in b.inputs:
            b.inputs[n].default_value = val; return
for m in bpy.data.materials:
    if not m.node_tree:
        continue
    b = bsdf(m); n = m.name
    if n == "carbon":
        nt = m.node_tree; tc = nt.nodes.new("ShaderNodeTexCoord"); ck = nt.nodes.new("ShaderNodeTexChecker"); ck.inputs["Scale"].default_value = 900
        ck.inputs["Color1"].default_value = (0.010, 0.010, 0.012, 1); ck.inputs["Color2"].default_value = (0.034, 0.034, 0.038, 1)
        nt.links.new(tc.outputs["Object"], ck.inputs["Vector"]); nt.links.new(ck.outputs["Color"], b.inputs["Base Color"])
        setin(b, ["Roughness"], 0.3); setin(b, ["Coat Weight"], 0.8); setin(b, ["Coat Roughness"], 0.05)
    elif n in ("canopy", "xt60_yellow"):
        setin(b, ["Roughness"], 0.28); setin(b, ["Coat Weight"], 0.4)
    elif n in ("window", "lens_glass"):
        setin(b, ["Roughness"], 0.03); setin(b, ["Coat Weight"], 1.0)
    elif n == "petg_cf":
        setin(b, ["Roughness"], 0.8)

# studio: floor + cyclorama, soft key, rim and fill
bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, 0)); floor = bpy.context.active_object
fm = bpy.data.materials.new("studio"); floor.data.materials.append(fm)
fm.node_tree if fm.node_tree else None
b = fm.node_tree.nodes.get("Principled BSDF") if fm.node_tree else None
if b is None:
    fm.use_nodes = True; b = fm.node_tree.nodes["Principled BSDF"]
b.inputs["Base Color"].default_value = (0.50, 0.51, 0.53, 1); b.inputs["Roughness"].default_value = 0.55
w = bpy.data.worlds.new("w"); sc.world = w
if w.node_tree is None:
    w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.92, 0.93, 0.95, 1); w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.22
def area(name, loc, rot, energy, size):
    L = bpy.data.objects.new(name, bpy.data.lights.new(name, "AREA")); sc.collection.objects.link(L)
    L.data.energy = energy; L.data.size = size; L.location = loc; L.rotation_euler = [math.radians(a) for a in rot]
S = 1.0 if kind == "quad" else 1.6
area("key", (2.2 * S, -2.4 * S, 3.0 * S), (40, 0, 42), 420 * S * S, 2.5 * S)
area("rim", (-2.6 * S, 2.0 * S, 2.2 * S), (60, 0, -130), 260 * S * S, 2.0 * S)
area("fill", (-1.5 * S, -3.0 * S, 1.0 * S), (75, 0, -25), 110 * S * S, 3.0 * S)

sc.render.engine = "CYCLES"
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for dev in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = dev; break
        except TypeError:
            continue
    prefs.get_devices()
    for d in prefs.devices:
        d.use = True
    sc.cycles.device = "GPU"
except Exception as e:
    print("GPU setup failed:", e)
sc.cycles.samples = 160; sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = 2400, 1500
sc.view_settings.view_transform = "Standard"
try:
    sc.view_settings.look = "Medium High Contrast"
except Exception:
    pass
sc.view_settings.exposure = -0.35

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.lens = 50
tgt = bpy.data.objects.new("tgt", None); sc.collection.objects.link(tgt)
con = cam.constraints.new("TRACK_TO"); con.target = tgt; con.track_axis = "TRACK_NEGATIVE_Z"; con.up_axis = "UP_Y"

# label anchors: part CG in drone coordinates (mm) -> world -> image
rows = list(csv.DictReader(open(os.path.join(HERE, f"meituan_drop_{kind}_final_parts.csv"), encoding="utf-8")))
def anchor(pred):
    pts = [(float(r["x"]), float(r["y"]), float(r["z"])) for r in rows if pred(r)]
    return pts
QUADLIKE = kind.startswith("quad")
NEAR, NEAR2 = (4, 3) if QUADLIKE else (8, 7)
LABELS = [
    ("Printed canopy, PETG 1.6 mm, quarter-turn latches", lambda r: r["part"] == "canopy_shell", "first"),
    ("GPS + compass (HFK-C1) on a folding 10 mm CF mast", lambda r: r["part"] == "gps_dome_cover", "first"),
    ("SunnySky X2216 III KV880 motor", lambda r: r["part"] == f"motor_{NEAR2}_bell", "first"),
    ("Gemfan 1045 prop", lambda r: r["part"].startswith(f"prop_{NEAR}_"), "first"),
    ("LittleBee 30A ESC in a printed pod", lambda r: r["part"] == f"arm_{NEAR}_esc_pod", "first"),
    ("Motor mount: saddle, cap, plate (PETG-CF)", lambda r: r["part"] == f"arm_{NEAR}_mount_cap", "first"),
    ("Arm clamp, 4 x M3 through both plates", lambda r: r["part"] == f"arm_{NEAR2}_clamp_upper", "first"),
    ("20/18 mm 3K carbon arm", lambda r: r["part"] == f"arm_{NEAR2}_tube_CF20x18", "first"),
    ("Landing-gear socket v2 (FEA-revised)", lambda r: r["part"] == "gear_socket_2", "first"),
    ("Skid T-joint + TPU foot", lambda r: r["part"] == "gear_tjoint_2", "first"),
    ("Nose: forward TF-Luna lidar + XIAO camera", lambda r: r["part"] == "nose_window_PC", "first"),
    ("Upward TF-Luna under the top window", lambda r: r["part"] == "top_window_PC", "first"),
]
if kind == "quad8k":
    LABELS[0] = ("Canopy 80 mm tall (was 60) to clear the pack", lambda r: r["part"] == "canopy_shell", "first")
    LABELS.append(("CNHL 8000 mAh 4S hard case, crosswise, 2 straps", lambda r: r["part"] == "battery_hard_case_cells", "first"))
UNDER = [
    ("Winch (N20) with hook funnel", lambda r: r["part"] == "winch_housing", "first"),
    ("Rod rail: 3 guides, rod left out (redesign)", lambda r: r["part"] == "rod_rail_with_empty_guides", "first"),
    ("Optical flow + rangefinder MTF-01P", lambda r: r["part"] == "flow_pod", "first"),
    ("Side ToF (VL53L1X) pod", lambda r: r["part"] == "tof_pod_R", "first"),
    ("Landing-gear socket v2, 4 brass inserts", lambda r: r["part"] == "gear_socket_2", "first"),
    ("12/10 mm CF leg and skid", lambda r: r["part"].startswith("skid_R"), "first"),
]
M = drone.matrix_world
def project(pts):
    M = drone.matrix_world
    out = []
    for p in pts[:1]:
        co = world_to_camera_view(sc, cam, M @ (CONV @ Vector(p)))
        out.append((co.x, 1 - co.y, co.z))
    return out

def shoot(view, cam_mm, tgt_mm, labels, xray=False, lens=50):
    if ONLY and view not in ONLY:
        return
    cam.location = [v / 1000 for v in cam_mm]; tgt.location = [v / 1000 for v in tgt_mm]; cam.data.lens = lens
    for m in bpy.data.materials:
        if m.name == "canopy" and m.node_tree:
            b = bsdf(m); setin(b, ["Alpha"], 0.16 if xray else 1.0)
            try:
                m.surface_render_method = "BLENDED" if xray else "DITHERED"
            except Exception:
                pass
    bpy.context.view_layer.update()
    sc.render.filepath = os.path.join(HERE, f"hero_{kind}_{view}.png")
    bpy.ops.render.render(write_still=True)
    lab = []
    for (text, pred, _) in labels:
        pts = anchor(pred)
        if pts:
            lab.append({"text": text, "uv": project(pts)[0]})
    json.dump({"size": [sc.render.resolution_x, sc.render.resolution_y], "labels": lab}, open(os.path.join(HERE, f"hero_{kind}_{view}_labels.json"), "w"), indent=1)

R = 1.0 if QUADLIKE else 1.75
ONLY = sys.argv[sys.argv.index("--") + 2:] if len(sys.argv) > sys.argv.index("--") + 2 else None
z0 = GEAR_BOTTOM
shoot("iso", (1500 * R, -1700 * R, z0 + 1100 * R), (0, 0, z0 - 90), [], lens=58)
if QUADLIKE:                                           # side view through the translucent canopy, same camera for both quads
    shoot("side", (0, -2600, z0 + 120), (0, 0, z0 + 60), [], xray=True, lens=110)
shoot("rear", (-1600 * R, 1500 * R, z0 + 900 * R), (0, 0, z0 - 90), [], lens=58)
shoot("xray", (1250 * R, -1450 * R, z0 + 1050 * R), (0, 0, z0 - 60), LABELS, xray=True, lens=52)
place_drone(z0 + 1100 * R)
w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.6
shoot("under", (1000 * R, -1350 * R, 250), (0, 0, z0 + 1100 * R - 60), UNDER, lens=45)
print("hero done")
