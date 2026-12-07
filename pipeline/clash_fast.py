"""Interference check: every pair of placed parts whose bounding boxes overlap is intersected exactly.
Fasteners (designed into clearance holes / inserts), flexible wiring and sub-parts of one bought item are skipped.
Usage: python clash.py quad|octo  ->  clash_<kind>.json"""
import sys, json, time
import cadquery as cq
import md_build as mb

kind = sys.argv[1]
rec = []
_orig = mb.Builder.place
def _place(self, group, name, key, loc, color, **kw):
    rec.append(dict(group=group, name=name, key=key, loc=loc, cat=kw.get("category", "")))
    return _orig(self, group, name, key, loc, color, **kw)
mb.Builder.place = _place
B, af = mb.build(kind)

SKIP_CAT = {"wiring", "allowance"}
parts = []
for r in rec:
    if r["cat"] in SKIP_CAT:
        continue
    s = B.shapes[r["key"]].moved(r["loc"])
    bb = s.BoundingBox()
    parts.append((r, s, bb))
BOUGHT = {"motor", "prop", "esc", "avionics", "battery", "sensor", "power", "bought", "payload"}
def same_item(a, b):
    # sub-parts of one bought item share the name prefix up to the sub-part key
    if a["cat"] in BOUGHT and b["cat"] in BOUGHT and a["group"] == b["group"]:
        pa, pb = a["name"].rsplit("_", 1)[0], b["name"].rsplit("_", 1)[0]
        return pa == pb or a["key"].split(":")[0] == b["key"].split(":")[0]
    return False
t0 = time.time(); hits = []; tested = 0
for i in range(len(parts)):
    ra, sa, ba = parts[i]
    for j in range(i + 1, len(parts)):
        rb, sb, bbb = parts[j]
        if ba.xmax < bbb.xmin + 0.05 or bbb.xmax < ba.xmin + 0.05 or ba.ymax < bbb.ymin + 0.05 or bbb.ymax < ba.ymin + 0.05 or ba.zmax < bbb.zmin + 0.05 or bbb.zmax < ba.zmin + 0.05:
            continue
        if same_item(ra, rb):
            continue
        if ra['cat'] == 'fastener' and rb['cat'] == 'fastener':
            continue
        if 'insert' in ra['name'] or 'insert' in rb['name']:
            continue
        if ra['cat'] != 'fastener' and rb['cat'] != 'fastener':
            continue
        tested += 1
        try:
            v = sa.intersect(sb).Volume()
        except Exception as e:
            v = -1
        if v > 0.5 or v < 0:
            bb = sa.intersect(sb).BoundingBox() if v > 0 else None
            hits.append(dict(a=ra["name"], b=rb["name"], ga=ra["group"], gb=rb["group"], vol_mm3=round(v, 2),
                             where=[round(bb.xmin, 1), round(bb.ymin, 1), round(bb.zmin, 1), round(bb.xmax, 1), round(bb.ymax, 1), round(bb.zmax, 1)] if bb else None))
json.dump({"kind": kind, "parts_checked": len(parts), "pairs_tested": tested, "clashes": sorted(hits, key=lambda h: -h["vol_mm3"])}, open(f"clash_fast_{kind}.json", "w"), indent=1)
print(kind, len(parts), "parts,", tested, "pairs intersected,", len(hits), "clashes,", round(time.time() - t0), "s")
for h in sorted(hits, key=lambda h: -h["vol_mm3"])[:40]:
    print(f"  {h['vol_mm3']:9.1f} mm3  {h['a']}  x  {h['b']}  {h['where']}")
