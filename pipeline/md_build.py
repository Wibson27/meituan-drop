"""Meituan-Drop final-design assemblies (octo 1.2 m and quad 550) + Meituan-style locker.
Writes STEP (SolidWorks), GLB, part/mass BOM, printed-part list, fastener list and mesh data for animation.
Usage: python md_build.py octo|quad [--locker]"""
import sys, json, math, csv, collections, re, os
import numpy as np
import cadquery as cq
import md_parts as mp
from md_parts import box, rbox, cylZ, cylX, cylY, tubeZ, tubeX, hexZ, rotZ, tube_between, polygon_pts

# ------------------------------------------------------------------ colours (sRGB 0..1)
COL = {
    "carbon": (0.07, 0.07, 0.08), "petg_cf": (0.13, 0.13, 0.14), "petg_grey": (0.30, 0.31, 0.33), "canopy": (1.0, 0.80, 0.06),
    "canopy_accent": (0.12, 0.12, 0.13), "tpu_orange": (0.95, 0.42, 0.08), "rubber": (0.05, 0.05, 0.05), "window": (0.25, 0.32, 0.40),
    "alu_silver": (0.78, 0.79, 0.81), "steel": (0.72, 0.73, 0.75), "steel_dark": (0.32, 0.33, 0.35), "copper": (0.78, 0.45, 0.20),
    "anodised_black": (0.10, 0.10, 0.11), "black_oxide": (0.09, 0.09, 0.10), "nylon_blue": (0.20, 0.35, 0.85), "brass": (0.78, 0.62, 0.25),
    "nylon_white": (0.92, 0.92, 0.90), "prop_ccw": (0.10, 0.10, 0.11), "prop_cw": (0.10, 0.10, 0.11), "prop_tip": (0.95, 0.42, 0.08),
    "shrink_blue": (0.12, 0.30, 0.75), "shrink_black": (0.08, 0.08, 0.09), "wire_red": (0.80, 0.06, 0.06), "wire_black": (0.07, 0.07, 0.07),
    "wire_white": (0.92, 0.92, 0.92), "loom": (0.15, 0.15, 0.16), "pcb_black": (0.06, 0.06, 0.07), "pcb_blue": (0.08, 0.22, 0.60),
    "pcb_red": (0.62, 0.08, 0.08), "pcb_green": (0.05, 0.42, 0.18), "pcb_purple": (0.40, 0.15, 0.55), "ic_black": (0.05, 0.05, 0.05),
    "connector_white": (0.93, 0.93, 0.88), "foam_yellow": (0.95, 0.85, 0.30), "silk_white": (0.96, 0.96, 0.96), "ceramic": (0.85, 0.80, 0.68),
    "gold": (0.85, 0.68, 0.25), "lens_glass": (0.15, 0.20, 0.30), "housing_black": (0.08, 0.08, 0.09), "battery_wrap": (0.16, 0.16, 0.18),
    "battery_label": (0.80, 0.10, 0.12), "xt60_yellow": (0.95, 0.80, 0.10), "line": (0.97, 0.97, 0.80),
    "locker_body": (0.86, 0.87, 0.89), "locker_door": (1.0, 0.80, 0.06), "locker_dark": (0.20, 0.21, 0.23), "ground": (0.55, 0.56, 0.58),
    "screen": (0.05, 0.08, 0.12), "white": (0.95, 0.95, 0.95),
}
DENS = {"CF": 1.60e-3, "PETG_CF_STRUCT": 1.30e-3 * 0.80, "PETG_SHELL": 1.27e-3 * 0.95, "TPU": 1.21e-3 * 0.9, "STEEL": 7.85e-3,
        "BRASS": 8.5e-3, "NYLON": 1.14e-3, "RUBBER": 1.10e-3, "PC": 1.20e-3, "PE_LINE": 0.97e-3,
        "TI": 4.43e-3, "PETG_CF_LIGHT": 1.30e-3 * 0.60}     # lighter build: Ti-6Al-4V (grade 5) screws and nuts; 50% effective-density prints
GAP, PT = 24.0, 2.0
Z_TOP = GAP / 2 + PT          # top face of top plate  (14)
Z_BOT = -GAP / 2 - PT         # bottom face of bottom plate (-14)

AIRFRAMES = {
    "octo": dict(N=8, RM=600.0, ANG=[22.5 + 45 * k for k in range(8)], PLATE_R=135.0, ARM_IN=70.0, CAN_R0=127.0, CAN_H=62.0,
                 SOCKETS=[(65.0, 65.0), (65.0, -65.0), (-65.0, 65.0), (-65.0, -65.0)], SKID_Y=180.0, SKID_X=120.0, SKID_L=460.0, GEAR_H=230.0,
                 label="Octo 1.2 m (Parts tab, Option B)"),
    "quad": dict(N=4, RM=275.0, ANG=[45.0 + 90 * k for k in range(4)], PLATE_R=115.0, ARM_IN=50.0, CAN_R0=102.0, CAN_H=60.0,
                 SOCKETS=[(30.0, 78.0), (30.0, -78.0), (-30.0, 78.0), (-30.0, -78.0)], SKID_Y=150.0, SKID_X=110.0, SKID_L=400.0, GEAR_H=230.0,
                 label="Quad 550 (Fauzan's Option A size)"),
}
# Quad 550 drawn for the CNHL 8000 mAh pack, with the lighter build (setups study, 6 Dec 2026)
AIRFRAMES["quad8k"] = dict(AIRFRAMES["quad"], CAN_H=80.0, BAT="cnhl8000", LIGHT=True, label="Quad 550 + CNHL 8000 mAh 4S hard case, lighter build")
LIGHT_PARTS = ("mount_saddle", "mount_cap", "clamp_upper", "clamp_lower", "rod_rail", "winch_housing", "battery_tray", "gps_mast_folding_base")
LIGHT_PRINT = "PETG-CF, 2 walls, 15% gyroid (lighter build)"
PETG_CF_SOLID = 1.30e-3      # g/mm3, Bambu PETG-CF TDS
CNHL = dict(L=139.0, W=47.0, H=48.0, y0=2.5, mass=652.0)   # CNHL Racing Series 8000 mAh 4S 120C hard case, XT90 (chinahobbyline.com listing)

SOURCES = {
    "motor": "SunnySky X2216 III KV880 short shaft: stator 22x16, bell 27.7 mm, 34 mm body, 3.175 mm shaft, 67.5 g (readymaderc / buddyrc listings); M3 16x19 mm base pattern (standard 22-series)",
    "prop": "Gemfan 1045 glass-fibre nylon: 254 mm, 4.5 in pitch, 6 mm hub, 15.7 g (HobbyKing listing); airfoil and chord distribution modelled",
    "esc": "FVT LittleBee-Spring 30A BLHeli_S: 35 x 17 x 4 mm, 9-10 g with leads (ProgressiveRC, Zbotic)",
    "fc": "MicoAir743 V2: 36 x 36 x 8 mm, 30.5 mm pattern, phi 4 mm holes, 10 g (MicoAir manual)",
    "gps": "HFK-C1 u-blox M10 + IST8310: 20 x 20 x 8 mm (sheet note)",
    "rx": "BETAFPV ELRS Lite 2.4G flat antenna: 11 x 10 x 3 mm, 0.46 g (BETAFPV)",
    "luna": "Benewake TF-Luna: 35 x 21.25 x 12.5 mm, <5 g (A05 datasheet)",
    "flow": "MicoAir MTF-01P: 33.2 x 20.8 x 16.8 mm, 8 g, mount 24.3 x 12 phi 2.5 (rotorama)",
    "tof": "VL53L1X breakout 13 x 18 mm (Pololu-size carrier)",
    "cam": "Seeed XIAO ESP32S3 Sense: 21 x 17.8 x 15 mm (Seeed wiki)",
    "battery": "Gens Ace 4S 5200 mAh 50C: 132 x 46 x 33 mm, 420 g (sheet note)",
    "battery_cnhl8000": "CNHL Racing Series 8000 mAh 14.8 V 4S 120C hard case, XT90, 10 AWG, JST-XH: 139 x 47 x 48 mm (+-1-5 mm), 652 g (+-5 g) (chinahobbyline.com listing)",
}

def T(x=0, y=0, z=0):
    return cq.Location(cq.Vector(x, y, z))

def R(axis, deg):
    return cq.Location(cq.Vector(0, 0, 0), cq.Vector(*axis), deg)

def RZ(d): return R((0, 0, 1), d)
def RX(d): return R((1, 0, 0), d)
def RY(d): return R((0, 1, 0), d)

def print_factor(entry, setting):
    """Effective density of a print (share of solid) from its wall count and infill, measured per part by print_density.py."""
    if "100%" in setting:
        return 1.0
    w = re.search(r"(\d+) walls", setting); f = re.search(r"(\d+)% gyroid", setting)
    return entry["factors"][f"{w.group(1)}w_{f.group(1)}"]

def load_print_density(kind):
    fn = f"print_density_{kind}.json"
    if not os.path.exists(fn):
        print(f"  ({fn} missing: structural prints use the flat 80% / 60% density)")
        return {}
    return json.load(open(fn))["parts"]

DESIGN_SETTING = {"clamp_upper": "5 walls, 60% gyroid", "clamp_lower": "5 walls, 60% gyroid", "mount_saddle": "6 walls, 80% gyroid", "mount_cap": "6 walls, 80% gyroid",
                  "rod_rail": "3 walls, 25% gyroid", "winch_housing": "3 walls, 25% gyroid", "battery_tray": "3 walls, 25% gyroid", "gps_mast_folding_base": "3 walls, 25% gyroid"}

def light_savings(kind):
    """Grams the lighter build removes from an airframe drawn as designed: titanium screws and nuts, and the LIGHT_PARTS
    printed with 2 walls + 15% gyroid instead of their design settings (measured wall shares, print_density_<kind>.json)."""
    rows = list(csv.DictReader(open(f"meituan_drop_{kind}_final_parts.csv", encoding="utf-8")))
    keys = {it["name"]: it["key"] for it in json.load(open(f"meituan_drop_{kind}_final_instances.json"))["instances"]}
    pd = load_print_density(kind)
    ti = pr = 0.0
    for r in rows:
        m = float(r["mass_g"])
        if r["category"] == "fastener" and "nylon" not in r["part"] and "insert" not in r["part"] and "standoff" not in r["part"] and "grommet" not in r["part"]:
            ti += m * (1 - DENS["TI"] / DENS["STEEL"])
        tok = next((t for t in LIGHT_PARTS if t in r["part"]), None)
        if r["category"] == "printed" and tok and keys.get(r["part"]) in pd:
            e = pd[keys[r["part"]]]
            pr += m * (1 - print_factor(e, LIGHT_PRINT) / print_factor(e, DESIGN_SETTING[tok]))
    return ti, pr

class Builder:
    def __init__(self, name):
        self.name = name
        self.root = cq.Assembly(name=name)
        self.groups = collections.OrderedDict()
        self.shapes = {}        # key -> cq shape (Compound)
        self.vol = {}
        self.inst = []          # (group, name, key, 4x4, color, anim)
        self.bom = []
        self.fasteners = collections.Counter()
        self.printed = collections.OrderedDict()
        self.light = False
        self.pd = {}            # shape key -> measured wall share table (print_density_<kind>.json)

    def grp(self, path):
        if path not in self.groups:
            self.groups[path] = cq.Assembly(name=path.replace("/", "_"))
        return self.groups[path]

    def reg(self, key, wp):
        if key not in self.shapes:
            s = wp.val() if isinstance(wp, cq.Workplane) and len(wp.vals()) == 1 else (cq.Compound.makeCompound(wp.vals()) if isinstance(wp, cq.Workplane) else wp)
            self.shapes[key] = s
            self.vol[key] = s.Volume()
        return key

    def place(self, group, name, key, loc, color, mass=None, density=None, category="", source="", anim=None, printed=None, fastener=None):
        s = self.shapes[key]
        if self.light and density == "STEEL":
            density = "TI"
            if fastener:
                fastener = "Titanium (Gr5) " + fastener
        if self.light and density == "PETG_CF_STRUCT" and any(k in name for k in LIGHT_PARTS):
            density = "PETG_CF_LIGHT"
            if printed:
                printed = (printed[0], LIGHT_PRINT) + tuple(printed[2:])
        if density in ("PETG_CF_STRUCT", "PETG_CF_LIGHT") and printed and key in self.pd:
            mass = self.vol[key] * PETG_CF_SOLID * print_factor(self.pd[key], printed[1])
        elif density is not None:
            mass = self.vol[key] * DENS[density]
        cg = s.moved(loc).Center()
        self.grp(group).add(s, name=name, loc=loc, color=cq.Color(*COL[color]))
        tr = loc.wrapped.Transformation()
        M = [[tr.Value(i, j) for j in range(1, 5)] for i in range(1, 4)] + [[0, 0, 0, 1]]
        self.inst.append({"group": group, "name": name, "key": key, "M": M, "color": color, "anim": anim})
        self.bom.append({"group": group, "part": name, "category": category, "mass_g": round(mass or 0.0, 2), "x": round(cg.x, 1), "y": round(cg.y, 1), "z": round(cg.z, 1), "source": source})
        if printed:
            p = self.printed.setdefault(printed[0], {"qty": 0, "material": printed[1], "mass_each_g": round(mass or 0, 1), "note": printed[2] if len(printed) > 2 else ""})
            p["qty"] += 1
        if fastener:
            self.fasteners[fastener] += 1

    def bought(self, group, name, parts, loc, category, source, anim=None, mass_scale=1.0):
        """parts: dict sub -> (shape, color, mass)"""
        for sub, (shape, color, mass) in parts.items():
            key = self.reg(f"{category}:{sub}", shape)
            self.place(group, f"{name}_{sub}", key, loc, color, mass=mass * mass_scale, category=category, source=source, anim=anim)

    # fasteners -------------------------------------------------------
    def shcs(self, group, name, L, loc, head_up=True):
        key = self.reg(f"SHCS_M3x{L}", mp.shcs_m3(L))
        self.place(group, name, key, loc if head_up else loc * RX(180), "black_oxide", density="STEEL", category="fastener", fastener=f"M3 x {L} socket head cap screw (DIN 912)")

    def fhcs(self, group, name, L, loc):
        key = self.reg(f"FHCS_M3x{L}", mp.fhcs_m3(L))
        self.place(group, name, key, loc, "black_oxide", density="STEEL", category="fastener", fastener=f"M3 x {L} countersunk screw (DIN 7991)")

    def nut(self, group, name, loc):
        steel, ring = mp.nyloc_m3()
        self.reg("NUT_M3_steel", steel); self.reg("NUT_M3_ring", ring)
        self.place(group, name, "NUT_M3_steel", loc, "steel", density="STEEL", category="fastener", fastener="M3 nyloc nut (DIN 985)")
        self.place(group, name + "_nylon", "NUT_M3_ring", loc, "nylon_blue", density="NYLON", category="fastener")

    def insert(self, group, name, loc):
        key = self.reg("INSERT_M3", mp.insert_m3())
        self.place(group, name, key, loc, "brass", density="BRASS", category="fastener", fastener="M3 x 5.7 brass heat-set insert")

    def bolt_through(self, group, name, x, y, z_top, z_bot, L):
        """Screw from z_top down, nyloc under z_bot."""
        self.shcs(group, name + "_screw", L, T(x, y, z_top))
        self.nut(group, name + "_nut", T(x, y, z_bot) * RX(180))

    def finish(self):
        for path, g in self.groups.items():
            self.root.add(g, name=path.replace("/", "_"))
        return self.root

# ================================================================== designed parts (local coords)
CLAMP_W, CLAMP_LAT = 36.0, 13.5

FLOW_Y = 55.0                                       # optical-flow pod centre (on the +y axis, clear of every arm)
RAIL_Y = -40.0                                      # rod rail centre line
RAIL_SCREWS_X = (-20.0, 0.0, 20.0)                  # inside the arm roots on both airframes

def clamp_along(af):
    return (af["ARM_IN"] + 16, af["ARM_IN"] + 36)

def clamp_bolt_points(af):
    pts = []
    for a in af["ANG"]:
        ar = math.radians(a)
        for along in clamp_along(af):
            for lat in (-CLAMP_LAT, CLAMP_LAT):
                pts.append((along * math.cos(ar) - lat * math.sin(ar), along * math.sin(ar) + lat * math.cos(ar)))
    return pts

def plate(af, top):
    R0, N = af["PLATE_R"], af["N"]
    pts = polygon_pts(8, R0, af["ANG"][0])
    p = cq.Workplane("XY").polyline(pts).close().extrude(PT).edges("|Z").fillet(10.0)
    # lightening pockets between vertices and at arm roots
    for k in range(8):
        a = af["ANG"][0] + 45 * k + 22.5
        ar = math.radians(a)
        p = p.cut(cq.Workplane("XY").slot2D(0.34 * R0, 0.12 * R0, a + 90).extrude(PT).translate((0.70 * R0 * math.cos(ar), 0.70 * R0 * math.sin(ar), 0)))
    for a in af["ANG"]:
        ar = math.radians(a)
        p = p.cut(cylZ(0.17 * R0, PT, 0.40 * R0 * math.cos(ar), 0.40 * R0 * math.sin(ar)))
    holes = list(clamp_bolt_points(af))                         # arm clamp screws
    if top:
        holes += [(x, y) for x in (-20, 20) for y in (-55, 55)]                   # battery tray (crosswise)
        holes += [(af["CAN_R0"] * math.cos(math.radians(22.5)) - 12, yy) for yy in (-14.5, 14.5)]   # canopy catch
        holes += [(-af["CAN_R0"] + 36, 0), (-af["CAN_R0"] + 56, 0)]           # GPS mast base
        xb = nose_x(af)["upright"]
        holes += [(xb - 10, -10), (xb - 10, 10)]                                  # nose bracket
        p = p.cut(cq.Workplane("XY").pushPoints([(-af["CAN_R0"] + 22, 11.7), (-af["CAN_R0"] + 22, -11.7)]).circle(3.3).extrude(PT))   # quarter-turn shanks
        p = p.cut(box(18, 12, PT, 0, -79, 0, centered=(True, True, False)).edges("|Z").fillet(3))                            # battery leads down to the XT60
        for y in (-35, 35):
            for x in (-30, 30):
                p = p.cut(box(5, 24, PT, x, y, 0, centered=(True, True, False)))                                             # strap slots
    else:
        holes += [(x, y) for x in (-15.25, 15.25) for y in (-15.25, 15.25)]       # FC/PDB stack
        holes += [(x, y) for x in (-26, 26) for y in (-17, 17)]                   # winch housing
        for (sx, sy) in af["SOCKETS"]:
            holes += [(sx + dx, sy + dy) for dx in (-9, 9) for dy in (-9, 9)]           # landing-gear socket v2
        holes += [(0, FLOW_Y - 12.15), (0, FLOW_Y + 12.15)]                       # flow pod
        holes += [(x, RAIL_Y) for x in RAIL_SCREWS_X]                           # rod rail
        p = p.cut(cylZ(10, PT, 0, 0))                                             # winch line exit
    p = p.cut(cq.Workplane("XY").pushPoints(holes).circle(1.65).extrude(PT))
    return p

def arm_clamp_half(af):
    L = 46.0
    b = box(L, CLAMP_W, 12, af["ARM_IN"] + 8 + L / 2, 0, 0, centered=(True, True, False))
    b = b.edges("|Z").fillet(3.0)
    b = b.cut(cylX(20.3, L + 2, af["ARM_IN"] + 7, 0, 0))
    b = b.cut(cq.Workplane("XY").pushPoints([(al, lt) for al in clamp_along(af) for lt in (-CLAMP_LAT, CLAMP_LAT)]).circle(1.7).extrude(12))
    return b

def motor_mount(af):
    RM = af["RM"]
    sad = box(40, 40, 12, RM, 0, 0, centered=(True, True, False)).edges("|Z").fillet(4).cut(cylX(20.3, 42, RM - 21, 0, 0))
    cap = box(40, 40, 12, RM, 0, -12, centered=(True, True, False)).edges("|Z").fillet(4).cut(cylX(20.3, 42, RM - 21, 0, 0))
    corner = [(RM + sx * 15, sy * 15) for sx in (-1, 1) for sy in (-1, 1)]
    sad = sad.cut(cq.Workplane("XY").pushPoints(corner).circle(1.7).extrude(12))
    cap = cap.cut(cq.Workplane("XY").pushPoints(corner).circle(1.7).extrude(12).translate((0, 0, -12)))
    for (x, y) in corner:
        cap = cap.cut(hexZ(5.8, 3.0, x, y, -12))
    mpl = box(46, 46, 5, RM, 0, 12, centered=(True, True, False)).edges("|Z").fillet(6)
    mpl = mpl.cut(cylZ(11.5, 5, RM, 0, 12)).cut(box(14, 10, 5, RM - 16, 0, 12, centered=(True, True, False)))
    mpl = mpl.cut(cq.Workplane("XY").pushPoints(corner).circle(1.7).extrude(5).translate((0, 0, 12)))
    for (x, y) in [(RM + 8, 0), (RM - 8, 0), (RM, 9.5), (RM, -9.5)]:
        mpl = mpl.cut(cylZ(3.4, 5, x, y, 12)).cut(cq.Workplane("XY").add(cq.Solid.makeCone(3.1, 1.6, 1.8, cq.Vector(x, y, 12))))
    return sad, cap, mpl

def esc_pod(af, r):
    shell = box(58, 26, 15, r, 0, -10 - 15, centered=(True, True, False)).edges().fillet(5.5)
    inner = box(54, 22, 13, r, 0, -10 - 13, centered=(True, True, False)).edges("|X").fillet(4)
    shell = shell.cut(inner)
    for dx in (-22, 22):
        ring = tubeX(24.4, 20.4, 7, r + dx - 3.5, 0, 0).cut(box(8, 9, 6, r + dx, 0, 10.5))
        shell = shell.union(ring)
    for k in range(4):
        shell = shell.cut(box(3, 18, 3, r - 12 + 8 * k, 0, -25, centered=(True, True, False)))     # vent slots
    return shell.cut(box(8, 16, 9, r - 28, 0, -21.5))                                              # lead exit

def arm_end_cap(af):
    return cylX(17.8, 8, af["RM"] + 14 - 8, 0, 0).union(cylX(20.0, 2.0, af["RM"] + 14, 0, 0)).edges(">X").fillet(0.8)

def skirt_panel(length):
    p = box(length, 2.0, GAP, 0, 0, 0).cut(box(length - 12, 3, 6, 0, 0, 0))
    for k in range(int((length - 16) // 9)):
        p = p.cut(box(4.5, 3, 14, -length / 2 + 12 + 9 * k, 0, 0))
    lips = box(length - 4, 6, 1.2, 0, 2.0, GAP / 2 - 0.6)            # one lip under the top plate locates it; the bottom edge stands free
    return p.union(lips)

def canopy(af):
    R0, H = af["CAN_R0"], af["CAN_H"]
    secs = [(0, R0), (H * 0.26, R0 - 2), (H * 0.61, R0 - 14), (H * 0.84, R0 - 36), (H, R0 - 62)]
    def loft(off, dz_top):
        ws = []
        for i, (z, r) in enumerate(secs):
            zz = z - (dz_top if i == len(secs) - 1 else 0) - (0.01 if i == 0 and off else 0)
            pts = polygon_pts(8, r - off, 22.5)
            ws.append(cq.Wire.makePolygon([cq.Vector(x, y, zz) for x, y in pts] + [cq.Vector(*pts[0], zz)]))
        return cq.Solid.makeLoft(ws, False)
    outer = cq.Workplane().add(loft(0, 0))
    inner = cq.Workplane().add(loft(1.6, 1.6)).translate((0, 0, -0.5))
    shell = outer.cut(inner)
    inr = R0 * math.cos(math.radians(22.5))
    shell = shell.cut(box(30, 60, 24, inr, 0, 10, centered=(True, True, False)))                       # nose window
    shell = shell.cut(box(30, 40, 20, 10, 0, H - 12, centered=(True, True, False)))                    # up-lidar window
    shell = shell.cut(cylZ(12, H + 2, -R0 + 46, 0, 0))                                                   # GPS mast
    for s in (1, -1):
        for k in range(4):
            shell = shell.cut(box(6, 30, 12, -36 + 18 * k, s * inr, 20))                                 # side louvres
    flange = cq.Workplane("XY").polyline(polygon_pts(8, R0 + 4, 22.5)).close().extrude(3).cut(cq.Workplane("XY").polyline(polygon_pts(8, R0 - 2.2, 22.5)).close().extrude(3))
    for y in (11.7, -11.7):
        flange = flange.union(cylZ(18, 3, -R0 + 22, y, 0)).cut(cylZ(6.6, 3, -R0 + 22, y, 0))
    tab = box(16, 22, 2.5, inr - 6, 0, 3.0, centered=(True, True, False))
    return shell.union(flange).union(tab)

def canopy_window(af, which):
    R0, H = af["CAN_R0"], af["CAN_H"]
    inr = R0 * math.cos(math.radians(22.5))
    if which == "nose":
        Rz = lambda z: R0 - 2 * min(z, H * 0.26) / (H * 0.26) if z <= H * 0.26 else R0 - 2 - 12 * (z - H * 0.26) / (H * 0.61 - H * 0.26)
        c22 = math.cos(math.radians(22.5))
        x9, x35 = c22 * Rz(9), c22 * Rz(35)
        tilt = math.degrees(math.atan2(x9 - x35, 26))
        return box(1.5, 62, 27, 0, 0, 0).rotate((0, 0, 0), (0, 1, 0), -tilt).translate(((x9 + x35) / 2 - 2.0, 0, 22))
    return box(32, 42, 1.5, 40, 0, H - 4.0, centered=(True, True, False)).intersect(cq.Workplane().add(cq.Solid.makeBox(1, 1, 1)).translate((0, 0, -1e6))) if False else box(32, 42, 1.2, 10, 0, H - 3.3, centered=(True, True, False))

def canopy_catch(af):
    inr = af["CAN_R0"] * math.cos(math.radians(22.5))
    c = box(18, 36, 7, inr - 12, 0, 0, centered=(True, True, False)).cut(box(12, 24, 3.2, inr - 9, 0, 2.6, centered=(True, True, False)))
    return c.cut(cq.Workplane("XY").pushPoints([(inr - 12, -14.5), (inr - 12, 14.5)]).circle(1.7).extrude(7))

def battery_tray():
    """Crosswise tray: the pack's long side runs along y, its leads leave at the -y end and drop through the plate."""
    t = box(54, 150, 3, 0, 0, 0, centered=(True, True, False)).edges("|Z").fillet(5)
    t = t.union(box(3, 150, 7, 25.5, 0, 0, centered=(True, True, False))).union(box(3, 150, 7, -25.5, 0, 0, centered=(True, True, False)))
    t = t.union(box(54, 3, 9, 0, 73.5, 0, centered=(True, True, False)))                        # end stop opposite the leads
    for y in (-35, 35):
        t = t.cut(box(4, 22, 3, 26, y, 0, centered=(True, True, False))).cut(box(4, 22, 3, -26, y, 0, centered=(True, True, False)))
    t = t.cut(cq.Workplane("XY").pushPoints([(x, y) for x in (-20, 20) for y in (-55, 55)]).circle(1.7).extrude(3))
    for x in (-20, 20):
        for y in (-55, 55):
            t = t.cut(cq.Workplane("XY").add(cq.Solid.makeCone(1.6, 3.1, 1.8, cq.Vector(x, y, 1.2))))   # countersink
    return t

def strap(y, z0, h):
    outer = box(58, 20, h + 2.4 + 5, 0, y, z0 - 3.5, centered=(True, True, False))
    inner = box(55.6, 22, h + 5, 0, y, z0 - 2.3, centered=(True, True, False))
    return outer.cut(inner)

def battery_crosswise():
    """Gens Ace 4S 5200 (132 x 46 x 33) turned crosswise: long side along y. The 12 AWG leads leave the -y end,
    drop through the top plate and end in the XT60 lying in the frame gap; the balance lead tucks onto the pack."""
    P = mp.battery_gensace_5200_4s()
    body = P["cells_wrap"][0].rotate((0, 0, 0), (0, 0, 1), 90)
    label = P["label"][0].rotate((0, 0, 0), (0, 0, 1), 90)
    zt = -Z_TOP + 4.5                                     # top-plate underside... gap centre in pack coordinates
    zg = -(4.5 + PT + GAP / 2)                            # frame-gap centre relative to the pack bottom
    def lead(x):
        return tube_between((x, -64, 22), (x, -79, 22), 4.6, 0).union(tube_between((x, -79, 22.5), (x, -79, zg), 4.6, 0)).union(tube_between((x, -79.5, zg), (x, -66, zg), 4.6, 0))
    xt60 = box(15.8, 16, 8.1, 0, -58, zg).cut(cylY(4.6, 5, 2.6, -66.1, zg)).cut(cylY(4.6, 5, -2.6, -66.1, zg))
    bal = tube_between((-14, -64, 26), (-14, -70, 26), 3.0, 0).union(tube_between((-14, -70, 26), (-14, -63, 35), 3.0, 0))
    jst = box(5.8, 12.3, 7.0, -14, -53, 33, centered=(True, True, False))
    return {"cells_wrap": (body, "battery_wrap", 380.0), "label": (label, "battery_label", 0.0),
            "lead_red_12AWG": (lead(3.5), "wire_red", 12.0), "lead_black_12AWG": (lead(-3.5), "wire_black", 12.0),
            "xt60_plug": (xt60, "xt60_yellow", 6.0), "balance_lead": (bal, "wire_white", 3.0), "jst_xh_5p": (jst, "connector_white", 1.0)}

def battery_tray_8k(inner_w=50.0, stop_in=72.0):
    """Tray for the CNHL 8000 hard case: 50 mm between the walls (47 mm pack + 1.5 mm each side for the listing's size
    tolerance), the end stop's inner face at y = +72 as before; same four countersunk screws, so the top plate does not change."""
    hw = inner_w / 2 + 3.0
    t = box(2 * hw, 150, 3, 0, 0, 0, centered=(True, True, False)).edges("|Z").fillet(5)
    for s_ in (1, -1):
        t = t.union(box(3, 150, 7, s_ * (inner_w / 2 + 1.5), 0, 0, centered=(True, True, False)))
    t = t.union(box(2 * hw, 3, 9, 0, stop_in + 1.5, 0, centered=(True, True, False)))
    t = t.cut(cq.Workplane("XY").pushPoints([(x, y) for x in (-20, 20) for y in (-55, 55)]).circle(1.7).extrude(3))
    for x in (-20, 20):
        for y in (-55, 55):
            t = t.cut(cq.Workplane("XY").add(cq.Solid.makeCone(1.6, 3.1, 1.8, cq.Vector(x, y, 1.2))))
    return t

def strap_snug(y, z_pack_top, half_in=28.5, t=1.2, w=20.0):
    """Hook-and-loop strap: passes under the top plate (through its slots at x = +-30) and over the pack top."""
    z0 = Z_TOP - PT - t
    outer = box(2 * (half_in + t), w, z_pack_top + t - z0, 0, y, z0, centered=(True, True, False))
    inner = box(2 * half_in, w + 2, z_pack_top - (z0 + t), 0, y, z0 + t, centered=(True, True, False))
    return outer.cut(inner)

def battery_cnhl8000():
    """CNHL Racing Series 8000 mAh 4S 120C hard case (139 x 47 x 48 mm, 652 g) lying crosswise: long side along y,
    pushed against the tray's end stop (centre y = +2.5). The two 10 AWG leads leave the -y end face near the top,
    bend down through the top-plate slot at y = -79 and end in the XT90 lying in the frame gap. Pack coordinates: bottom z = 0."""
    L, W, H, y0 = CNHL["L"], CNHL["W"], CNHL["H"], CNHL["y0"]
    yl = y0 - L / 2                                            # lead end face (-y)
    body = cq.Workplane("XY").box(W, L, H, centered=(True, True, False)).edges("|Z").fillet(5).faces(">Z or <Z").edges().fillet(1.5).translate((0, y0, 0))
    seam = box(W + 2, L + 2, 0.8, 0, y0, H - 9, centered=(True, True, False)).cut(box(W - 1.0, L - 1.0, 0.8, 0, y0, H - 9, centered=(True, True, False)))
    body = body.cut(seam)                                      # lid parting line
    body = body.cut(box(34, 96, 0.6, 0, y0 + 6, H - 0.6, centered=(True, True, False)))       # label recess
    label = box(33.6, 95.6, 0.5, 0, y0 + 6, H - 0.6, centered=(True, True, False))
    zg = -(4.5 + PT + GAP / 2)                                 # frame-gap centre relative to the pack bottom
    def lead(x):
        segs = [((x, yl + 1, 39), (x, yl - 9, 39)), ((x, yl - 9, 39), (x, -79.0, 31)), ((x, -79.0, 31.5), (x, -79.0, zg)), ((x, -79.5, zg), (x, -71.0, zg))]
        w = None
        for a, b in segs:
            t_ = tube_between(a, b, 5.4, 0)
            w = t_ if w is None else w.union(t_)
        return w
    boots = cylY(9.0, 5.0, 4.0, yl - 5.0, 39).union(cylY(9.0, 5.0, -4.0, yl - 5.0, 39))
    xt90 = box(21.6, 20, 10.8, 0, -61.0, zg).cut(cylY(5.6, 6, 5.4, -71.1, zg)).cut(cylY(5.6, 6, -5.4, -71.1, zg))
    bal = tube_between((-15, yl + 1, 42), (-15, yl - 5, 42), 3.0, 0).union(tube_between((-15, yl - 5, 42), (-15, yl + 6, H + 2.9), 3.0, 0))
    jst = box(7.0, 12.3, 5.8, -15, yl + 12.5, H, centered=(True, True, False))
    return {"hard_case_cells": (body, "battery_wrap", CNHL["mass"] - 14 - 9 - 4 - 1), "label": (label, "battery_label", 0.0),
            "lead_boots": (boots, "rubber", 0.0), "lead_red_10AWG": (lead(4.0), "wire_red", 7.0), "lead_black_10AWG": (lead(-4.0), "wire_black", 7.0),
            "xt90_plug": (xt90, "xt60_yellow", 9.0), "balance_lead": (bal, "wire_white", 4.0), "jst_xh_5p": (jst, "connector_white", 1.0)}

def gps_mast_base():
    b = box(28, 34, 10, 0, 0, 0, centered=(True, True, False)).edges("|Z").fillet(4)
    b = b.union(box(14, 18, 18, 0, 0, 10, centered=(True, True, False))).cut(cylZ(10.2, 30, 0, 0, 6))
    b = b.cut(cylY(4, 40, 0, -20, 21))
    return b.cut(cq.Workplane("XY").pushPoints([(-10, 0), (10, 0)]).circle(1.7).extrude(10))

def gps_dome():
    base = cylZ(46, 3.0).cut(cylZ(10.2, 3.0))
    prof = cq.Workplane("XZ").moveTo(0, 0).lineTo(23, 0).spline([(21, 9), (14, 16), (0, 18.5)], includeCurrent=True).close()
    dome = prof.revolve(360, (0, 0, 0), (0, 1, 0)).translate((0, 0, 3))
    inner = cq.Workplane("XZ").moveTo(0, 0).lineTo(21.4, 0).spline([(19.4, 8), (13, 14.5), (0, 16.8)], includeCurrent=True).close().revolve(360, (0, 0, 0), (0, 1, 0)).translate((0, 0, 3))
    return base.union(dome.cut(inner))

def nose_x(af):
    """x positions (mm) that keep the forward lidar and the camera 0.8 mm behind the sloped nose window."""
    R0, H = af["CAN_R0"], af["CAN_H"]
    c22 = math.cos(math.radians(22.5))
    Rz = lambda z: R0 - 2 * min(z, H * 0.26) / (H * 0.26) if z <= H * 0.26 else R0 - 2 - 12 * (z - H * 0.26) / (H * 0.61 - H * 0.26)
    x9, x35 = c22 * Rz(9), c22 * Rz(35)
    x_in = lambda z: x9 - 2.0 - 0.75 - (x9 - x35) * (z - 9) / 26.0
    lidar_zc = 21.0
    lidar_xc = x_in(lidar_zc + 10.625) - 0.8 - 6.25
    upright = lidar_xc - 6.25 - 1.5
    cam_x = x_in(32.0) - 0.8 - 15.0
    return {"lidar_xc": lidar_xc, "lidar_zc": lidar_zc, "upright": upright, "cam_x": cam_x, "cam_z": 22.0}

def nose_bracket(af):
    n = nose_x(af); xu = n["upright"]
    b = box(30, 64, 3, xu - 10, 0, 0, centered=(True, True, False)).edges("|Z").fillet(3)
    b = b.union(box(3, 64, 34, xu, 0, 0, centered=(True, True, False)))
    b = b.cut(box(4, 30, 15, xu, -10, n["lidar_zc"]))                       # lidar connector window (the body rests on the frame)
    b = b.cut(box(4, 22, 24, xu, 19, n["cam_z"] - 0.5))                      # camera passes through
    b = b.cut(cq.Workplane("XY").pushPoints([(xu - 10, -10), (xu - 10, 10)]).circle(1.7).extrude(3))
    inr = af["CAN_R0"] * math.cos(math.radians(22.5))
    b = b.cut(box(19, 37, 7.5, inr - 12, 0, 0, centered=(True, True, False)))             # notch round the canopy front catch (taller canopies move the bracket forward)
    under = [(x, y) for (x, y) in clamp_bolt_points(af) if xu - 26 < x < xu + 6 and abs(y) < 33]
    if under:
        b = b.cut(cq.Workplane("XY").pushPoints(under).circle(3.6).extrude(3.2))           # clearance for clamp screw heads
    return b

def up_lidar_cradle(af):
    H = af["CAN_H"]
    z0 = H - 18.1                                                     # plate under the lidar; walls glued to the roof
    c = box(26, 40, 2, 10, 0, z0, centered=(True, True, False))
    c = c.union(box(26, 3, H - 3.3 - z0, 10, 21.5, z0, centered=(True, True, False))).union(box(26, 3, H - 3.3 - z0, 10, -21.5, z0, centered=(True, True, False)))
    return c.cut(box(7, 13, 2, 14, 0, z0, centered=(True, True, False)))      # connector slot

def tof_pod():
    p = box(22, 12, 24, 0, 0, 0).edges("|Y").fillet(3).cut(box(18, 9, 20, 0, -1.5, 0)).cut(box(8, 5, 6, 0, 5.3, 2))
    return p.union(box(22, 6, 3, 0, -9, 10.5))

def flow_pod():
    """Pod built along x around the origin; placed turned 90 degrees at (0, FLOW_Y)."""
    p = box(42, 30, 22, 0, 0, -11).edges("|Z").fillet(4).cut(box(35, 23, 18, 0, 0, -12)).cut(box(26, 12, 6, 0, 0, -21))
    return p.cut(cq.Workplane("XY").pushPoints([(-12.15, 0), (12.15, 0)]).circle(1.5).extrude(4).translate((0, 0, -4)))     # M3 self-tapping pilot

def winch_housing():
    h = box(66, 46, 30, 0, 0, -15).edges("|Z").fillet(5).cut(box(62, 42, 27, 0, 0, -16.5))
    h = h.cut(cylZ(10, 4, 0, 0, -30)).union(tubeZ(18, 10, 8, 0, 0, -38).union(cq.Workplane("XY").add(cq.Solid.makeCone(9, 5, 8, cq.Vector(0, 0, -38)))).cut(cylZ(6, 20, 0, 0, -40)))
    for (x, y) in [(x, y) for x in (-26, 26) for y in (-17, 17)]:
        h = h.union(cylZ(8.5, 7, x, y, -7))
    h = h.cut(cq.Workplane("XY").pushPoints([(x, y) for x in (-26, 26) for y in (-17, 17)]).circle(2.3).extrude(6).translate((0, 0, -6)))
    for (x, y) in [(x, y) for x in (-15.25, 15.25) for y in (-15.25, 15.25)]:
        h = h.cut(cylZ(10, 6, x, y, -6))
    return h

def rod_rail(af):
    """Rail under the bottom plate with 3 empty guides. Pockets clear the arm-clamp nuts and screw tips above it."""
    r = box(240, 16, 6, 0, RAIL_Y, -3).edges("|Z").fillet(3)
    for gx in (-100, 0, 100):
        g = box(26, 22, 26, gx, RAIL_Y, -6 - 13).edges("|X").fillet(3).cut(cylX(12.4, 30, gx - 15, RAIL_Y, -6 - 15))
        r = r.union(g)
    r = r.cut(cq.Workplane("XY").pushPoints([(x, RAIL_Y) for x in RAIL_SCREWS_X]).circle(2.0).extrude(6).translate((0, 0, -6)))     # heat-set insert holes
    pockets = [(x, y) for (x, y) in clamp_bolt_points(af) if abs(y - RAIL_Y) < 8 + 5.5 and abs(x) < 125]
    if pockets:
        r = r.cut(cq.Workplane("XY").pushPoints(pockets).circle(5.0).extrude(9).translate((0, 0, -9)))
    return r

def gear_socket(direction):
    """Printed leg socket; the leg leaves along 'direction' (unit vector, pointing down/out)."""
    s = box(28, 28, 10, 0, 0, -5).edges("|Z").fillet(4)
    s = s.cut(cq.Workplane("XY").pushPoints([(-7, 0), (7, 0)]).circle(1.7).extrude(10).translate((0, 0, -10)))
    boss = tube_between((0, 0, -6), (direction[0] * 30, direction[1] * 30, -6 + direction[2] * 30), 18, 0)
    bore = tube_between((direction[0] * 6, direction[1] * 6, -6 + direction[2] * 6), (direction[0] * 40, direction[1] * 40, -6 + direction[2] * 40), 12.3, 0)
    return s.union(boss).cut(bore)

def gear_socket2(direction):
    """Landing-gear socket v2 (after FEA): 26 mm boss (was 18), 12 mm base, four M3 heat-set inserts
    on a 18 x 18 mm square (was two through-bolts 14 mm apart), conical root instead of a sharp step."""
    s = box(28, 28, 12, 0, 0, -6).edges("|Z").fillet(4)
    s = s.cut(cq.Workplane("XY").pushPoints([(x, y) for x in (-9, 9) for y in (-9, 9)]).circle(2.0).extrude(7.5).translate((0, 0, -7.5)))
    d = direction
    boss = tube_between((0, 0, -6), (d[0] * 34, d[1] * 34, -6 + d[2] * 34), 26, 0)
    root = cq.Workplane().add(cq.Solid.makeCone(14.0, 13.0, 9.0, cq.Vector(0, 0, -12), cq.Vector(*d)))
    bore = tube_between((d[0] * 6, d[1] * 6, -6 + d[2] * 6), (d[0] * 44, d[1] * 44, -6 + d[2] * 44), 12.3, 0)
    s = s.union(boss).union(root).cut(bore)
    # keep the top face flat and the insert holes open (the cone must not fill them)
    s = s.cut(box(40, 40, 10, 0, 0, 0, centered=(True, True, False)))
    s = s.cut(cq.Workplane("XY").pushPoints([(x, y) for x in (-9, 9) for y in (-9, 9)]).circle(2.0).extrude(7.5).translate((0, 0, -7.5)))
    return s

def brace_clip(p, v_leg, u):
    """Printed clip: a ring round the leg at p (leg direction v_leg) with a socket for the brace (direction u)."""
    p = np.array(p); v = np.array(v_leg); u = np.array(u)
    ring = tube_between(tuple(p - 8 * v), tuple(p + 8 * v), 19, 0)
    boss = tube_between(tuple(p), tuple(p + 15 * u), 15, 0)
    c = ring.union(boss)
    c = c.cut(tube_between(tuple(p - 14 * v), tuple(p + 14 * v), 12.2, 0)).cut(tube_between(tuple(p + 6.5 * u), tuple(p + 16 * u), 10.2, 0))
    return c

def gear_tjoint(v):
    up = (-v[0], -v[1], -v[2])
    t = cylX(20, 36, -18, 0, 0).union(tube_between((0, 0, 0), (up[0] * 24, up[1] * 24, up[2] * 24 + 2), 20, 0))
    t = t.cut(cylX(12.3, 40, -20, 0, 0)).cut(tube_between((up[0] * 5, up[1] * 5, up[2] * 5 + 2), (up[0] * 40, up[1] * 40, up[2] * 40 + 2), 12.3, 0))
    return t

# ================================================================== locker (Meituan-style, draft dimensions)
LOCKER = dict(W=660.0, H=2040.0, D=400.0, BASE=40.0, ROWS=[200] * 3 + [150] * 4 + [200] * 3, COLW=330.0, OPEN_W=260.0, DOOR_W=300.0)

def locker_parts():
    """Meituan-style 2-column, 10-row pickup locker (draft dimensions from maps/locker_map_draft.json).
    Front face is the plane x = 0; the cabinet extends to +x. Openings face -x (toward the drone)."""
    L = LOCKER
    parts = {}
    body = box(L["D"], L["W"], L["H"], L["D"] / 2, 0, 0, centered=(True, True, False)).edges("|X").fillet(6)
    z = L["BASE"]
    openings = []
    for r, h in enumerate(L["ROWS"]):
        for c, yc in enumerate((-L["COLW"] / 2, L["COLW"] / 2)):
            openings.append((r, c, yc, z + 9, h))
        z += h + 18
    for (r, c, yc, z0, h) in openings:
        body = body.cut(box(360, L["OPEN_W"], h, 180, yc, z0, centered=(True, True, False)).edges("|X").fillet(4))
    parts["body"] = body
    parts["openings"] = openings
    # dark liners at the back of each compartment, so the openings read as deep boxes
    liner = None
    for (r, c, yc, z0, h) in openings:
        b = box(2, L["OPEN_W"] - 2, h - 2, 359, yc, z0 + 1, centered=(True, True, False))
        liner = b if liner is None else liner.union(b)
    parts["liners"] = liner
    parts["plinth"] = box(3, L["W"] - 16, L["BASE"] - 10, -1.5, 0, 5, centered=(True, True, False))
    # roof: slab, yellow fascia, two front posts and a back plate
    roof = box(560, 780, 30, 200, 0, L["H"] + 70, centered=(True, True, False)).edges("|Z").fillet(10)
    parts["roof"] = roof
    parts["fascia"] = box(8, 780, 70, -84, 0, L["H"] + 45, centered=(True, True, False))
    parts["posts"] = box(30, 30, 70, 20, 345, L["H"], centered=(True, True, False)).union(box(30, 30, 70, 20, -345, L["H"], centered=(True, True, False)))         .union(box(30, 30, 70, 380, 345, L["H"], centered=(True, True, False))).union(box(30, 30, 70, 380, -345, L["H"], centered=(True, True, False)))
    # AprilTag plate from the map draft: 150 mm tag, centre 100 mm in from the left edge and 100 mm below the top
    parts["tag_plate"] = box(2, 170, 170, -1, L["W"] / 2 - 100, L["H"] - 100 - 85, centered=(True, True, False))
    return parts

def locker_door(h):
    """Door in hinge-free local coordinates: plate x in [-6, 0], centred on y = 0, bottom at z = 0."""
    H = h + 14
    d = box(6, LOCKER["DOOR_W"] - 4, H, -3, 0, 0, centered=(True, True, False)).edges("|X").fillet(3)
    d = d.cut(box(2.5, 70, 16, -6, 0, H * 0.5 - 8, centered=(True, True, False)).edges("|X").fillet(2))   # finger-pull recess
    for k in range(5):                                                                                       # vent slots
        d = d.cut(box(3, 4, 0.55 * H, -6, 60 + 9 * k, 0.22 * H, centered=(True, True, False)))
    return d

def locker_door_trim(h):
    H = h + 14
    plate = box(1.0, 46, 16, -6.5, -95, H - 26, centered=(True, True, False))         # number plate
    led = cylX(5, 1.2, -7.2, -95, H - 40)                                            # status LED
    return plate, led

# ================================================================== build an airframe
def build(kind, with_locker=False):
    af = AIRFRAMES[kind]
    B = Builder(f"meituan_drop_{kind}")
    B.light = af.get("LIGHT", False)
    B.pd = load_print_density(kind)
    N, RM, ANG = af["N"], af["RM"], af["ANG"]

    # ---------------- frame
    B.reg(f"{kind}:plate_top", plate(af, True)); B.reg(f"{kind}:plate_bottom", plate(af, False))
    B.place("frame", "top_plate_CF2mm", f"{kind}:plate_top", T(0, 0, GAP / 2), "carbon", density="CF", category="frame", source="CNC 2 mm 3K carbon plate (design, DXF from STEP)")
    B.place("frame", "bottom_plate_CF2mm", f"{kind}:plate_bottom", T(0, 0, -GAP / 2 - PT), "carbon", density="CF", category="frame", source="CNC 2 mm 3K carbon plate (design)")
    arm_len = RM + 14 - af["ARM_IN"]
    B.reg(f"{kind}:arm", tubeX(20, 18, arm_len, af["ARM_IN"], 0, 0))
    B.reg(f"{kind}:clamp_top", arm_clamp_half(af)); B.reg(f"{kind}:clamp_bot", arm_clamp_half(af).mirror("XY"))
    sad, cap, mpl = motor_mount(af)
    B.reg(f"{kind}:mm_saddle", sad); B.reg(f"{kind}:mm_cap", cap); B.reg(f"{kind}:mm_plate", mpl)
    B.reg(f"{kind}:endcap", arm_end_cap(af))
    r_esc = af["ARM_IN"] + 0.45 * (RM - af["ARM_IN"]) if N == 8 else af["ARM_IN"] + 0.50 * (RM - af["ARM_IN"])
    B.reg(f"{kind}:escpod", esc_pod(af, r_esc))
    l1 = r_esc - 30 - (af["PLATE_R"] - 6)
    B.reg(f"{kind}:loom1", cylX(6.0, l1, af["PLATE_R"] - 6, 0, -14.0))
    l2 = (RM - 22) - (r_esc + 30)
    B.reg(f"{kind}:loom2", cylX(5.0, l2, r_esc + 30, 0, -12.5))
    motor = mp.motor_x2216()
    for sub, (shape, color, mass) in motor.items():
        B.reg(f"motor:{sub}", shape)
    B.reg("prop:ccw", mp.prop_1045(1)); B.reg("prop:cw", mp.prop_1045(-1))
    esc = mp.esc_littlebee30()
    for sub, (shape, color, mass) in esc.items():
        B.reg(f"esc:{sub}", shape)
    for i, a in enumerate(ANG):
        g = f"arms/arm_{i+1}"
        Ra = RZ(a)
        B.place(g, f"arm_{i+1}_tube_CF20x18", f"{kind}:arm", Ra, "carbon", density="CF", category="frame", source=f"3K roll-wrapped carbon tube 20/18 mm x {arm_len:.0f} mm")
        B.place(g, f"arm_{i+1}_clamp_upper", f"{kind}:clamp_top", Ra, "petg_cf", density="PETG_CF_STRUCT", category="printed", printed=("Arm clamp, upper half", "PETG-CF, 5 walls, 60% gyroid"))
        B.place(g, f"arm_{i+1}_clamp_lower", f"{kind}:clamp_bot", Ra, "petg_cf", density="PETG_CF_STRUCT", category="printed", printed=("Arm clamp, lower half", "PETG-CF, 5 walls, 60% gyroid"))
        for along in clamp_along(af):
            for lat in (-CLAMP_LAT, CLAMP_LAT):
                ar = math.radians(a)
                x, y = along * math.cos(ar) - lat * math.sin(ar), along * math.sin(ar) + lat * math.cos(ar)
                B.bolt_through(g, f"arm_{i+1}_clamp_{along:.0f}_{lat}", x, y, Z_TOP, Z_BOT, 35)
        B.place(g, f"arm_{i+1}_mount_saddle", f"{kind}:mm_saddle", Ra, "petg_cf", density="PETG_CF_STRUCT", category="printed", printed=("Motor mount saddle", "PETG-CF, 6 walls, 80% gyroid"))
        B.place(g, f"arm_{i+1}_mount_cap", f"{kind}:mm_cap", Ra, "petg_cf", density="PETG_CF_STRUCT", category="printed", printed=("Motor mount clamp cap (nut traps)", "PETG-CF, 6 walls, 80% gyroid"))
        B.place(g, f"arm_{i+1}_motor_plate", f"{kind}:mm_plate", Ra, "petg_cf", density="PETG_CF_STRUCT", category="printed", printed=("Motor plate (16x19 M3 countersunk)", "PETG-CF, 100% infill"))
        for sx in (-1, 1):
            for sy in (-1, 1):
                ar = math.radians(a)
                lx, ly = RM + sx * 15, sy * 15
                x, y = lx * math.cos(ar) - ly * math.sin(ar), lx * math.sin(ar) + ly * math.cos(ar)
                B.shcs(g, f"arm_{i+1}_mount_screw_{sx}{sy}", 35, T(x, y, 17.0))
                B.nut(g, f"arm_{i+1}_mount_nut_{sx}{sy}", T(x, y, -9.0) * RZ(a) * RX(180))
        for (lx, ly) in [(RM + 8, 0), (RM - 8, 0), (RM, 9.5), (RM, -9.5)]:
            ar = math.radians(a)
            x, y = lx * math.cos(ar) - ly * math.sin(ar), lx * math.sin(ar) + ly * math.cos(ar)
            B.fhcs(g, f"arm_{i+1}_motor_screw_{lx:.0f}_{ly:.0f}", 8, T(x, y, 12.0) * RX(180))
        B.place(g, f"arm_{i+1}_end_cap", f"{kind}:endcap", Ra, "tpu_orange", density="TPU", category="printed", printed=("Arm end plug", "TPU 95A"))
        B.place(g, f"arm_{i+1}_esc_pod", f"{kind}:escpod", Ra, "petg_grey", density="PETG_SHELL", category="printed", printed=("ESC pod with snap rings", "PETG, 3 walls"))
        B.place(g, f"arm_{i+1}_loom_pdb_to_esc", f"{kind}:loom1", Ra, "loom", mass=8.0 * l1 / 200, category="wiring", source="14 AWG pair in braided sleeve")
        B.place(g, f"arm_{i+1}_loom_esc_to_motor", f"{kind}:loom2", Ra, "loom", mass=7.0 * l2 / 200, category="wiring", source="3x 18 AWG in braided sleeve")
        # motor at the tip, leads pointing to the centre
        mloc = RZ(a) * T(RM, 0, 17.0)
        for sub, (shape, color, mass) in motor.items():
            B.place(f"propulsion/motor_{i+1}", f"motor_{i+1}_{sub}", f"motor:{sub}", mloc, color, mass=mass, category="motor", source=SOURCES["motor"])
        d = 1 if i % 2 == 0 else -1
        ploc = RZ(a) * T(RM, 0, 17.0 + mp.PROP_SEAT_Z + 4.0)
        B.place(f"propulsion/prop_{i+1}", f"prop_{i+1}_{'CCW' if d == 1 else 'CW'}_Gemfan1045", "prop:ccw" if d == 1 else "prop:cw", ploc * RZ(30.0 * i),
                "prop_ccw" if d == 1 else "prop_cw", mass=15.7, category="prop", source=SOURCES["prop"], anim={"type": "spin", "dir": d})
        eloc = RZ(a) * T(r_esc, 0, -10 - 13 + 2.3 + 1.0)
        for sub, (shape, color, mass) in esc.items():
            B.place(g, f"arm_{i+1}_esc_{sub}", f"esc:{sub}", eloc, color, mass=mass, category="esc", source=SOURCES["esc"])

    # skirts between plates
    pts = polygon_pts(8, af["PLATE_R"], ANG[0])
    arm_set = {round(a % 360, 1) for a in ANG}
    for k in range(8):
        a0, a1 = ANG[0] + 45 * k, ANG[0] + 45 * (k + 1)
        p0, p1 = pts[k], pts[(k + 1) % 8]
        side = math.dist(p0, p1)
        trim0 = 26 if round(a0 % 360, 1) in arm_set else 12
        trim1 = 26 if round(a1 % 360, 1) in arm_set else 12
        length = side - trim0 - trim1
        ux, uy = (p1[0] - p0[0]) / side, (p1[1] - p0[1]) / side
        cxm = p0[0] + ux * (trim0 + length / 2)
        cym = p0[1] + uy * (trim0 + length / 2)
        nx, ny = -uy, ux                                    # inward normal (polygon CCW)
        ang = math.degrees(math.atan2(uy, ux))
        key = B.reg(f"{kind}:skirt_{int(length)}", skirt_panel(length))
        B.place("covers/skirts", f"skirt_{k+1}", key, T(cxm + nx * 5, cym + ny * 5, 0) * RZ(ang), "petg_grey", density="PETG_SHELL", category="printed",
                printed=("Side skirt (lips locate it between the plates)", "PETG, 2 walls"))

    # ---------------- canopy and covers
    B.reg(f"{kind}:canopy", canopy(af))
    B.place("covers/canopy", "canopy_shell", f"{kind}:canopy", T(0, 0, Z_TOP), "canopy", density="PETG_SHELL", category="printed", printed=("Canopy shell (print upright, tree supports inside)", "PETG, 1.6 mm wall (4 lines of 0.4 mm)"))
    B.reg(f"{kind}:win_nose", canopy_window(af, "nose")); B.reg(f"{kind}:win_top", canopy_window(af, "top"))
    B.place("covers/canopy", "nose_window_PC", f"{kind}:win_nose", T(0, 0, Z_TOP), "window", density="PC", category="cut", source="1.5 mm polycarbonate, laser cut")
    B.place("covers/canopy", "top_window_PC", f"{kind}:win_top", T(0, 0, Z_TOP), "window", density="PC", category="cut", source="1.2 mm polycarbonate")
    B.reg(f"{kind}:catch", canopy_catch(af))
    B.place("covers/canopy", "canopy_front_catch", f"{kind}:catch", T(0, 0, Z_TOP), "petg_cf", density="PETG_CF_STRUCT", category="printed", printed=("Canopy front catch", "PETG-CF, 3 walls, 25% gyroid"))
    inr = af["CAN_R0"] * math.cos(math.radians(22.5))
    for y in (-14.5, 14.5):
        B.bolt_through("covers/canopy", f"catch_{y:.0f}", inr - 12, y, Z_TOP + 7, Z_TOP - PT, 16)
    B.reg("qturn_stud", mp.qturn_stud()); B.reg("qturn_rec", mp.qturn_receptacle())
    for y in (11.7, -11.7):
        B.place("covers/canopy", f"quarter_turn_stud_{'L' if y > 0 else 'R'}", "qturn_stud", T(-af["CAN_R0"] + 22, y, Z_TOP + 3.0), "tpu_orange", density="PETG_SHELL", category="printed",
                printed=("Quarter-turn canopy stud (printed fastener)", "PETG, 100% infill"))
        B.place("covers/canopy", f"quarter_turn_receptacle_{'L' if y > 0 else 'R'}", "qturn_rec", T(-af["CAN_R0"] + 22, y, GAP / 2), "petg_cf", density="PETG_CF_STRUCT", category="printed",
                printed=("Quarter-turn receptacle (under top plate)", "PETG-CF, 100% infill"))

    # ---------------- battery and tray
    if af.get("BAT") == "cnhl8000":
        B.reg("tray8k", battery_tray_8k())
        B.place("power/battery", "battery_tray", "tray8k", T(0, 0, Z_TOP), "petg_cf", density="PETG_CF_STRUCT", category="printed", printed=("Battery tray, 8000 mAh (50 mm wide)", "PETG-CF, 3 walls, 25% gyroid"))
        B.reg("pad8k", box(48, 136, 1.5, 0, CNHL["y0"], 0, centered=(True, True, False)))
        B.place("power/battery", "battery_rubber_pad", "pad8k", T(0, 0, Z_TOP + 3), "rubber", density="RUBBER", category="bought", source="1.5 mm anti-slip silicone sheet")
    else:
        B.reg("tray", battery_tray())
        B.place("power/battery", "battery_tray", "tray", T(0, 0, Z_TOP), "petg_cf", density="PETG_CF_STRUCT", category="printed", printed=("Battery tray", "PETG-CF, 3 walls, 25% gyroid"))
        B.reg("pad", box(44, 130, 1.5, 0, 0, 0, centered=(True, True, False)))
        B.place("power/battery", "battery_rubber_pad", "pad", T(0, 0, Z_TOP + 3), "rubber", density="RUBBER", category="bought", source="1.5 mm anti-slip silicone sheet")
    for x in (-20, 20):
        for y in (-55, 55):
            B.fhcs("power/battery", f"tray_screw_{x}_{y}", 10, T(x, y, Z_TOP + 3))
            B.nut("power/battery", f"tray_nut_{x}_{y}", T(x, y, GAP / 2) * RX(180))
    if af.get("BAT") == "cnhl8000":
        bat = battery_cnhl8000()
        for sub, (shape, color, mass) in bat.items():
            B.reg(f"bat8k:{sub}", shape)
            B.place("power/battery", f"battery_{sub}", f"bat8k:{sub}", T(0, 0, Z_TOP + 4.5), color, mass=mass, category="battery", source=SOURCES["battery_cnhl8000"])
        for y in (-35, 35):
            key = B.reg(f"strap8k_{y}", strap_snug(y, Z_TOP + 4.5 + CNHL["H"]))
            B.place("power/battery", f"battery_strap_{y}", key, T(0, 0, 0), "rubber", density="RUBBER", category="bought", source="20 mm hook-and-loop strap with rubber grip")
        # mating XT90 in the frame gap + 12 AWG pigtail to the Hall sensor
        B.reg("xt90_f", box(21.6, 20, 10.8, 0, -41, 0))
        B.place("power/wiring", "xt90_female_pigtail_plug", "xt90_f", T(0, 0, 0), "xt60_yellow", mass=9.0, category="wiring")
        B.reg("pigtail8k", tube_between((0.0, -31.0, -1.0), (-38.0, -24.0, -7.0), 9.5, 0))
        B.place("power/wiring", "main_lead_12AWG_pair", "pigtail8k", T(0, 0, 0), "loom", mass=14.0, category="wiring")
    else:
        bat = battery_crosswise()
        for sub, (shape, color, mass) in bat.items():
            B.reg(f"batx:{sub}", shape)
            B.place("power/battery", f"battery_{sub}", f"batx:{sub}", T(0, 0, Z_TOP + 4.5), color, mass=mass, category="battery", source=SOURCES["battery"])
        for y in (-35, 35):
            key = B.reg(f"strapx_{y}", strap(y, Z_TOP, 33 + 4.5))
            B.place("power/battery", f"battery_strap_{y}", key, T(0, 0, 0), "rubber", density="RUBBER", category="bought", source="20 mm hook-and-loop strap with rubber grip")
        # mating XT60 in the frame gap + 12 AWG pigtail to the Hall sensor
        B.reg("xt60_f", box(15.8, 16, 8.1, 0, -42, 0))
        B.place("power/wiring", "xt60_female_pigtail_plug", "xt60_f", T(0, 0, 0), "xt60_yellow", mass=6.0, category="wiring")
        B.reg("pigtail", tube_between((0.0, -34.0, -1.0), (-38.0, -24.0, -7.0), 9.5, 0))
        B.place("power/wiring", "main_lead_12AWG_pair", "pigtail", T(0, 0, 0), "loom", mass=14.0, category="wiring")

    # ---------------- avionics between the plates
    fc = mp.fc_micoair743v2()
    for x in (-15.25, 15.25):
        for y in (-15.25, 15.25):
            B.reg("standoff6", mp.standoff_m3(6)); B.reg("standoff3", mp.standoff_m3(3)); B.reg("grommet", mp.grommet())
            B.place("avionics/stack", f"standoff_pdb_{x}_{y}", "standoff3", T(x, y, -GAP / 2), "nylon_white", density="NYLON", category="fastener")
            B.place("avionics/stack", f"standoff_fc_{x}_{y}", "standoff6", T(x, y, -GAP / 2 + 4.6), "nylon_white", density="NYLON", category="fastener")
            B.place("avionics/stack", f"grommet_{x}_{y}", "grommet", T(x, y, -GAP / 2 + 10.6), "rubber", density="RUBBER", category="fastener")
            B.shcs("avionics/stack", f"stack_screw_{x}_{y}", 25, T(x, y, -GAP / 2 + 17.6))
            B.fasteners["M3 nylon hex standoff 3 mm"] += 1; B.fasteners["M3 nylon hex standoff 6 mm"] += 1; B.fasteners["M3 silicone damping grommet"] += 1
            B.nut("avionics/stack", f"stack_nut_{x}_{y}", T(x, y, -GAP / 2 - PT) * RX(180))
    pdb = mp.pdb_8way(N)
    for sub, (shape, color, mass) in pdb.items():
        B.reg(f"pdb{N}:{sub}", shape)
        B.place("avionics/stack", f"pdb_{sub}", f"pdb{N}:{sub}", T(0, 0, -GAP / 2 + 3.0), color, mass=mass, category="power", source=f"{N}-way power distribution board")
    for sub, (shape, color, mass) in fc.items():
        B.reg(f"fc:{sub}", shape)
        B.place("avionics/stack", f"fc_{sub}", f"fc:{sub}", T(0, 0, -GAP / 2 + 12.4), color, mass=mass, category="avionics", source=SOURCES["fc"])
    hall = mp.hall_200a()
    for sub, (shape, color, mass) in hall.items():
        B.reg(f"hall:{sub}", shape)
        B.place("avionics/power", f"hall_sensor_200A_{sub}", f"hall:{sub}", T(-52, 0, -GAP / 2), color, mass=mass, category="power", source="200 A Hall current sensor (Taobao 39.20)")
    ub = mp.ubec_5v3a()
    for sub, (shape, color, mass) in ub.items():
        B.reg(f"ubec:{sub}", shape)
        B.place("avionics/power", f"ubec_{sub}", f"ubec:{sub}", T(48, 0, -GAP / 2), color, mass=mass, category="power", source="5 V / 3 A UBEC")
    rx = mp.rx_elrs_lite()
    for sub, (shape, color, mass) in rx.items():
        B.reg(f"rx:{sub}", shape)
        B.place("avionics/radio", f"rx_elrs_{sub}", f"rx:{sub}", T(0, 82, Z_TOP), color, mass=mass, category="avionics", source=SOURCES["rx"])

    # ---------------- sensors
    lu = mp.tf_luna()
    for sub, (shape, color, mass) in lu.items():
        B.reg(f"luna:{sub}", shape)
    B.reg(f"{kind}:nosebr", nose_bracket(af))
    B.place("sensors/nose", "nose_bracket", f"{kind}:nosebr", T(0, 0, Z_TOP), "petg_cf", density="PETG_CF_STRUCT", category="printed", printed=("Nose bracket (camera + forward lidar)", "PETG-CF, 3 walls, 25% gyroid"))
    nx = nose_x(af)
    for y in (-22, 22):
        B.bolt_through("sensors/nose", f"nose_bracket_{y}", nx["upright"] - 10, y * 10 / 22, Z_TOP + 3, GAP / 2, 10)
    for sub, (shape, color, mass) in lu.items():
        B.place("sensors/nose", f"lidar_forward_TF-Luna_{sub}", f"luna:{sub}", T(nx["lidar_xc"], -10, Z_TOP + nx["lidar_zc"]), color, mass=mass, category="sensor", source=SOURCES["luna"])
    cam = mp.xiao_esp32s3_sense()
    for sub, (shape, color, mass) in cam.items():
        B.reg(f"cam:{sub}", shape)
        B.place("sensors/nose", f"camera_XIAO_{sub}", f"cam:{sub}", T(nx["cam_x"], 19, Z_TOP + nx["cam_z"]) * RY(105), color, mass=mass, category="sensor", source=SOURCES["cam"])
    B.reg(f"{kind}:upcradle", up_lidar_cradle(af))
    B.place("sensors/top", "up_lidar_cradle", f"{kind}:upcradle", T(0, 0, Z_TOP), "petg_cf", density="PETG_CF_STRUCT", category="printed", printed=("Up-lidar cradle (glued in canopy)", "PETG-CF, 3 walls, 25% gyroid"))
    for sub, (shape, color, mass) in lu.items():
        B.place("sensors/top", f"lidar_up_TF-Luna_{sub}", f"luna:{sub}", T(10, 0, Z_TOP + af["CAN_H"] - 9.85) * RY(-90), color, mass=mass, category="sensor", source=SOURCES["luna"])
    tof = mp.vl53l1x_board()
    for sub, (shape, color, mass) in tof.items():
        B.reg(f"tof:{sub}", shape)
    B.reg("tofpod", tof_pod())
    pts8 = polygon_pts(8, af["PLATE_R"], ANG[0])
    ymax = max(p[1] for p in pts8) * (1 if N == 8 else 1)
    edge_y = af["PLATE_R"] * math.cos(math.radians(22.5)) if N == 8 else af["PLATE_R"] - 2
    for s in (1, -1):
        yp = s * (edge_y - 14)
        B.place("sensors/side", f"tof_pod_{'L' if s > 0 else 'R'}", "tofpod", T(0, yp, Z_BOT - 12) * RZ(0 if s > 0 else 180), "petg_grey", density="PETG_SHELL", category="printed", printed=("Side ToF pod", "PETG"))
        for sub, (shape, color, mass) in tof.items():
            B.place("sensors/side", f"tof_{'L' if s > 0 else 'R'}_VL53L1X_{sub}", f"tof:{sub}", T(0, yp + s * 2.2, Z_BOT - 12) * RZ(90 if s > 0 else -90), color, mass=mass, category="sensor", source=SOURCES["tof"])
    B.reg("flowpod", flow_pod())
    B.place("sensors/bottom", "flow_pod", "flowpod", T(0, FLOW_Y, Z_BOT) * RZ(90), "petg_grey", density="PETG_SHELL", category="printed", printed=("Flow sensor pod", "PETG"))
    fl = mp.mtf_01p()
    for sub, (shape, color, mass) in fl.items():
        B.reg(f"flow:{sub}", shape)
        B.place("sensors/bottom", f"flow_MTF-01P_{sub}", f"flow:{sub}", T(0, FLOW_Y, Z_BOT - 11.6) * RZ(90), color, mass=mass, category="sensor", source=SOURCES["flow"])
    for yy in (FLOW_Y - 12.15, FLOW_Y + 12.15):
        B.shcs("sensors/bottom", f"flow_screw_{yy:.0f}", 5, T(0, yy, -GAP / 2))
    # GPS mast
    B.reg("gpsbase", gps_mast_base()); B.reg("gpsmast", tubeZ(10, 8, 150)); B.reg("gpsdome", gps_dome())
    gx = -af["CAN_R0"] + 46
    B.place("avionics/gps", "gps_mast_folding_base", "gpsbase", T(gx, 0, Z_TOP), "petg_cf", density="PETG_CF_STRUCT", category="printed", printed=("GPS folding mast base", "PETG-CF, 3 walls, 25% gyroid"))
    for dx in (-10, 10):
        B.bolt_through("avionics/gps", f"gps_base_{dx}", gx + dx, 0, Z_TOP + 10, GAP / 2, 16)
    B.place("avionics/gps", "gps_mast_CF10x8", "gpsmast", T(gx, 0, Z_TOP + 6), "carbon", density="CF", category="frame", source="10/8 mm carbon tube, 150 mm")
    B.place("avionics/gps", "gps_dome_cover", "gpsdome", T(gx, 0, Z_TOP + 156), "white", density="PETG_SHELL", category="printed", printed=("GPS dome cover", "PETG white, 1.6 mm"))
    gps = mp.gps_hfk_c1()
    for sub, (shape, color, mass) in gps.items():
        B.reg(f"gps:{sub}", shape)
        B.place("avionics/gps", f"gps_HFK-C1_{sub}", f"gps:{sub}", T(gx, 0, Z_TOP + 162.5), color, mass=mass, category="avionics", source=SOURCES["gps"])

    # ---------------- payload: winch (rod rail left empty on purpose)
    B.reg("winchbox", winch_housing())
    B.place("payload/winch", "winch_housing", "winchbox", T(0, 0, Z_BOT), "petg_cf", density="PETG_CF_STRUCT", category="printed", printed=("Winch housing with line funnel", "PETG-CF, 3 walls, 25% gyroid"))
    for x in (-26, 26):
        for y in (-17, 17):
            B.shcs("payload/winch", f"winch_screw_{x}_{y}", 8, T(x, y, -GAP / 2))
            B.insert("payload/winch", f"winch_insert_{x}_{y}", T(x, y, Z_BOT))
    n20 = mp.n20_gearmotor()
    for sub, (shape, color, mass) in n20.items():
        B.reg(f"n20:{sub}", shape)
        B.place("payload/winch", f"winch_N20_{sub}", f"n20:{sub}", T(-16, 0, Z_BOT - 16.5), color, mass=mass, category="payload", source="N20 gear motor (batch 2)")
    B.reg("spool", cylX(18, 18, -9, 0, 0).union(cylX(24, 2, -11, 0, 0)).union(cylX(24, 2, 9, 0, 0)).cut(cylX(3.2, 10, -11, 0, 0)))
    B.place("payload/winch", "winch_spool", "spool", T(6, 0, Z_BOT - 16.5), "petg_grey", density="PETG_SHELL", category="printed", printed=("Winch spool", "PETG"))
    tb = mp.tb6612_board()
    for sub, (shape, color, mass) in tb.items():
        B.reg(f"tb:{sub}", shape)
        B.place("payload/winch", f"winch_TB6612_{sub}", f"tb:{sub}", T(10, 19, Z_BOT - 16.5) * RX(90), color, mass=mass, category="payload", source="TB6612 driver (batch 2)")
    B.reg("hookdock", cylZ(14, 10, 0, 0, -10).union(cq.Workplane("XY").add(cq.Solid.makeCone(4, 7, 10, cq.Vector(0, 0, -20)))))
    B.place("payload/winch", "line_hook_docked", "hookdock", T(0, 0, Z_BOT - 40), "alu_silver", mass=6.0, category="payload", source="swivel snap hook on PE line, docked in the funnel")
    B.reg(f"{kind}:rail", rod_rail(af))
    B.place("payload/rod_rail_EMPTY", "rod_rail_with_empty_guides", f"{kind}:rail", T(0, 0, Z_BOT), "petg_cf", density="PETG_CF_STRUCT", category="printed",
            printed=("Rod rail with 3 guides (rod left out: rod under redesign)", "PETG-CF, 3 walls, 25% gyroid"))
    for x in RAIL_SCREWS_X:
        B.shcs("payload/rod_rail_EMPTY", f"rail_screw_{x:.0f}", 8, T(x, RAIL_Y, -GAP / 2))
        B.insert("payload/rod_rail_EMPTY", f"rail_insert_{x:.0f}", T(x, RAIL_Y, Z_BOT))

    # ---------------- landing gear
    for j, (sx, sy) in enumerate(af["SOCKETS"]):
        top = (sx, sy, Z_BOT - 6)
        bot = (math.copysign(af["SKID_X"], sx), math.copysign(af["SKID_Y"], sy), Z_BOT - af["GEAR_H"])
        v = np.array(bot) - np.array(top); v = v / np.linalg.norm(v)
        key = B.reg(f"{kind}:socket_{j}", gear_socket2(tuple(v)))
        B.place("landing_gear", f"gear_socket_{j+1}", key, T(sx, sy, Z_BOT), "petg_cf", density="PETG_CF_STRUCT", category="printed",
                printed=("Landing-gear socket v2 (26 mm boss, 4 inserts)", "PETG-CF, 100% infill, print base-down"))
        for dx in (-9, 9):
            for dy in (-9, 9):
                B.shcs("landing_gear", f"gear_socket_{j+1}_screw_{dx}_{dy}", 8, T(sx + dx, sy + dy, -GAP / 2))
                B.insert("landing_gear", f"gear_socket_{j+1}_insert_{dx}_{dy}", T(sx + dx, sy + dy, Z_BOT))
        leg_top = (sx + v[0] * 10, sy + v[1] * 10, Z_BOT - 6 + v[2] * 10)
        leg_end = (bot[0] - v[0] * 6, bot[1] - v[1] * 6, bot[2] - v[2] * 6)
        key = B.reg(f"{kind}:leg_{j}", tube_between(leg_top, leg_end, 12, 10))
        B.place("landing_gear", f"gear_leg_{j+1}_CF12x10", key, T(0, 0, 0), "carbon", density="CF", category="frame", source="12/10 mm carbon tube")
        tj = B.reg(f"{kind}:tjoint_{j}", gear_tjoint(tuple(v)))
        B.place("landing_gear", f"gear_tjoint_{j+1}", tj, T(bot[0], bot[1], bot[2] - 2), "petg_cf", density="PETG_CF_STRUCT", category="printed", printed=("Skid T-joint", "PETG-CF, 3 walls, 25% gyroid"))
    for s in (1, -1):
        key = B.reg(f"{kind}:skid", tubeX(12, 10, af["SKID_L"], -af["SKID_L"] / 2, 0, 0))
        B.place("landing_gear", f"skid_{'L' if s > 0 else 'R'}_CF12x10", key, T(0, s * af["SKID_Y"], Z_BOT - af["GEAR_H"] - 2), "carbon", density="CF", category="frame", source="12/10 mm carbon tube")
        for e in (1, -1):
            key = B.reg("skidplug", cylX(9.8, 8, -8, 0, 0).union(cylX(12.5, 9, 0, 0, 0).edges(">X").fillet(4)))
            B.place("landing_gear", f"skid_cap_{s}_{e}", "skidplug", T(e * af["SKID_L"] / 2, s * af["SKID_Y"], Z_BOT - af["GEAR_H"] - 2) * RZ(0 if e > 0 else 180), "tpu_orange", density="TPU", category="printed", printed=("Skid end plug / foot", "TPU 95A"))
        sx0, sy0 = af["SOCKETS"][0]
        top = np.array([sx0, s * abs(sy0), Z_BOT - 6.0]); bot = np.array([af["SKID_X"], s * af["SKID_Y"], Z_BOT - af["GEAR_H"]])
        a = top + 0.5 * (bot - top); vl = (bot - top) / np.linalg.norm(bot - top)
        b = np.array([-a[0], a[1], a[2]]); vlb = np.array([-vl[0], vl[1], vl[2]])
        u = (b - a) / np.linalg.norm(b - a)
        for (pt, vv, uu, tag) in ((a, vl, u, "front"), (b, vlb, -u, "rear")):
            ck = B.reg(f"{kind}:brace_clip_{s}_{tag}", brace_clip(tuple(pt), tuple(vv), tuple(uu)))
            B.place("landing_gear", f"brace_clip_{'L' if s > 0 else 'R'}_{tag}", ck, T(0, 0, 0), "petg_cf", density="PETG_CF_STRUCT", category="printed",
                    printed=("Brace clip (ring on the leg + brace socket)", "PETG-CF, 3 walls, 25% gyroid"))
        key = B.reg(f"{kind}:brace_{s}", tube_between(tuple(b - 8.0 * u), tuple(a + 8.0 * u), 10, 8))
        B.place("landing_gear", f"brace_{'L' if s > 0 else 'R'}_CF10x8", key, T(0, 0, 0), "carbon", density="CF", category="frame", source="10/8 mm carbon tube")

    B.bom.append({"group": "misc", "part": "silicone wire offcuts, solder, zip ties, foam tape, Loctite (allowance)", "category": "allowance", "mass_g": 35.0, "x": 0, "y": 0, "z": 0, "source": "estimate"})
    return B, af

def export_meshes(shapes, out):
    """Tessellate every unique shape once; instances reuse them through their 4x4 matrices."""
    meshes = {}
    for key, s in shapes.items():
        V, N_, F = [], [], []
        off = 0
        tol = 0.25 if key.startswith("prop") else 0.12
        for face in s.Faces():
            vs, tris = face.tessellate(tol, 0.3)
            if not tris:
                continue
            vv = np.array([[v.x, v.y, v.z] for v in vs], dtype=np.float32)
            tt = np.array(tris, dtype=np.int64)
            fn = np.cross(vv[tt[:, 1]] - vv[tt[:, 0]], vv[tt[:, 2]] - vv[tt[:, 0]])
            vn = np.zeros_like(vv)
            for c in range(3):
                np.add.at(vn, tt[:, c], fn)
            nrm = np.linalg.norm(vn, axis=1, keepdims=True); nrm[nrm == 0] = 1
            V.append(vv); N_.append((vn / nrm).astype(np.float32)); F.append(tt + off); off += len(vv)
        if V:
            meshes[key] = (np.concatenate(V), np.concatenate(N_), np.concatenate(F).astype(np.uint32))
    np.savez_compressed(out + "_meshes.npz", **{f"{k}|V": v[0] for k, v in meshes.items()}, **{f"{k}|N": v[1] for k, v in meshes.items()}, **{f"{k}|F": v[2] for k, v in meshes.items()})

def write_drone_outputs(kind):
    B, af = build(kind)
    root = B.finish()
    out = f"meituan_drop_{kind}_final"
    root.export(out + ".step")
    tot = sum(r["mass_g"] for r in B.bom)
    cg = [sum(r["mass_g"] * r[c] for r in B.bom) / tot for c in ("x", "y", "z")]
    with open(out + "_parts.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["group", "part", "category", "mass_g", "x", "y", "z", "source"]); w.writeheader(); w.writerows(B.bom)
    json.dump({"airframe": af["label"], "total_g": round(tot, 1), "cg_mm": [round(c, 1) for c in cg], "instances": len(B.inst), "unique_shapes": len(B.shapes),
               "printed": B.printed, "fasteners": dict(B.fasteners)}, open(out + "_summary.json", "w"), indent=1)
    export_meshes(B.shapes, out)
    json.dump({"instances": B.inst, "colors": COL}, open(out + "_instances.json", "w"))
    print(f"{out}: {len(B.inst)} parts ({len(B.shapes)} unique), {tot:.0f} g, CG {cg[0]:.1f} {cg[1]:.1f} {cg[2]:.1f}")
    return B, af, root

if __name__ == "__main__":
    write_drone_outputs(sys.argv[1])
