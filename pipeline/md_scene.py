"""Meituan-Drop: build one airframe, write its own files, then place it at the locker.

Usage: python md_scene.py quad|octo

Writes (prefix meituan_drop_<kind>_final):
  .step / _parts.csv / _summary.json / _meshes.npz / _instances.json   the drone alone
  _at_locker.step                                                       drone hovering at the open door, rod rail EMPTY
  locker_scene_meshes.npz / locker_scene_instances.json                 locker + ground for renders and the animation
  _scene.json                                                           stand-off, hold pose, hinge data, reach numbers
"""
import sys, json, math
import numpy as np
import cadquery as cq
import md_build as mb
from md_build import T, RZ, LOCKER, COL
from md_parts import box

kind = sys.argv[1]
B, af, drone = mb.write_drone_outputs(kind)
out = f"meituan_drop_{kind}_final"

# ------------------------------------------------------------------ where the drone has to hover
PROP_R = 127.0                       # Gemfan 1045: 254 mm diameter
DOOR_W = LOCKER["DOOR_W"]            # 300 mm, swings 90 deg toward the drone
CLEAR = 150.0                        # gap between the swung-open door edge and the nearest prop tip
INTO = 150.0                         # how far past the locker face the bag sits (compartment is 360 deep)
tip = max(af["RM"] * math.cos(math.radians(a)) for a in af["ANG"]) + PROP_R
stand = tip + DOOR_W + CLEAR         # drone centre to locker face
reach = stand + INTO                 # rod tip must get this far forward of the drone centre

lp = mb.locker_parts()
TARGET = (6, 1)                      # row 6 from the bottom (map row 4 from the top, a small 150 mm box), right column
r_t, c_t, yc_t, z0_t, h_t = next(o for o in lp["openings"] if (o[0], o[1]) == TARGET)
RAIL_Y, RAIL_Z = mb.RAIL_Y, mb.Z_BOT - 21.0      # empty rod guides: bore axis in drone coordinates
hold = (-stand, yc_t - RAIL_Y, z0_t + h_t / 2 - RAIL_Z)

# ------------------------------------------------------------------ locker as its own builder
S = mb.Builder("locker_scene")
S.reg("locker_body", lp["body"]); S.reg("locker_liners", lp["liners"]); S.reg("locker_plinth", lp["plinth"])
S.reg("locker_roof", lp["roof"]); S.reg("locker_fascia", lp["fascia"]); S.reg("locker_posts", lp["posts"]); S.reg("tag_plate", lp["tag_plate"])
S.place("locker/cabinet", "cabinet_shell_660x2040x400", "locker_body", T(0, 0, 0), "locker_body", mass=0, category="scene", source="draft from maps/locker_map_draft.json")
S.place("locker/cabinet", "compartment_liners", "locker_liners", T(0, 0, 0), "locker_dark", mass=0, category="scene")
S.place("locker/cabinet", "plinth", "locker_plinth", T(0, 0, 0), "locker_dark", mass=0, category="scene")
S.place("locker/roof", "roof_slab", "locker_roof", T(0, 0, 0), "locker_body", mass=0, category="scene")
S.place("locker/roof", "fascia", "locker_fascia", T(0, 0, 0), "locker_door", mass=0, category="scene")
S.place("locker/roof", "posts", "locker_posts", T(0, 0, 0), "locker_dark", mass=0, category="scene")
S.place("locker/cabinet", "apriltag_plate_150mm_id7", "tag_plate", T(0, 0, 0), "silk_white", mass=0, category="scene")
doors = []
for (r, c, yc, z0, h) in lp["openings"]:
    s = 1 if c == 1 else -1                       # hinge on the outer side of each column
    hy = yc + s * DOOR_W / 2
    open_deg = 90.0 if (r, c) == TARGET else 0.0
    dkey = S.reg(f"door_{h}", mb.locker_door(h))
    plate, led = mb.locker_door_trim(h)
    S.reg(f"door_plate_{h}", plate); S.reg(f"door_led_{h}", led)
    loc = T(0, hy, z0 - 7) * RZ(-s * open_deg) * T(0, -s * DOOR_W / 2, 0)
    name = f"door_r{r + 1}_c{c + 1}" + ("_OPEN_target" if (r, c) == TARGET else "")
    S.place(f"locker/doors/{name}", name, dkey, loc, "locker_door", mass=0, category="scene")
    S.place(f"locker/doors/{name}", name + "_number_plate", f"door_plate_{h}", loc, "silk_white", mass=0, category="scene")
    S.place(f"locker/doors/{name}", name + "_led", f"door_led_{h}", loc, "pcb_green" if (r, c) == TARGET else "locker_dark", mass=0, category="scene")
    doors.append({"name": name, "row": r, "col": c, "h": h, "hinge": [0.0, hy, z0 - 7], "sign": s, "open_deg": open_deg, "target": (r, c) == TARGET})
locker_root = S.finish()

# ------------------------------------------------------------------ the at-locker STEP (rod rail empty)
root = cq.Assembly(name=f"meituan_drop_{kind}_at_locker")
root.add(drone, name=f"drone_{kind}_hovering", loc=T(*hold))
root.add(locker_root, name="meituan_locker")
root.export(out + "_at_locker.step")

# ------------------------------------------------------------------ meshes for renders / animation
G = mb.Builder("ground")
G.reg("ground", box(7000, 5000, 20, -2600, 0, -20, centered=(True, True, False)))
G.place("scene_ground", "ground_slab", "ground", T(0, 0, 0), "ground", mass=0, category="scene")
for k, v in G.shapes.items():
    S.shapes[k] = v
S.inst += G.inst
mb.export_meshes(S.shapes, "locker_scene")
json.dump({"instances": S.inst, "colors": COL}, open("locker_scene_instances.json", "w"))
json.dump({"kind": kind, "front_prop_tip_mm": round(tip, 2), "door_w_mm": DOOR_W, "clearance_mm": CLEAR, "stand_off_mm": round(stand, 2),
           "reach_needed_mm": round(reach, 2), "rod_ordered_mm": 900.0, "hold_xyz_mm": [round(v, 2) for v in hold],
           "target": {"row_from_bottom": r_t + 1, "col": c_t + 1, "opening_z0_mm": z0_t, "opening_h_mm": h_t, "yc_mm": yc_t},
           "rail_axis_drone_mm": [RAIL_Y, RAIL_Z], "doors": doors}, open(out + "_scene.json", "w"), indent=1)
print(f"{kind}: stand-off {stand:.0f} mm, reach needed {reach:.0f} mm, hold {tuple(round(v) for v in hold)}")
