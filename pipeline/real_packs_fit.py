"""Real 8000 mAh 4S packs on sale (Dec 2026 listings) placed crosswise on the tray of the quad drawn for the 8000 pack
(80 mm canopy), and of the quad as designed (60 mm canopy).  Writes real_packs_fit.json.  Run: python real_packs_fit.py"""
import json
import setups as S
PACKS = [
    dict(id="Gens Ace 8000 100C hard case", mass=0.737, dims=(157, 53, 43), src="gensace.de, digitec.ch, discountrcparts.com listings (155-159 x 52-55 x 42-44 mm, 737-752 g)"),
    dict(id="Lumenier 8000 25C", mass=0.735, dims=(170, 60, 35), src="racedayquads.com listing"),
    dict(id="CNHL 8000 30C (soft)", mass=0.771, dims=(170, 65, 39), src="drone-fpv-racer.com listing"),
    dict(id="Turnigy High Capacity 8000 20C", mass=0.802, dims=(168, 60, 40), src="hobbyking.com listing"),
    dict(id="Tattu 8000 25C", mass=0.785, dims=(165, 65, 53), src="getfpv.com listing"),
    dict(id="CNHL Racing 8000 120C hard case", mass=0.652, dims=(139, 47, 48), src="chinahobbyline.com listing (+-1-5 mm, +-5 g)"),
]
out = {}
S.BATTERIES = [dict(id=p["id"], dims=p["dims"]) for p in PACKS]
for kind in ("quad8k", "quad"):
    f = S.fit_check(kind)
    out[kind] = {k: dict(fits=v["fits"], clashes=v["clashes"][:4], free_height_mm=v["free_height_mm"], free_length_mm=v["free_length_mm"], box_mm=v["box_mm"]) for k, v in f.items()}
    for k, v in out[kind].items():
        print(kind, k, v["fits"], v["free_height_mm"], v["free_length_mm"], v["clashes"][:3])
json.dump(dict(packs=PACKS, fit=out), open("real_packs_fit.json", "w"), indent=1)
