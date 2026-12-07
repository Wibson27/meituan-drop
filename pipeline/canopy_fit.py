"""Smallest canopy height that clears the CNHL 8000 hard case (+1.5 mm each side, +3 mm on top for the listing's size tolerance)
and its lead loop.  Run: python canopy_fit.py"""
import json, math
import cadquery as cq
import md_build as mb
import md_parts as mp
C = mb.CNHL
clear = cq.Workplane("XY").box(C["W"] + 3, C["L"] + 3, C["H"] + 3, centered=(True, True, False)).edges("|Z").fillet(5).translate((0, C["y0"], mb.Z_TOP + 4.5)).val()
bat = mb.battery_cnhl8000()
extras = [bat[k][0].val().moved(mb.T(0, 0, mb.Z_TOP + 4.5)) for k in ("lead_red_10AWG", "lead_black_10AWG", "balance_lead", "jst_xh_5p")]
strap_top = mb.strap_snug(35, mb.Z_TOP + 4.5 + C["H"]).val()
lu = mp.tf_luna()
rows = []
for H in [60 + 2 * k for k in range(14)]:
    af = dict(mb.AIRFRAMES["quad8k"], CAN_H=float(H))
    others = [mb.canopy(af).val().moved(mb.T(0, 0, mb.Z_TOP)), mb.up_lidar_cradle(af).val().moved(mb.T(0, 0, mb.Z_TOP)),
              mb.canopy_window(af, "top").val().moved(mb.T(0, 0, mb.Z_TOP))]
    others += [sh.val().moved(mb.T(10, 0, mb.Z_TOP + H - 9.85) * mb.RY(-90)) for (sh, c, m) in lu.values()]
    v_box = sum(clear.intersect(o).Volume() for o in others)
    v_ext = sum(e.intersect(o).Volume() for e in extras + [strap_top] for o in others)
    rows.append(dict(H=H, clash_box_mm3=round(v_box, 1), clash_leads_mm3=round(v_ext, 1)))
    print(rows[-1])
ok = [r["H"] for r in rows if r["clash_box_mm3"] < 0.5 and r["clash_leads_mm3"] < 0.5]
json.dump(dict(rows=rows, min_H=min(ok) if ok else None), open("canopy_fit_8k.json", "w"), indent=1)
print("smallest clear canopy height:", min(ok) if ok else None)
