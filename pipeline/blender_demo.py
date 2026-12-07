"""Blender scene for the Meituan-Drop locker demo.

blender -b -P blender_demo.py -- <quad|octo> <mode> [frames...]
  mode = setup   : build and save meituan_drop_<kind>_locker_demo.blend
  mode = stills  : also render the listed frames to check_<kind>_<frame>.png
  mode = anim    : also render every frame to frames_<kind>/####.png
  mode = hero    : Cycles stills of the drone alone (iso / no-canopy) for the report
"""
import sys, os, math
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import importlib
_tl = importlib.import_module(os.environ.get("MD_TIMELINE", "anim_timeline")); Timeline, DUR, FPS = _tl.Timeline, _tl.DUR, _tl.FPS
TAG = os.environ.get("MD_TAG", "locker_demo")

argv = sys.argv[sys.argv.index("--") + 1:]
kind, mode = argv[0], argv[1]
frames = [int(f) for f in argv[2:]]
pre = os.path.join(HERE, f"meituan_drop_{kind}_final")
TL = Timeline(pre + "_scene.json")

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = FPS; sc.render.fps_base = 1.0          # set BEFORE import: glTF seconds -> frames uses this
bpy.ops.import_scene.gltf(filepath=os.path.join(HERE, f"meituan_drop_{kind}_{TAG}.glb"))

# ------------------------------------------------------------------ materials
def bsdf(mat):
    mat.use_nodes = True
    return next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")

def setin(b, names, val):
    for n in names:
        if n in b.inputs:
            b.inputs[n].default_value = val
            return

def carbon_weave(mat, scale=900.0):
    nt = mat.node_tree; b = bsdf(mat)
    tc = nt.nodes.new("ShaderNodeTexCoord"); ck = nt.nodes.new("ShaderNodeTexChecker"); ck.inputs["Scale"].default_value = scale
    ck.inputs["Color1"].default_value = (0.010, 0.010, 0.012, 1); ck.inputs["Color2"].default_value = (0.032, 0.032, 0.036, 1)
    nt.links.new(tc.outputs["Object"], ck.inputs["Vector"]); nt.links.new(ck.outputs["Color"], b.inputs["Base Color"])
    setin(b, ["Roughness"], 0.32); setin(b, ["Coat Weight", "Clearcoat"], 0.8); setin(b, ["Coat Roughness"], 0.06)

def concrete(mat):
    nt = mat.node_tree; b = bsdf(mat)
    tc = nt.nodes.new("ShaderNodeTexCoord"); nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 0.6
    nz.inputs["Detail"].default_value = 6.0
    ramp = nt.nodes.new("ShaderNodeValToRGB"); ramp.color_ramp.elements[0].color = (0.34, 0.33, 0.31, 1); ramp.color_ramp.elements[1].color = (0.46, 0.45, 0.42, 1)
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.02
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"]); nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"]); nt.links.new(nz.outputs["Fac"], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    setin(b, ["Roughness"], 0.92)

for m in bpy.data.materials:
    if not m.use_nodes:
        continue
    b = bsdf(m); n = m.name
    if n == "carbon":
        carbon_weave(m)
    elif n == "ground":
        concrete(m)
    elif n in ("canopy", "locker_door", "xt60_yellow"):
        setin(b, ["Roughness"], 0.30); setin(b, ["Coat Weight", "Clearcoat"], 0.35)
    elif n in ("window", "lens_glass"):
        setin(b, ["Roughness"], 0.04); setin(b, ["Coat Weight", "Clearcoat"], 1.0)
    elif n == "petg_cf":
        setin(b, ["Roughness"], 0.78)
    elif n == "locker_body":
        setin(b, ["Roughness"], 0.42)

# ------------------------------------------------------------------ world, lights
w = bpy.data.worlds.new("sky"); sc.world = w; w.use_nodes = True
nt = w.node_tree; bg = nt.nodes["Background"]
tc = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ"); ramp = nt.nodes.new("ShaderNodeValToRGB")
nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"]); nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
ramp.color_ramp.elements[0].position = 0.0; ramp.color_ramp.elements[0].color = (0.86, 0.89, 0.93, 1)      # horizon haze
ramp.color_ramp.elements[1].position = 0.55; ramp.color_ramp.elements[1].color = (0.30, 0.47, 0.75, 1)     # zenith blue
nt.links.new(ramp.outputs["Color"], bg.inputs["Color"]); bg.inputs["Strength"].default_value = 0.9

# endless ground under the 7 x 5 m slab from the CAD scene
bpy.ops.mesh.primitive_plane_add(size=400, location=(0, 0, -0.003))
gp = bpy.context.active_object; gp.name = "ground_far"
gmat = next((m for m in bpy.data.materials if m.name == "ground"), None)
if gmat:
    gp.data.materials.append(gmat)
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sc.collection.objects.link(sun)
sun.data.energy = 2.4; sun.data.angle = math.radians(2.5)
sun.rotation_euler = (math.radians(48), math.radians(0), math.radians(-35))
fill = bpy.data.objects.new("fill", bpy.data.lights.new("fill", "AREA")); sc.collection.objects.link(fill)
fill.data.energy = 500; fill.data.size = 4.0
H = [v / 1000 for v in TL.H]
fill.location = (H[0] - 3.0, H[1] - 3.5, H[2] + 2.5); fill.rotation_euler = (math.radians(55), 0, math.radians(-40))

# ------------------------------------------------------------------ camera with a moving look-at target
cam = bpy.data.objects.new("camera", bpy.data.cameras.new("camera")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.lens = 32; cam.data.clip_start = 0.05; cam.data.clip_end = 200
tgt = bpy.data.objects.new("camera_target", None); sc.collection.objects.link(tgt)
con = cam.constraints.new("TRACK_TO"); con.target = tgt; con.track_axis = "TRACK_NEGATIVE_Z"; con.up_axis = "UP_Y"
nfr = int(DUR * FPS)
for f in list(range(0, nfr, 3)) + [nfr - 1]:
    t = f / FPS
    c, l = TL.camera(t)
    cam.location = [v / 1000 for v in c]; cam.keyframe_insert("location", frame=f)
    tgt.location = [v / 1000 for v in l]; tgt.keyframe_insert("location", frame=f)

sc.frame_start, sc.frame_end = 0, nfr - 1
sc.render.fps = FPS
sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
    try:
        sc.render.engine = eng; break
    except TypeError:
        continue
try:
    sc.eevee.taa_render_samples = 48
    sc.eevee.use_shadows = True
except Exception:
    pass
try:
    sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.45
except Exception:
    pass
try:
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Punchy"
except Exception:
    pass
sc.render.image_settings.file_format = "PNG"

# play the glTF animation over the whole range
for ob in bpy.data.objects:
    if ob.animation_data and ob.animation_data.action:
        print("action", ob.name, tuple(ob.animation_data.action.frame_range))
blend = os.path.join(HERE, f"meituan_drop_{kind}_{TAG}.blend")
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=blend, compress=True)
print("saved", blend)

if mode == "stills":
    for f in frames:
        sc.frame_set(f); sc.render.filepath = os.path.join(HERE, f"check_{kind}{'' if TAG == 'locker_demo' else '_' + TAG}_{f:04d}.png")
        bpy.ops.render.render(write_still=True)
elif mode == "anim":
    fdir = f"frames_{kind}" if TAG == "locker_demo" else f"frames_{kind}_{TAG}"
    os.makedirs(os.path.join(HERE, fdir), exist_ok=True)
    sc.render.filepath = os.path.join(HERE, fdir, "")
    if frames:
        sc.frame_start, sc.frame_end = frames[0], frames[1]
    bpy.ops.render.render(animation=True)
print("done", mode)
