"""Meituan-Drop airframe CAD (CadQuery).  Units: mm, g.  Axes: X forward, Y left, Z up.

Parts follow the 'Parts (Best Quality)' tab of the timeline sheet as of 27 Nov 2026:
octo, 1.2 m motor-to-motor (r = 600 mm), 20 mm 3K carbon arms, 8x SunnySky X2216 III KV880,
8x LittleBee-Spring 30A, Gemfan 1045, MicoAir743 V2, HFK-C1 M10 GPS, Gens Ace 4S 5200 (132x46x33),
MTF-01P, 2x TF-Luna, 2x VL53L1X, BETAFPV ELRS Lite, XIAO ESP32S3 Sense, 200 A Hall sensor + UBEC + PDB,
nested 12/10 mm carbon rod with MG90S hook servo and CR-servo slide, N20 winch with TB6612.
Run with:  python drone_cad.py  [--arms 8 --radius 600 --rod 900 --out name]
"""
import argparse, csv, json, math
import cadquery as cq

ap = argparse.ArgumentParser()
ap.add_argument("--arms", type=int, default=8)
ap.add_argument("--radius", type=float, default=600.0)   # motor axis distance from centre
ap.add_argument("--rod", type=float, default=900.0)      # rod tip distance from centre (extended)
ap.add_argument("--battery", default="gensace")          # gensace | tcb
ap.add_argument("--out", default="meituan_drop_octo")
ap.add_argument("--scene", default="")                   # "locker" adds the locker
ap.add_argument("--render", action="store_true")         # write PNG views instead of files
args = ap.parse_args()

N, RM = args.arms, args.radius
# ------------------------------------------------------------------ materials (g/mm^3)
CF = 1.60e-3          # carbon fibre laminate / 3K tube
PETG_EFF = 1.27e-3 * 0.55   # printed PETG at ~40% infill + 3 walls
AL = 2.70e-3
# ------------------------------------------------------------------ colours
C = {
    "carbon": cq.Color(0.08, 0.08, 0.09), "petg": cq.Color(0.95, 0.45, 0.10), "alu": cq.Color(0.72, 0.73, 0.76),
    "motor_bell": cq.Color(0.15, 0.15, 0.17), "motor_base": cq.Color(0.62, 0.64, 0.68), "copper": cq.Color(0.72, 0.45, 0.20),
    "prop_cw": cq.Color(0.12, 0.12, 0.13), "prop_ccw": cq.Color(0.55, 0.57, 0.60), "pcb_blue": cq.Color(0.10, 0.25, 0.65),
    "pcb_black": cq.Color(0.06, 0.06, 0.07), "pcb_green": cq.Color(0.05, 0.45, 0.20), "shrink": cq.Color(0.20, 0.35, 0.80),
    "battery": cq.Color(0.80, 0.10, 0.12), "label": cq.Color(0.95, 0.95, 0.95), "red_wire": cq.Color(0.80, 0.05, 0.05),
    "blk_wire": cq.Color(0.10, 0.10, 0.10), "servo": cq.Color(0.15, 0.25, 0.70), "yellow": cq.Color(0.95, 0.80, 0.10),
    "white": cq.Color(0.93, 0.93, 0.93), "lens": cq.Color(0.10, 0.10, 0.25), "line": cq.Color(0.98, 0.98, 0.60),
    "locker": cq.Color(0.85, 0.86, 0.88), "door": cq.Color(0.98, 0.80, 0.15), "glass": cq.Color(0.6, 0.8, 0.9),
}

BOM = []          # rows: name, qty, mass_each, x, y, z (CG), source
assy = cq.Assembly(name=args.out)

def add(shape, name, color, mass=None, density=None, source="", parent=None, loc=None):
    """Add a part; mass either given (g) or density x volume. Records CG for the roll-up."""
    target = parent if parent is not None else assy
    if density is not None:
        vol = shape.val().Volume() if isinstance(shape, cq.Workplane) else shape.Volume()
        mass = vol * density
    s = shape.val() if isinstance(shape, cq.Workplane) else shape
    cg = s.Center()
    BOM.append({"part": name, "mass_g": round(mass or 0, 1), "x": round(cg.x, 1), "y": round(cg.y, 1), "z": round(cg.z, 1), "source": source})
    target.add(shape, name=name, color=color, loc=loc)

def rot(shape, deg, axis=(0, 0, 1), origin=(0, 0, 0)):
    return shape.rotate(origin, (origin[0] + axis[0], origin[1] + axis[1], origin[2] + axis[2]), deg)

def box(l, w, h, x=0, y=0, z=0, centered=(True, True, True)):
    return cq.Workplane("XY").box(l, w, h, centered=centered).translate((x, y, z))

def cyl(d, h, x=0, y=0, z=0, axis="Z"):
    wp = {"Z": "XY", "X": "YZ", "Y": "XZ"}[axis]
    s = cq.Workplane(wp).circle(d / 2).extrude(h)
    if axis == "Y":
        s = s.mirror("XZ") if False else s
    return s.translate((x, y, z))

def tube(od, idd, length, axis="X"):
    wp = {"Z": "XY", "X": "YZ", "Y": "XZ"}[axis]
    return cq.Workplane(wp).circle(od / 2).circle(idd / 2).extrude(length)

# ================================================================== geometry constants
PLATE_T = 2.0                  # carbon centre plates
TUBE_OD, TUBE_ID = 20.0, 18.0
GAP = 24.0                     # clear gap between plates (tube + clamp)
Z_BOT = -GAP / 2 - PLATE_T     # bottom face of bottom plate
Z_TOP = GAP / 2 + PLATE_T      # top face of top plate
PLATE_R = 135.0                # octagon circumradius
ARM_IN, ARM_TIP = 70.0, RM + 18.0
ARM_ANG = [22.5 + 45 * k for k in range(8)] if N == 8 else ([45 + 90 * k for k in range(4)] if N == 4 else [30 + 60 * k for k in range(6)])

# ================================================================== frame
frame = cq.Assembly(name="frame")
def plate(z0):
    oct_pts = [(PLATE_R * math.cos(math.radians(22.5 + 45 * k)), PLATE_R * math.sin(math.radians(22.5 + 45 * k))) for k in range(8)]
    p = cq.Workplane("XY").polyline(oct_pts).close().extrude(PLATE_T)
    # lightening: 8 slots between arms + central hole pattern
    mids = [(ARM_ANG[k] + ARM_ANG[(k + 1) % N] + (360 if k == N - 1 else 0)) / 2 for k in range(N)]
    for ang_d in mids:
        a = math.radians(ang_d)
        p = p.cut(cq.Workplane("XY").slot2D(46, 16, ang_d).extrude(PLATE_T).translate((88 * math.cos(a), 88 * math.sin(a), 0)))
    for ang_d in ARM_ANG:      # holes inside the arm roots
        a = math.radians(ang_d)
        p = p.cut(cq.Workplane("XY").circle(11).extrude(PLATE_T).translate((48 * math.cos(a), 48 * math.sin(a), 0)))
    p = p.cut(cq.Workplane("XY").pushPoints([(x, y) for x in (-15.25, 15.25) for y in (-15.25, 15.25)]).circle(1.6).extrude(PLATE_T))
    p = p.cut(cq.Workplane("XY").pushPoints([(x, y) for x in (-55, 55) for y in (-30, 30)]).rect(20, 4).extrude(PLATE_T))  # strap slots
    return p.translate((0, 0, z0))

add(plate(GAP / 2), "top_plate_CF2mm", C["carbon"], density=CF, source="DIY octo frame: 2 centre plates (~60 RMB), 2 mm CF, 270 mm octagon", parent=frame)
add(plate(-GAP / 2 - PLATE_T), "bottom_plate_CF2mm", C["carbon"], density=CF, source="DIY octo frame centre plate", parent=frame)
for i, ang in enumerate(ARM_ANG):
    arm = tube(TUBE_OD, TUBE_ID, ARM_TIP - ARM_IN).translate((ARM_IN, 0, 0))
    add(rot(arm, ang), f"arm_{i+1}_CF20x18", C["carbon"], density=CF, source="20 mm 3K carbon tube, 20/18 mm (frame line, 8 arms ~110 RMB)", parent=frame)
    # printed two-piece clamp block between the plates
    blk = box(44, 30, GAP, 102, 0, 0).cut(cyl(TUBE_OD + 0.4, 44, 80, 0, 0, axis="X"))
    blk = blk.cut(cq.Workplane("XY").pushPoints([(90, 10), (90, -10), (114, 10), (114, -10)]).circle(1.6).extrude(GAP).translate((0, 0, -GAP / 2)))
    add(rot(blk, ang), f"arm_clamp_{i+1}_PETG", C["petg"], density=PETG_EFF, source="Printed PETG clamp, M3 through both plates", parent=frame)
    # motor mount at the tip: saddle clamp + flat plate with 16/19 mm pattern
    saddle = box(36, 30, 18, RM, 0, 0).cut(cyl(TUBE_OD + 0.3, 40, RM - 20, 0, 0, axis="X"))
    mplate = box(42, 42, 4, RM, 0, TUBE_OD / 2 + 2)
    mplate = mplate.cut(cyl(9, 4, RM, 0, TUBE_OD / 2, axis="Z"))
    holes = [(RM + 8 * math.cos(math.radians(a)), 8 * math.sin(math.radians(a))) for a in (0, 180)] + \
            [(RM + 9.5 * math.cos(math.radians(a)), 9.5 * math.sin(math.radians(a))) for a in (90, 270)]
    mplate = mplate.cut(cq.Workplane("XY").pushPoints(holes).circle(1.6).extrude(4).translate((0, 0, TUBE_OD / 2)))
    add(rot(saddle.union(mplate), ang), f"motor_mount_{i+1}_PETG", C["petg"], density=PETG_EFF, source="Printed PETG motor mount, X2216 16/19 mm M3 pattern (verify on motor)", parent=frame)
assy.add(frame, name="frame")

# ================================================================== propulsion
def motor_shape():
    base = cyl(28, 4.5, 0, 0, 0)
    base = base.cut(cq.Workplane("XY").pushPoints([(8, 0), (-8, 0), (0, 9.5), (0, -9.5)]).circle(1.5).extrude(4.5))
    for a in range(0, 360, 60):
        base = base.cut(cyl(5, 4.5, 10.5 * math.cos(math.radians(a + 30)), 10.5 * math.sin(math.radians(a + 30)), 0))
    stator_gap = cyl(26, 1.0, 0, 0, 4.5)
    bell = cyl(27.7, 22.0, 0, 0, 5.5)
    bell = bell.cut(cyl(25.5, 20.0, 0, 0, 5.5))                         # hollow can
    for a in range(0, 360, 45):                                         # top vents
        bell = bell.cut(cq.Workplane("XY").slot2D(7, 3.2, a).extrude(2).translate((8.5 * math.cos(math.radians(a)), 8.5 * math.sin(math.radians(a)), 25.5)))
    stator = cyl(22, 16, 0, 0, 6.5)
    shaft = cyl(3.175, 8, 0, 0, 27.5)
    collet = cyl(8, 6.5, 0, 0, 27.5).union(cyl(5, 9, 0, 0, 34))         # prop collet adapter, M5 thread
    return base.union(stator_gap), bell, stator, shaft.union(collet)

def blade_sections(direction=1):
    """Gemfan 1045: D = 254 mm, P = 4.5 in = 114.3 mm. Twist = geometric pitch angle atan(P / 2 pi r)."""
    P = 114.3
    stations = [8, 18, 30, 45, 62, 80, 98, 112, 122, 127]
    chord = [12, 19, 22, 21.5, 20, 18, 15.5, 12.5, 9, 4]
    secs = []
    for r, c in zip(stations, chord):
        th = math.atan(P / (2 * math.pi * r))
        t = c * (0.16 if r < 20 else (0.11 if r < 60 else 0.08))
        # flat-bottomed Clark-Y-like section, leading edge at u = +c/3
        us = [1 / 3, 0.30, 0.20, 0.05, -0.15, -0.40, -2 / 3]
        top = [(u * c, t * (0.15 + 0.85 * math.sin(math.pi * (1 / 3 - u) / 1.0) ** 0.8)) for u in us]
        bot = [(u * c, -t * 0.12 * math.sin(math.pi * (1 / 3 - u))) for u in reversed(us[1:-1])]
        pts2 = top + bot
        pts3 = []
        for (u, v) in pts2:
            x = direction * (u * math.cos(th) - v * math.sin(th))
            z = u * math.sin(th) + v * math.cos(th)
            pts3.append(cq.Vector(x, r, z))
        secs.append(cq.Wire.makePolygon(pts3 + [pts3[0]]))
    return secs

def prop_shape(direction=1):
    blade = cq.Solid.makeLoft(blade_sections(direction), True)
    hub = cq.Workplane("XY").circle(7).extrude(8).translate((0, 0, -4))
    hub = hub.cut(cq.Workplane("XY").circle(2.6).extrude(8).translate((0, 0, -4)))
    p = hub.union(cq.Workplane().add(blade)).union(cq.Workplane().add(blade).rotate((0, 0, 0), (0, 0, 1), 180))
    return p

PROP_Z = TUBE_OD / 2 + 4 + 34 + 4          # prop mid-plane above arm axis
props_cache = {1: prop_shape(1), -1: prop_shape(-1)}
mot_parts = motor_shape()
prop_mass_each = 13.0
for i, ang in enumerate(ARM_ANG):
    a = math.radians(ang)
    mx, my = RM * math.cos(a), RM * math.sin(a)
    z0 = TUBE_OD / 2 + 4
    base, bell, stator, shaft = [p.translate((mx, my, z0)) for p in mot_parts]
    m = cq.Assembly(name=f"motor_{i+1}")
    add(base, f"motor_{i+1}_base", C["motor_base"], mass=9.0, parent=m, source="SunnySky X2216 III KV880, 67.5 g total (readymaderc); bell 27.7 mm, body 34 mm")
    add(stator, f"motor_{i+1}_stator", C["copper"], mass=30.0, parent=m)
    add(bell, f"motor_{i+1}_bell", C["motor_bell"], mass=24.5, parent=m)
    add(shaft, f"motor_{i+1}_shaft_collet", C["alu"], mass=4.0, parent=m)
    assy.add(m, name=f"motor_{i+1}")
    d = 1 if i % 2 == 0 else -1
    pr = props_cache[d].rotate((0, 0, 0), (0, 0, 1), 30 * i).translate((mx, my, PROP_Z))
    add(pr, f"prop_{i+1}_{'CCW' if d == 1 else 'CW'}", C["prop_ccw" if d == 1 else "prop_cw"], mass=prop_mass_each,
        source="Gemfan 1045 glass-fibre nylon, 254 mm, pitch 114 mm; mass ~13 g (estimate)")
    # ESC under the arm at 45% radius, with motor wires along the arm
    er = (0.45 if N == 8 else 0.62) * RM
    esc = box(45, 22, 7, er, 0, -TUBE_OD / 2 - 3.5)
    add(rot(esc, ang), f"esc_{i+1}_LittleBee30A", C["shrink"], mass=15.0, source="LittleBee-Spring 30A BLHeli_S in shrink, ~45x22x7 mm, ~15 g with wires (estimate)")
    w = cyl(4, RM - er - 30, er + 22, 0, -TUBE_OD / 2 - 2, axis="X")
    add(rot(w, ang), f"motor_wires_{i+1}", C["blk_wire"], mass=6.0, source="3x 18 AWG motor leads (estimate)")
    w2 = cyl(5, er - 22 - 80, 80, 0, -TUBE_OD / 2 - 2.5, axis="X")
    add(rot(w2, ang), f"esc_power_lead_{i+1}", C["red_wire"], mass=7.0, source="14 AWG pair to PDB (estimate)")

# ================================================================== avionics (between plates and on top)
av = cq.Assembly(name="avionics")
fc = box(36, 36, 1.6, 0, 0, -2).union(box(20, 20, 3, 0, 0, 0.8)).union(box(8, 30, 2.5, -12, 0, 0.6))
fc = fc.cut(cq.Workplane("XY").pushPoints([(x, y) for x in (-15.25, 15.25) for y in (-15.25, 15.25)]).circle(2).extrude(5).translate((0, 0, -3)))
add(fc.translate((0, 0, 3)), "FC_MicoAir743v2", C["pcb_black"], mass=10.0, parent=av, source="MicoAir743 V2: 36x36x8 mm, 30.5 mm pattern, 10 g (micoair.com manual)")
for x in (-15.25, 15.25):
    for y in (-15.25, 15.25):
        add(cyl(5, 6, x, y, -3 - 6 + 3), f"FC_softmount_{'p' if x > 0 else 'n'}{'p' if y > 0 else 'n'}", C["petg"], mass=0.5, parent=av)
pdb = box(60, 60, 1.6, 0, 0, -GAP / 2 + 2)
for k in range(8):
    a = math.radians(22.5 + 45 * k)
    pdb = pdb.union(box(8, 5, 0.4, 24 * math.cos(a), 24 * math.sin(a), -GAP / 2 + 3))
add(pdb, "PDB_8way", C["pcb_green"], mass=25.0, parent=av, source="8-way PDB ~40 RMB (part of power line), 60x60 mm (estimate)")
add(box(45, 25, 14, -95, 0, Z_TOP + 7), "current_sensor_200A_hall", C["pcb_blue"], mass=20.0, parent=av, source="200 A Hall current sensor APM/PIX4 (Taobao 39.20), ~45x25x14 mm (estimate)")
add(box(30, 18, 8, -95, 32, Z_TOP + 4), "UBEC_5V3A", C["shrink"], mass=10.0, parent=av, source="5 V / 3 A UBEC (~18 RMB), estimate")
# battery on top, strapped
batt_l, batt_w, batt_h, batt_m = (132, 46, 33, 420.0) if args.battery == "gensace" else (135, 43, 36, 500.0)
add(box(batt_l, batt_w, batt_h, 5, 0, Z_TOP + 2 + batt_h / 2), "battery_4S_5200", C["battery"], mass=batt_m, parent=av,
    source="Gens Ace 5200 4S 50C: 132x46x33 mm, 420 g (sheet note)" if args.battery == "gensace" else "TCB 5200 4S 45C ~500 g (sheet note, derived)")
add(box(batt_l - 20, batt_w + 0.5, 0.3, 5, 0, Z_TOP + 2 + batt_h + 0.15), "battery_label", C["label"], mass=0.0, parent=av)
add(box(160, 4, 2, 0, 0, Z_TOP + 1).union(box(4, 54, 2, -55, 0, Z_TOP + 1)), "battery_pad_and_strap", C["pcb_black"], mass=12.0, parent=av)
for y in (-30, 30):
    add(box(20, 2, batt_h + 6, 55, y * 0.0 + (batt_w / 2 + 1) * (1 if y > 0 else -1), Z_TOP + (batt_h + 6) / 2), f"strap_{'L' if y > 0 else 'R'}", C["pcb_black"], mass=3.0, parent=av)
# GPS mast at the rear
add(cyl(8, 110, -110, 0, Z_TOP), "GPS_mast_CF8mm", C["carbon"], mass=8.0, parent=av, source="8 mm CF rod + folding base (not in parts list; ~10 RMB)")
add(box(20, 20, 8, -110, 0, Z_TOP + 114).union(cyl(12, 2, -110, 0, Z_TOP + 118)), "GPS_HFK-C1_M10", C["white"], mass=10.0, parent=av, source="HFK-C1 u-blox M10 + IST8310, 20x20x8 mm (sheet note)")
# ELRS receiver + antennas
add(box(11, 10, 3, -60, -40, Z_TOP + 1.5), "RX_BETAFPV_ELRS_Lite", C["pcb_black"], mass=1.0, parent=av, source="BETAFPV ELRS Lite 2400RX, ~11x10 mm (estimate)")
for s in (-1, 1):
    ant = cyl(2, 60, 0, 0, 0, axis="Z").rotate((0, 0, 0), (1, 0, 0), 45 * s).translate((-60, -40, Z_TOP + 3))
    add(ant, f"RX_antenna_{'a' if s > 0 else 'b'}", C["white"], mass=0.5, parent=av)
assy.add(av, name="avionics")

# ================================================================== sensors
sn = cq.Assembly(name="sensors")
# forward TF-Luna on a printed bracket at the front of the bottom plate (35 x 21.25 x 13.5)
lun = box(13.5, 35, 21.25, 0, 0, 0).union(cyl(8, 2, 0, -7, 0, axis="X").translate((6.75, 0, 0))).union(cyl(8, 2, 0, 7, 0, axis="X").translate((6.75, 0, 0)))
add(lun.translate((PLATE_R * 0.93 + 7, 0, Z_BOT - 12)), "lidar_fwd_TF-Luna", C["pcb_black"], mass=5.0, parent=sn, source="Benewake TF-Luna 35x21.25x13.5 mm, <5 g (Benewake datasheet)")
add(box(12, 40, 3, PLATE_R * 0.93 - 2, 0, Z_BOT - 1.5).union(box(3, 40, 24, PLATE_R * 0.93 - 1.5 + 5, 0, Z_BOT - 13)), "lidar_fwd_bracket", C["petg"], density=PETG_EFF, parent=sn)
lup = box(35, 21.25, 13.5, 0, 0, 0).union(cyl(8, 2, -7, 0, 6.75)).union(cyl(8, 2, 7, 0, 6.75))
add(lup.translate((70, 48, Z_TOP + 6.75)), "lidar_up_TF-Luna", C["pcb_black"], mass=5.0, parent=sn, source="Benewake TF-Luna, facing up")
for s in (1, -1):
    tof = box(25, 3, 13, 0, 0, 0).union(cyl(3, 1, 0, 0, 0, axis="Y").translate((0, 1.5 * s if s > 0 else -2.5, 0)))
    add(tof.translate((0, s * (PLATE_R * 0.93 + 4), Z_TOP + 9)), f"tof_{'left' if s > 0 else 'right'}_VL53L1X", C["pcb_blue"], mass=2.0, parent=sn, source="VL53L1X 4 m I2C breakout ~25x13 mm")
    add(box(25, 8, 3, 0, s * (PLATE_R * 0.93), Z_TOP + 1.5).union(box(25, 3, 16, 0, s * (PLATE_R * 0.93 + 2), Z_TOP + 8)), f"tof_bracket_{'L' if s > 0 else 'R'}", C["petg"], density=PETG_EFF, parent=sn)
flow = box(33.2, 20.8, 16.8, 60, 45, Z_BOT - 8.4).union(cyl(7, 1.5, 53, 45, Z_BOT - 18.3)).union(cyl(5, 1.5, 69, 45, Z_BOT - 18.3))
add(flow, "flow_MTF-01P", C["pcb_black"], mass=8.0, parent=sn, source="MicoAir MTF-01P 33.2x20.8x16.8 mm, 8 g (rotorama listing)")
# camera: XIAO ESP32S3 Sense, front top, tilted 20 deg down to see the rod tip and the locker
cam = box(17.8, 21, 15, 0, 0, 0).union(cyl(8, 3, 0, 0, 0, axis="X").translate((8.9, 0, 3)))
cam = cam.rotate((0, 0, 0), (0, 1, 0), 20).translate((PLATE_R * 0.93 - 10, 0, Z_TOP + 14))
add(cam, "camera_XIAO_ESP32S3_Sense", C["pcb_black"], mass=6.0, parent=sn, source="Seeed XIAO ESP32S3 Sense 21x17.8x15 mm (Seeed wiki); video over 2.4 GHz Wi-Fi")
add(box(24, 30, 4, PLATE_R * 0.93 - 12, 0, Z_TOP + 2), "camera_bracket", C["petg"], density=PETG_EFF, parent=sn)
assy.add(sn, name="sensors")

# ================================================================== payload: rod, hook servo, slide drive, winch
pl = cq.Assembly(name="payload")
ZROD = Z_BOT - 34
RODY = -45.0          # rod runs 45 mm right of centre so the winch line and the flow sensor stay clear
outer = tube(12, 10, 500).translate((-180, RODY, ZROD))
inner_len = 500
inner_start = args.rod - inner_len
inner = tube(10, 8, inner_len).translate((inner_start, RODY, ZROD))
add(outer, "rod_outer_CF12x10_500", C["carbon"], density=CF, parent=pl, source="3K carbon tube 12 mm OD, 500 mm (Taobao 16)")
add(inner, "rod_inner_CF10x8_500_extended", C["carbon"], density=CF, parent=pl, source="3K carbon tube 10 mm OD, 500 mm, shown extended")
for gx in (-110, 0, 110):
    g = box(24, 30, 34 - 2, gx, RODY, Z_BOT - 16).cut(cyl(12.4, 30, gx - 15, RODY, ZROD, axis="X"))
    add(g, f"rod_guide_x{gx}", C["petg"], density=PETG_EFF, parent=pl, source="Printed rod guide/clamp, M3 to bottom plate")
# slide drive: CR servo with pinion on a printed rack strip glued to the inner tube
add(box(22.8, 12.2, 28.5, 55, RODY + 14, ZROD - 2).union(cyl(6, 4, 55 - 5.5, RODY + 14 - 6.1, ZROD, axis="Y")), "slide_servo_MG90S_CR", C["servo"], mass=13.4, parent=pl,
    source="MG90S continuous-rotation, 22.8x12.2x28.5 mm, 13.4 g (batch 2 line)")
# hook clip servo + self-closing hook at the rod tip
tip = args.rod
add(box(22.8, 12.2, 28.5, tip - 18, RODY, ZROD - 20), "hook_servo_MG90S", C["servo"], mass=13.4, parent=pl, source="MG90S metal gear 13.4 g (batch 1 line)")
hook = cq.Workplane("XZ").center(tip + 14, ZROD - 46).circle(14).circle(11).extrude(3, both=True).translate((0, RODY, 0))
hook = hook.cut(box(16, 8, 10, tip + 14 + 8, RODY, ZROD - 46 + 6))     # gate opening
gate = box(2.5, 4, 14, tip + 21, RODY, ZROD - 41).rotate((tip + 21, RODY, ZROD - 41), (tip + 21, RODY + 1, ZROD - 41), -35)
add(hook.union(box(6, 6, 22, tip + 2, RODY, ZROD - 26)), "hook_selfclosing_PETG", C["yellow"], density=PETG_EFF * 1.8, parent=pl, source="Printed self-closing hook with funnel (design)")
add(gate, "hook_spring_gate", C["alu"], mass=1.0, parent=pl)
add(cyl(6, 3, tip + 2, RODY, ZROD - 15), "hook_magnet_clip", C["alu"], mass=2.0, parent=pl, source="Magnet clip that releases the hook from the rod")
# winch under the centre: N20 + spool + TB6612
add(box(34, 12, 10, -10, -22, Z_BOT - 6).union(cyl(3, 10, 7, -22, Z_BOT - 6, axis="X")), "winch_N20_gearmotor", C["alu"], mass=10.0, parent=pl, source="N20 gear motor 12x10x34 mm (batch 2 line)")
spool = cyl(22, 16, 0, -8, Z_BOT - 14, axis="Y").union(cyl(28, 2, 0, -9, Z_BOT - 14, axis="Y")).union(cyl(28, 2, 0, 9, Z_BOT - 14, axis="Y"))
add(spool, "winch_spool", C["petg"], density=PETG_EFF, parent=pl)
add(box(20, 20, 3, -40, 25, Z_BOT - 1.5), "winch_driver_TB6612", C["pcb_blue"], mass=3.0, parent=pl, source="TB6612 board (batch 2 line)")
add(cyl(1.2, 200, 0, 0, Z_BOT - 14 - 200), "winch_line_PE", C["line"], mass=1.0, parent=pl, source="Dyneema/PE line 20-40 kg (shown 200 mm paid out)")
assy.add(pl, name="payload")

# ================================================================== landing gear (not in the parts list)
lg = cq.Assembly(name="landing_gear")
def tube_between(p1, p2, od, idd):
    v = cq.Vector(*p2) - cq.Vector(*p1)
    L = v.Length
    s = cq.Workplane("XY").circle(od / 2).circle(idd / 2).extrude(L)
    zax = cq.Vector(0, 0, 1)
    ax = zax.cross(v)
    if ax.Length > 1e-9:
        s = s.rotate((0, 0, 0), ax.toTuple(), math.degrees(math.acos(zax.dot(v) / L)))
    return s.translate(p1)

GEAR_H, SKID_Y, SKID_L, TOP_R = 230.0, 175.0, 440.0, 85.0
for s in (1, -1):
    tops, bots = [], []
    for xs in (1, -1):
        top = (xs * TOP_R, s * TOP_R, Z_BOT - 8)
        bot = (xs * 110.0, s * SKID_Y, Z_BOT - GEAR_H)
        tops.append(top); bots.append(bot)
        tag = f"{'L' if s > 0 else 'R'}{'f' if xs > 0 else 'r'}"
        add(tube_between(top, bot, 12, 10), f"gear_leg_{tag}", C["carbon"], density=CF, parent=lg, source="12 mm CF tube (NOT in parts list, ~30 RMB with joints)")
        add(box(26, 26, 12, xs * TOP_R, s * TOP_R, Z_BOT - 6), f"gear_top_joint_{tag}", C["petg"], density=PETG_EFF, parent=lg, source="Printed leg socket, 2x M3 through bottom plate")
        add(box(24, 24, 20, xs * 110.0, s * SKID_Y, Z_BOT - GEAR_H - 2), f"gear_T_joint_{tag}", C["petg"], density=PETG_EFF, parent=lg)
    mid = lambda a, b, f: tuple(a[i] + (b[i] - a[i]) * f for i in range(3))
    add(tube_between(mid(tops[0], bots[0], 0.5), mid(tops[1], bots[1], 0.5), 10, 8), f"gear_brace_{'L' if s > 0 else 'R'}", C["carbon"], density=CF, parent=lg)
    skid = tube(12, 10, SKID_L, axis="X").translate((-SKID_L / 2, s * SKID_Y, Z_BOT - GEAR_H - 2))
    add(skid, f"gear_skid_{'L' if s > 0 else 'R'}", C["carbon"], density=CF, parent=lg)
assy.add(lg, name="landing_gear")

# misc wiring allowance as a mass-only line (no geometry)
BOM.append({"part": "wiring, connectors, zip ties, screws (allowance)", "mass_g": 60.0, "x": 0, "y": 0, "z": 0, "source": "estimate"})

# ================================================================== optional locker scene
if args.scene == "locker":
    sc = cq.Assembly(name="locker_scene")
    # Meituan-style 2-column cabinet: 660 W x 2040 H x 400 D; small 150 H, large 200 H compartments 260 W x 360 D
    LX = 0.0   # locker face plane, set below from the drone stand-off
    rows = [("L", 200)] * 3 + [("S", 150)] * 4 + [("L", 200)] * 3     # big top/bottom, small middle (user memory)
    face = 0
    sc_shapes = []
    BASE = 90.0
    H = BASE + sum(h + 18 for _, h in rows) + 60
    # placed later
    sc_data = (rows, BASE, H)
    LOCKER = sc_data
else:
    LOCKER = None

# ================================================================== export
out = args.out
if LOCKER:
    rows, BASE, H = LOCKER
    # drone hovers in front of row index 6 (a small middle compartment), facing +X toward the locker
    # stand-off: front prop tips must clear the open door (door width + 150 mm)
    door_w, door_clear = 300.0, 150.0
    a_front = math.radians(ARM_ANG[0])
    tip_fwd = RM * math.cos(a_front) + 127
    stand = tip_fwd + door_w + door_clear            # locker face x relative to drone centre
    zc = BASE + sum(h + 18 for _, h in rows[:6]) + rows[6][1] / 2     # target compartment centre height
    sc = cq.Assembly(name="locker")
    cab = box(400, 660, H, stand + 200, 0, H / 2).cut(box(380, 640, H - 20, stand + 200 + 10, 0, H / 2))
    sc.add(cab, name="cabinet_shell", color=C["locker"])
    z = BASE
    for r, (kind, h) in enumerate(rows):
        for ccol, yc in enumerate((-165.0, 165.0)):
            opening = box(360, 260, h, stand + 180, yc, z + 9 + h / 2)
            shelf = box(400, 330, 18, stand + 200, yc, z + 9)
            sc.add(shelf, name=f"shelf_r{r+1}_c{ccol+1}", color=C["locker"])
            if r == 6 and ccol == 1:
                # open door: hinged on the outer (+y) side, swung 90 deg toward the drone
                door = box(door_w, 6, h + 14, stand - door_w / 2, yc + 150, z + 9 + h / 2)
                sc.add(door, name="door_open_target", color=C["door"])
            else:
                door = box(6, 300, h + 14, stand - 3, yc, z + 9 + h / 2)
                sc.add(door, name=f"door_r{r+1}_c{ccol+1}", color=C["door"])
        z += h + 18
    sc.add(box(800, 800, 2, stand, 0, -1), name="floor", color=cq.Color(0.6, 0.6, 0.6))
    # the bag in the target compartment
    sc.add(box(220, 160, 120, stand + 200, 165, zc - rows[6][1] / 2 + 60), name="bag_800g", color=C["white"])
    root = cq.Assembly(name=out + "_at_locker")
    root.add(assy, name="drone", loc=cq.Location(cq.Vector(0, 165 - RODY, zc - ZROD + 46)))
    root.add(sc, name="locker", loc=cq.Location(cq.Vector(0, 0, 0)))
    root.export(out + "_at_locker.step")
    json.dump({"stand_off_mm": stand, "rod_tip_mm": args.rod, "reach_needed_mm": stand + 150, "front_prop_tip_mm": tip_fwd}, open(out + "_locker.json", "w"), indent=1)
    print("locker scene: stand-off", round(stand), "mm; rod reaches", args.rod, "mm; needed", round(stand + 150), "mm")
    if args.render:
        from cadquery.vis import show
        fz = zc
        show(root, screenshot=out + "_locker_side.png", interact=False, width=1600, height=900, trihedron=False, gradient=False, roll=0, elevation=0, azimuth=0,
             position=(stand / 2, -3200, fz + 200), focus=(stand / 2 + 100, 0, fz - 150), viewup=(0, 0, 1), tolerance=0.3)
        show(root, screenshot=out + "_locker_top.png", interact=False, width=1600, height=900, trihedron=False, gradient=False, roll=0, elevation=0, azimuth=0,
             position=(stand / 2 + 100, 0, fz + 3400), focus=(stand / 2 + 100, 0, fz), viewup=(1, 0, 0), tolerance=0.3)
        show(root, screenshot=out + "_locker_iso.png", interact=False, width=1600, height=1000, trihedron=False, gradient=False, roll=0, elevation=0, azimuth=0,
             position=(-1500, -2200, fz + 1500), focus=(stand / 2 + 150, 0, fz - 100), viewup=(0, 0, 1), tolerance=0.3)
elif args.render:
    from cadquery.vis import show
    views = {
        "iso": dict(position=(1900, -1700, 1500), focus=(120, 0, -60), viewup=(0, 0, 1)),
        "top": dict(position=(150, 0, 3300), focus=(150, 0, 0), viewup=(1, 0, 0)),
        "side": dict(position=(150, -3200, -40), focus=(150, 0, -40), viewup=(0, 0, 1)),
        "front": dict(position=(3200, 0, 40), focus=(0, 0, -40), viewup=(0, 0, 1)),
        "centre": dict(position=(620, -520, 380), focus=(60, 0, -40), viewup=(0, 0, 1)),
        "under": dict(position=(700, -600, -700), focus=(80, 0, -60), viewup=(0, 0, 1)),
    }
    for k, v in views.items():
        show(assy, screenshot=f"{out}_{k}.png", interact=False, width=1600, height=1000, trihedron=False, gradient=False, tolerance=0.2, roll=0, elevation=0, azimuth=0, **v)
    print("rendered", list(views))
else:
    assy.export(out + ".step")
    try:
        assy.export(out + ".glb")
    except Exception as e:
        print("glb export failed:", e)
    tot = sum(r["mass_g"] for r in BOM)
    cgx = sum(r["mass_g"] * r["x"] for r in BOM) / tot
    cgy = sum(r["mass_g"] * r["y"] for r in BOM) / tot
    cgz = sum(r["mass_g"] * r["z"] for r in BOM) / tot
    with open(out + "_mass.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["part", "mass_g", "x", "y", "z", "source"])
        w.writeheader(); w.writerows(BOM)
    json.dump({"total_g": round(tot, 1), "cg_mm": [round(cgx, 1), round(cgy, 1), round(cgz, 1)], "parts": len(BOM)}, open(out + "_summary.json", "w"), indent=1)
    print("saved", out, "parts", len(BOM), "dry+battery mass", round(tot), "g", "CG", round(cgx, 1), round(cgy, 1), round(cgz, 1))
