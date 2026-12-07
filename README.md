# Meituan-Drop

A campus delivery drone. It flies from a 5th-floor dorm balcony to the Meituan pickup lockers at the campus east gate, about 300 m away. There it hooks the order bag out of a side-door locker box, and it flies the bag home on a winch line.

This repository holds everything that produces the design:
- **CAD:** the CadQuery models of the three drones, part by part.
- **Analysis:** FEA, wind and gust simulation, battery and mission energy, and the 96-setup battery study.
- **Visuals:** the Blender animations and renders.
- **Documents:** the scripts that build the Word reports.

The big outputs (STEP files, videos, Word documents, renders) live in the shared Google Drive folder, **Meituan-Drop > Design files (Dec 2026)**. Everything there can be rebuilt from this repository.

![quad for the 5200 pack and quad for the 8000 pack](renders/hero_quad_vs_8k.png)

## The three drones

| Name in the files | What it is | Mass without bag | One trip, Sheet mission* |
|---|---|---|---|
| `octo` | The Parts-tab build: 1.2 m frame, 8 × X2216 KV880, Gens Ace 5200 4S | 3,702 g | 126% of usable battery: does not work |
| `quad` | The same parts on a 550 mm quad frame, Gens Ace 5200 | 2,350 g | 98% (65% at 3 m/s with the door opened on arrival) |
| `quad8k` | The quad redrawn for a CNHL Racing 8000 mAh 4S hard case, with the lighter build (titanium screws, 2-wall prints) and an 80 mm canopy | 2,404 g | **66%, 2 spare tries: works** |

\*The Sheet mission is the trip planned in the timeline Sheet:
- 300 m each way plus 20% for detours, at 2 m/s;
- about 55 m of climbing and descending in total;
- 90 s hovering at the locker and 45 s at home;
- the 0.8 kg bag carried on the way back.

A setup "works" when one trip uses 70% or less of the usable battery (80% of the pack), thrust-to-weight is 2.0 or more, the drone stays under the 4 kg line, and the pack fits in the CAD.

## Layout

```
pipeline/            every script, flat: run them from this folder; outputs land here (git-ignored)
  md_parts.py        bought parts drawn from their datasheets (motor, prop, ESC, FC, sensors, batteries, fasteners)
  md_build.py        designed parts and the assembly; airframes "quad", "octo", "quad8k"
  md_scene.py        builds one airframe, writes STEP, parts CSV, summary, meshes and the at-locker scene
  print_density.py   measures each printed part's effective density at its wall/infill setting
  clash.py, clash_fast.py         interference checks (every pair of parts, then every fastener)
  energy.py, setups.py, setups_plot.py, setups_ladder.py, variant_8k.py   battery and mission energy
  wind.py, gust_sim.py            steady wind, gusts and turbulence at the locker
  fea.py, fea_gear.py, fea_light2.py, plot_landing.py   finite-element checks (motor plate, clamps, arms, landing gear, 2-wall clamp)
  canopy_fit.py, bay_clearance.py, section_8k.py, real_packs_fit.py      battery-bay fit for the 8000 mAh pack
  figs_report.py                  report figures (mass breakdown, arm vibration, hold plan)
  anim_timeline.py, anim_glb.py, blender_demo.py, encode.py              locker demo animation
  gust_timeline.py, gust_encode.py                                       gust video (driven by gust_sim.py)
  blender_hero.py, annotate.py    studio renders with part labels
  docs/              Node scripts that build the three Word documents from the JSON results and figures
data/                locker map draft (dimensions from online specs, not measured yet)
results/             snapshot of every JSON result, parts lists and summaries, as of 7 Dec 2026
figures/             snapshot of the charts and FEA pictures
renders/             a few renders for this page
legacy/              the first CAD script (5 Dec 2026), before the detailed redesign
```

## Rebuilding

**What you need:**
- [uv](https://docs.astral.sh/uv/), which installs Python 3.12 and every package on the fly.
- Blender 5.0, for the renders and videos.
- ffmpeg.
- Node.js, for the Word documents.

`run_all.sh` runs the whole chain in the right order, including `post_images.py` (crops the renders for the documents). Expect about an hour, most of it the finite-element runs and Blender. In short:

```bash
cd pipeline
UV="uv run --python 3.12 --no-project --with cadquery --with gmsh --with scipy --with scikit-fem --with pyamg --with pyvista --with matplotlib --with pygltflib --with pillow"
for k in quad octo quad8k; do $UV python print_density.py $k; $UV python md_scene.py $k; done   # CAD (~1 min each)
$UV python wind.py && WIND_KINDS=quad,quad8k WIND_SUFFIX=_8k $UV python wind.py
$UV python energy.py && $UV python setups.py && $UV python setups_plot.py && $UV python setups_ladder.py
$UV python fea.py && $UV python fea_gear.py && $UV python plot_landing.py && $UV python fea_light2.py
cd docs && npm install && npm run all       # the three .docx files
```

**To change a part:**
- A bought part's size: edit its function in `md_parts.py`.
- A designed part: edit `md_build.py`.

If you change a printed part's shape, run `print_density.py` again before `md_scene.py`. Printed masses come from the measured wall share at each part's print setting. Every script after that reads the CAD outputs, so the analysis follows.

## Units and axes

Millimetres, grams and newtons. X points forward toward the locker, Y to the left, Z up. The origin is the centre between the two carbon plates.

## What has not been checked against reality

- **Locker:** every dimension is a draft until someone measures it.
- **Battery packs:** the sizes and masses are the sellers' listings.
- **Material strengths:** PETG-CF figures come from Bambu's data sheet. The infill scaling in `fea_light2.py` is an estimate; a test print of the clamp is the real check.
- **The physics:** the energy, wind and landing numbers come from models, not flights. A tethered hover test that logs current is the first real check.

## Authors

Rifqi Wibisono and Fauzan.
