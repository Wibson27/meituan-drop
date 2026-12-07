"""Meituan-Drop part library (CadQuery). Every function returns parts in LOCAL coordinates, mm.
Bought parts follow published sizes (sources in md_build.SOURCES); designed parts are ours."""
import math
import cadquery as cq

# ------------------------------------------------------------------ primitives
def box(l, w, h, x=0, y=0, z=0, centered=(True, True, True)):
    return cq.Workplane("XY").box(l, w, h, centered=centered).translate((x, y, z))

def rbox(l, w, h, r, x=0, y=0, z=0):
    """Box with vertical edges rounded (r), centred in x,y, bottom at z."""
    b = cq.Workplane("XY").box(l, w, h, centered=(True, True, False))
    if r > 0:
        b = b.edges("|Z").fillet(r)
    return b.translate((x, y, z))

def cylZ(d, h, x=0, y=0, z=0):
    return cq.Workplane("XY").circle(d / 2).extrude(h).translate((x, y, z))

def cylX(d, h, x=0, y=0, z=0):
    return cq.Workplane("YZ").circle(d / 2).extrude(h).translate((x, y, z))

def cylY(d, h, x=0, y=0, z=0):          # extrudes towards +Y
    return cq.Workplane("XZ").circle(d / 2).extrude(-h).translate((x, y, z))

def tubeZ(od, idd, h, x=0, y=0, z=0):
    return cq.Workplane("XY").circle(od / 2).circle(idd / 2).extrude(h).translate((x, y, z))

def tubeX(od, idd, h, x=0, y=0, z=0):
    return cq.Workplane("YZ").circle(od / 2).circle(idd / 2).extrude(h).translate((x, y, z))

def hexZ(af, h, x=0, y=0, z=0):
    return cq.Workplane("XY").polygon(6, af / math.cos(math.radians(30))).extrude(h).translate((x, y, z))

def rotZ(s, deg):
    return s.rotate((0, 0, 0), (0, 0, 1), deg)

def tube_between(p1, p2, od, idd):
    v = cq.Vector(*p2) - cq.Vector(*p1)
    L = v.Length
    s = cq.Workplane("XY").circle(od / 2).circle(idd / 2).extrude(L) if idd > 0 else cq.Workplane("XY").circle(od / 2).extrude(L)
    ax = cq.Vector(0, 0, 1).cross(v)
    if ax.Length > 1e-9:
        s = s.rotate((0, 0, 0), ax.toTuple(), math.degrees(math.acos(max(-1.0, min(1.0, v.z / L)))))
    elif v.z < 0:                                  # straight down: flip (the cross product is zero here)
        s = s.rotate((0, 0, 0), (1, 0, 0), 180)
    return s.translate(p1)

def polygon_pts(n, r, rot_deg):
    return [(r * math.cos(math.radians(rot_deg + 360 * k / n)), r * math.sin(math.radians(rot_deg + 360 * k / n))) for k in range(n)]

# ------------------------------------------------------------------ fasteners (ISO metric)
def shcs_m3(L):
    """DIN 912 M3 socket head cap screw. Under-head plane at z=0, head up, shank down."""
    head = cylZ(5.5, 3.0).edges(">Z").chamfer(0.3).cut(hexZ(2.5, 1.6, z=1.4))
    return head.union(cylZ(3.0, L, z=-L))

def fhcs_m3(L):
    """DIN 7991 M3 countersunk screw. Top flush at z=0."""
    head = cq.Workplane("XY").add(cq.Solid.makeCone(1.5, 3.0, 1.7, cq.Vector(0, 0, -1.7)))
    head = head.cut(hexZ(2.0, 1.2, z=-1.2))
    return head.union(cylZ(3.0, L - 1.7, z=-L))

def nyloc_m3():
    """DIN 985 M3 nyloc nut, bottom face z=0."""
    steel = hexZ(5.5, 3.0).cut(cylZ(3.0, 3.0))
    ring = cylZ(5.0, 1.0, z=3.0).cut(cylZ(3.0, 1.0, z=3.0))
    return steel, ring

def insert_m3():
    """Brass heat-set insert M3 x 5.7 mm (Ruthex-style), top flush z=0."""
    s = cylZ(4.6, 5.7, z=-5.7).cut(cylZ(3.0, 5.7, z=-5.7))
    for zc in (-1.2, -3.6):
        s = s.cut(cylZ(5.0, 0.8, z=zc).cut(cylZ(4.0, 0.8, z=zc)))
    return s

def standoff_m3(L):
    return hexZ(5.0, L).cut(cylZ(3.0, L))

def grommet():
    g = cylZ(7.5, 1.6).union(cylZ(4.0, 2.8, z=1.6)).union(cylZ(7.5, 1.6, z=4.4))
    return g.cut(cylZ(3.0, 6.0))

def qturn_stud():
    """Printed quarter-turn canopy fastener: knurled head, shank, two cam lugs. Head bottom at z=0."""
    head = cylZ(14, 4.5)
    for k in range(16):
        a = 2 * math.pi * k / 16
        head = head.cut(cylZ(1.6, 4.5, 7.2 * math.cos(a), 7.2 * math.sin(a)))
    head = head.cut(box(9, 1.6, 1.6, z=4.5 - 0.8))          # screwdriver slot
    shank = cylZ(6, 10, z=-10)
    lugs = box(11, 2.4, 2.0, z=-9.0)
    return head.union(shank).union(lugs)

def qturn_receptacle():
    """Printed receptacle under the top plate: boss with key slot and 90-degree cam ramp. Top at z=0."""
    r = cylZ(18, 8, z=-8).cut(cylZ(6.4, 8, z=-8)).cut(box(11.6, 2.8, 8, z=-4))
    r = r.cut(cylZ(13, 3.0, z=-8))                            # lug pocket under the ramp
    return r

# ------------------------------------------------------------------ SunnySky X2216 III KV880 (short shaft)
def motor_x2216():
    """Base bottom at z=0, shaft up. Ø27.7 bell, 34 mm body, 3.175 mm shaft, M3 16/19 base pattern."""
    P = {}
    base = cylZ(28, 4.0)
    base = base.cut(cq.Workplane("XY").pushPoints([(8, 0), (-8, 0), (0, 9.5), (0, -9.5)]).circle(1.6).extrude(4.0))
    for k in range(3):
        a = math.radians(60 + 120 * k)
        base = base.cut(cylZ(5.5, 4.0, 10.6 * math.cos(a), 10.6 * math.sin(a)))
    base = base.union(cylZ(10, 8.0, z=0))                    # bearing tube
    P["base"] = (base, "alu_silver", 9.0)
    core = cylZ(22, 15, z=7.0).cut(cylZ(8.5, 15, z=7.0))
    for k in range(12):
        a = 360 * k / 12 + 15
        core = core.cut(rotZ(box(6.5, 2.4, 15, 8.8, 0, 14.5), a))
    P["stator"] = (core, "steel_dark", 17.0)
    wind = None
    for k in range(12):
        w = rotZ(box(4.2, 4.6, 16.2, 7.6, 0, 14.5), 360 * k / 12)
        wind = w if wind is None else wind.union(w)
    P["windings"] = (wind, "copper", 9.5)
    mags = None
    for k in range(14):
        m = rotZ(box(1.5, 4.6, 17.5, 12.35, 0, 15.0), 360 * k / 14)
        mags = m if mags is None else mags.union(m)
    P["magnets"] = (mags, "steel_dark", 6.0)
    bell = cylZ(27.7, 25.0, z=5.5).cut(cylZ(25.7, 23.8, z=5.5))
    for k in range(6):
        a = 60 * k
        bell = bell.cut(cq.Workplane("XY").slot2D(7.5, 3.6, a).extrude(1.2).translate((7.8 * math.cos(math.radians(a)), 7.8 * math.sin(math.radians(a)), 29.3)))
    bell = bell.cut(cylZ(28, 0.5, z=8.0).cut(cylZ(27.1, 0.5, z=8.0)))      # cosmetic groove
    bell = bell.union(cylZ(10.5, 2.0, z=30.5))
    P["bell"] = (bell, "anodised_black", 19.0)
    P["shaft"] = (cylZ(3.175, 33.0, z=2.0), "steel", 2.0)
    collet = cylZ(11, 2.0, z=32.5).union(cq.Workplane("XY").add(cq.Solid.makeCone(4.0, 3.2, 2.5, cq.Vector(0, 0, 34.5))))
    collet = collet.union(cylZ(5.0, 11.0, z=37.0))
    P["prop_collet_M5"] = (collet, "alu_silver", 3.0)
    P["prop_nut_M5"] = (hexZ(8.0, 5.0, z=45.8).union(cylZ(10, 0.8, z=45.0)).cut(cylZ(5.0, 6.0, z=45.0)), "alu_silver", 1.5)
    wires = None
    for k, y in enumerate((-3.0, 0.0, 3.0)):
        w = cylX(2.2, 16, -14 - 16 + 2, y, 1.4)
        wires = w if wires is None else wires.union(w)
    P["leads_18AWG"] = (wires, "wire_black", 1.0)
    return P                                                # 67.5 g as published

PROP_SEAT_Z = 37.0          # prop hub bottom above motor base

# ------------------------------------------------------------------ Gemfan 1045 (D 254 mm, P 4.5 in)
def prop_1045(direction=1):
    """Hub centred at origin (hub 8 mm thick, z -4..4), blades in the XY plane. direction=+1 CCW, -1 CW."""
    P = 114.3
    st = [6.5, 10, 16, 24, 34, 46, 60, 74, 88, 100, 110, 118, 123, 126.2]
    ch = [11.0, 15.5, 19.5, 21.5, 22.0, 21.0, 19.0, 16.5, 14.0, 11.6, 9.6, 7.6, 5.6, 2.6]
    us = [0.42, 0.40, 0.34, 0.24, 0.10, -0.06, -0.22, -0.38, -0.50, -0.58]
    secs = []
    for r, c in zip(st, ch):
        th = math.atan(P / (2 * math.pi * r))
        t = c * (0.16 if r < 12 else 0.12 if r < 30 else 0.095 if r < 80 else 0.075)
        top = []
        for u in us:
            s = (0.42 - u) / 1.0
            camber = 0.035 * c * math.sin(math.pi * min(max(s, 0), 1))
            thick = t * (1.6 * math.sqrt(max(s, 0)) * (1 - s) ** 0.9 + 0.04)
            top.append((u * c, camber + thick * 0.55))
        bot = []
        for u in reversed(us[1:-1]):
            s = (0.42 - u) / 1.0
            camber = 0.035 * c * math.sin(math.pi * min(max(s, 0), 1))
            thick = t * (1.6 * math.sqrt(max(s, 0)) * (1 - s) ** 0.9 + 0.04)
            bot.append((u * c, camber - thick * 0.45))
        pts = []
        for (u, v) in top + bot:
            x = -direction * (u * math.cos(th) - v * math.sin(th))
            z = u * math.sin(th) + v * math.cos(th)
            pts.append(cq.Vector(x, r, z))
        secs.append(cq.Wire.makePolygon(pts + [pts[0]]))
    blade = cq.Workplane().add(cq.Solid.makeLoft(secs, False))
    hub = cylZ(14, 8, z=-4).union(cylZ(16.5, 1.2, z=-4)).cut(cylZ(6.0, 8, z=-4))
    p = hub.union(blade).union(blade.rotate((0, 0, 0), (0, 0, 1), 180))
    return p

# ------------------------------------------------------------------ electronics (published outlines)
def esc_littlebee30():
    """FVT LittleBee-Spring 30A: 35 x 17 x 4 mm in shrink, 9.5 g with leads. Length along X, centred."""
    P = {}
    P["shrink"] = (rbox(36, 17.5, 4.6, 1.5, z=-2.3), "shrink_blue", 6.5)
    P["lead_red"] = (cylX(2.2, 40, -18 - 40, 3.5, 0), "wire_red", 1.3)
    P["lead_black"] = (cylX(2.2, 40, -18 - 40, -3.5, 0), "wire_black", 1.3)
    P["signal_lead"] = (cylX(1.0, 44, -18 - 44, 0, 1.2), "wire_white", 0.4)
    return P

def fc_micoair743v2():
    """MicoAir743 V2: 36 x 36 x 8 mm, 30.5 mm pattern, phi 4 mm holes, 10 g. PCB bottom at z=0."""
    pcb = rbox(36, 36, 1.6, 2.0).cut(cq.Workplane("XY").pushPoints([(x, y) for x in (-15.25, 15.25) for y in (-15.25, 15.25)]).circle(2.0).extrude(1.6))
    comps = box(14, 14, 1.4, -2, 2, 1.6, centered=(True, True, False))                         # STM32H743VIT6 LQFP100
    comps = comps.union(box(3, 3, 1.0, 9, -9, 1.6, centered=(True, True, False))).union(box(3, 3, 1.0, 9, -4, 1.6, centered=(True, True, False)))   # dual IMU
    comps = comps.union(box(9.0, 7.5, 3.2, -15.5, -3, 1.6, centered=(True, True, False)))      # USB-C
    comps = comps.union(box(11, 12, 1.8, 4, 6, -1.8, centered=(True, True, False)))            # SD slot (bottom)
    gh = None
    for (x, y, n, ang) in [(0, 16.0, 6, 0), (0, -16.0, 8, 0), (16.0, 3, 6, 90), (16.0, -6.5, 4, 90), (-16.0, 6.0, 6, 90)]:
        L = n * 1.25 + 3.0
        g = box(L, 4.25, 4.4, 0, 0, 1.6, centered=(True, True, False))
        g = rotZ(g, ang).translate((x, y, 0))
        gh = g if gh is None else gh.union(g)
    baro = box(6, 6, 3.0, -9, -9, 1.6, centered=(True, True, False))
    arrow = cq.Workplane("XY").polyline([(10, 0), (4, 3), (4, -3)]).close().extrude(0.1).translate((0, 0, 1.6))
    return {"pcb": (pcb, "pcb_black", 5.0), "mcu_ics": (comps, "ic_black", 3.0), "connectors_GH": (gh, "connector_white", 1.5),
            "baro_foam": (baro, "foam_yellow", 0.2), "arrow_silk": (arrow, "silk_white", 0.0)}

def gps_hfk_c1():
    """HFK-C1 u-blox M10 + IST8310: 20 x 20 x 8 mm. Ceramic patch on top. Bottom z=0."""
    return {"pcb": (box(20, 20, 1.2, z=0, centered=(True, True, False)), "pcb_blue", 2.5),
            "patch": (box(18, 18, 4.0, z=1.2, centered=(True, True, False)).union(box(12, 12, 0.1, z=5.2, centered=(True, True, False))), "ceramic", 5.0),
            "connector": (box(8.3, 4.3, 3.0, 0, -6, -3.0, centered=(True, True, False)), "connector_white", 0.5)}

def rx_elrs_lite():
    """BETAFPV ELRS Lite 2.4G (flat ceramic antenna): 11 x 10 x 3 mm, 0.46 g."""
    return {"pcb": (box(11, 10, 1.0, centered=(True, True, False)), "pcb_black", 0.3),
            "rf_ics": (box(4, 4, 0.9, -2, 0, 1.0, centered=(True, True, False)).union(box(3.2, 1.6, 1.0, 3.5, 0, 1.0, centered=(True, True, False))), "ceramic", 0.16)}

def tf_luna():
    """Benewake TF-Luna: 35 x 21.25 x 12.5 mm, <5 g. Lens face towards +X. Centred."""
    body = rbox(12.5, 35, 21.25, 1.0, z=-10.625).cut(box(3, 33, 19.0, 6.25 - 1.5, 0, 0))
    body = body.union(box(1.0, 33, 19.0, 6.25 - 2.5, 0, 0))
    lenses = cylX(9.0, 1.6, 4.0, -8.5, 1.0).union(cylX(7.0, 1.6, 4.0, 8.0, 1.0))
    conn = box(4.5, 11.6, 4.5, -6.25 - 2.0, 0, -4)
    return {"housing": (body, "housing_black", 3.8), "lenses": (lenses, "lens_glass", 0.6), "connector": (conn, "connector_white", 0.4)}

def vl53l1x_board():
    """VL53L1X breakout 13 x 18 mm, sensor faces +X. Centred."""
    pcb = box(1.0, 13, 18).cut(cq.Workplane("YZ").pushPoints([(y, -7.5) for y in (-5.08, -2.54, 0, 2.54, 5.08)]).circle(0.5).extrude(1.0).translate((-0.5, 0, 0)))
    sens = box(1.56, 4.9, 2.5, 0.5 + 0.78, 0, 2.0)
    return {"pcb": (pcb, "pcb_purple", 1.2), "sensor": (sens, "ic_black", 0.1)}

def mtf_01p():
    """MicoAir MTF-01P: 33.2 x 20.8 x 16.8 mm, 8 g, mount 24.3 x 12 phi 2.5. Sensing face -Z, centred."""
    body = rbox(33.2, 20.8, 16.8, 2.0, z=-8.4)
    body = body.cut(cq.Workplane("XY").pushPoints([(x, y) for x in (-12.15, 12.15) for y in (-6, 6)]).circle(1.25).extrude(4).translate((0, 0, 8.4 - 4)))
    lens = cylZ(7.5, 1.5, -7, 0, -8.4 - 1.5).union(box(7, 5, 1.2, 8, 0, -8.4 - 0.6))
    return {"housing": (body, "housing_black", 7.4), "optics": (lens, "lens_glass", 0.6)}

def xiao_esp32s3_sense():
    """Seeed XIAO ESP32S3 Sense stack 21 x 17.8 x 15 mm; OV5640 camera lens towards +Z. Bottom z=0."""
    main = box(21, 17.8, 1.2, centered=(True, True, False))
    shield = box(10, 10, 2.4, -2, 0, 1.2, centered=(True, True, False))
    usb = box(7.4, 9.0, 3.2, -9.0, 0, 1.2, centered=(True, True, False))
    exp = box(21, 17.8, 1.2, 0, 0, 6.5, centered=(True, True, False))
    pins = box(2.5, 14, 5.3, 8.0, 0, 1.2, centered=(True, True, False)).union(box(2.5, 14, 5.3, -6.0, 0, 1.2, centered=(True, True, False)))
    cam = box(8.5, 8.5, 3.0, 2, 0, 7.7, centered=(True, True, False)).union(cylZ(7.0, 4.3, 2, 0, 10.7))
    return {"boards": (main.union(exp), "pcb_black", 3.2), "rf_shield": (shield.union(usb), "steel", 1.2), "headers": (pins, "ic_black", 0.6),
            "camera_OV5640": (cam, "ic_black", 1.0)}

def battery_gensace_5200_4s():
    """Gens Ace 4S 5200 mAh 50C: 132 x 46 x 33 mm, 420 g (sheet), XT60 + JST-XH balance. Bottom z=0, along X."""
    body = cq.Workplane("XY").box(132, 46, 33, centered=(True, True, False)).edges().fillet(3.0)
    label = box(96, 46.4, 24, 0, 0, 4.5, centered=(True, True, False))
    lead_r = cylX(4.6, 20, -66 - 20, 15, 22)
    lead_b = cylX(4.6, 20, -66 - 20, 8, 22)
    xt60 = box(15.8, 8.1, 16, -66 - 20 - 7.9, 11.5, 22).cut(cylX(4.6, 5, -66 - 20 - 15.8 - 0.1, 11.5 + 2.6, 22)).cut(cylX(4.6, 5, -66 - 20 - 15.8 - 0.1, 11.5 - 2.6, 22))
    bal = cylX(3.0, 26, -66 - 26, -14, 26)
    jst = box(12.3, 5.8, 7.0, -66 - 26 - 6, -14, 26)
    return {"cells_wrap": (body, "battery_wrap", 380.0), "label": (label, "battery_label", 0.0),
            "lead_red_12AWG": (lead_r, "wire_red", 12.0), "lead_black_12AWG": (lead_b, "wire_black", 12.0),
            "xt60_plug": (xt60, "xt60_yellow", 6.0), "balance_lead": (bal, "wire_white", 3.0), "jst_xh_5p": (jst, "connector_white", 1.0)}

def hall_200a():
    pcb = box(40, 25, 1.6, centered=(True, True, False))
    sens = box(14, 12, 9, -4, 0, 1.6, centered=(True, True, False)).cut(cylZ(8, 9, -4, 0, 1.6))
    caps = box(6, 4, 3, 12, 6, 1.6, centered=(True, True, False)).union(box(6, 7, 4, 12, -6, 1.6, centered=(True, True, False)))
    return {"pcb": (pcb, "pcb_blue", 9.0), "hall_core": (sens, "ic_black", 8.0), "parts": (caps, "connector_white", 3.0)}

def ubec_5v3a():
    return {"shrink": (rbox(30, 18, 8, 2, z=0), "shrink_black", 9.0)}

def pdb_8way(n_pairs=8):
    pcb = rbox(60, 60, 1.6, 6).cut(cylZ(14, 1.6)).cut(cq.Workplane("XY").pushPoints([(x, y) for x in (-15.25, 15.25) for y in (-15.25, 15.25)]).circle(1.6).extrude(1.6))
    pads = None
    for k in range(n_pairs):
        a = 2 * math.pi * k / n_pairs + (math.pi / n_pairs if n_pairs == 8 else 0.0)
        for dr, w in ((0, 0),):
            p = rotZ(box(8, 5, 0.3, 24, 0, 1.6, centered=(True, True, False)), math.degrees(a))
            pads = p if pads is None else pads.union(p)
    bpad = box(14, 6, 0.3, 0, -12, 1.6, centered=(True, True, False))
    return {"pcb": (pcb, "pcb_red", 22.0), "pads": (pads.union(bpad), "gold", 3.0)}

def tb6612_board():
    return {"pcb": (box(20.3, 20.3, 1.6, centered=(True, True, False)), "pcb_red", 2.0), "ic": (box(7.8, 6, 1.2, 0, 0, 1.6, centered=(True, True, False)), "ic_black", 0.3)}

def n20_gearmotor():
    """N20 gear motor with 12 x 10 mm can along +X, gearbox at x=0..9, shaft out +X. Centred in y,z."""
    can = cq.Workplane("YZ").circle(6).extrude(15).intersect(box(15, 12, 10, 7.5, 0, 0)).translate((-15, 0, 0))
    gb = box(9, 12, 10, 4.5, 0, 0)
    shaft = cylX(3, 10, 9, 0, 0)
    return {"can": (can, "steel", 6.0), "gearbox": (gb, "brass", 3.5), "shaft": (shaft, "steel", 0.5)}
