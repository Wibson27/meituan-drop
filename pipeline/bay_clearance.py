"""Exact (B-rep) clearances in the battery bay of both quads: pack, straps and leads vs canopy, lidar cradle and lidar.
Writes bay_clearance.json.  Run: python bay_clearance.py"""
import json
import md_build as mb, md_parts as mp
out = {}
for kind in ("quad", "quad8k"):
    af = mb.AIRFRAMES[kind]; Z = mb.Z_TOP
    up = lambda wp, x=0, y=0, z=0: (wp.val() if hasattr(wp, "val") else wp).moved(mb.T(x, y, z))
    around = {"canopy shell": up(mb.canopy(af), z=Z), "lidar cradle": up(mb.up_lidar_cradle(af), z=Z)}
    lu = mp.tf_luna()
    import cadquery as cq
    around["upward lidar"] = cq.Compound.makeCompound([sh.val() for (sh, c, m) in lu.values()]).moved(mb.T(10, 0, Z + af["CAN_H"] - 9.85) * mb.RY(-90))
    if af.get("BAT") == "cnhl8000":
        b = mb.battery_cnhl8000(); body = "hard_case_cells"; straps = [mb.strap_snug(y, Z + 4.5 + mb.CNHL["H"]) for y in (-35, 35)]
        leads = ["lead_red_10AWG", "balance_lead", "jst_xh_5p"]
    else:
        b = mb.battery_crosswise(); body = "cells_wrap"; straps = [mb.strap(y, Z, 33 + 4.5) for y in (-35, 35)]
        leads = ["lead_red_12AWG", "balance_lead", "jst_xh_5p"]
    items = {"pack": up(b[body][0], z=Z + 4.5), "straps": None, "leads and balance plug": None}
    res = {}
    for nm, other in around.items():
        res[f"pack to {nm}"] = round(items["pack"].distance(other), 2)
        res[f"straps to {nm}"] = round(min(s.val().distance(other) for s in straps), 2)
        res[f"leads to {nm}"] = round(min(up(b[k][0], z=Z + 4.5).distance(other) for k in leads), 2)
    out[kind] = dict(canopy_height_mm=af["CAN_H"], clearances_mm=res, closest_mm=min(res.values()), closest=min(res, key=res.get))
    print(kind, out[kind])
json.dump(out, open("bay_clearance.json", "w"), indent=1)
