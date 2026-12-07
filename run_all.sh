#!/usr/bin/env bash
# Rebuild every output from scratch, in dependency order. Run from the repository root:  bash run_all.sh
# Needs uv, Blender 5.0 (set BLENDER=/path/to/blender if it is not on PATH), ffmpeg and Node.js. About an hour.
set -euo pipefail
cd "$(dirname "$0")/pipeline"
UV="uv run --quiet --python 3.12 --no-project --with cadquery --with gmsh --with scipy --with scikit-fem --with pyamg --with pyvista --with matplotlib --with pygltflib --with pillow --with numpy"
BLENDER="${BLENDER:-blender}"

# 1  CAD: measure print densities (they set printed-part masses), build each airframe and its locker scene, check clashes
for k in quad octo quad8k; do $UV python print_density.py $k; $UV python md_scene.py $k; done
for k in quad octo quad8k; do $UV python clash.py $k; $UV python clash_fast.py $k; done

# 2  Wind and battery
$UV python wind.py
WIND_KINDS=quad,quad8k WIND_SUFFIX=_8k $UV python wind.py
$UV python energy.py
$UV python setups.py
$UV python setups_plot.py

# 3  Structure (finite elements)
$UV python fea.py
$UV python fea_gear.py
$UV python plot_landing.py
$UV python fea_light2.py
$UV python figs_report.py

# 4  The quad drawn for the CNHL 8000 pack
$UV python canopy_fit.py
$UV python bay_clearance.py
$UV python section_8k.py
$UV python real_packs_fit.py
$UV python variant_8k.py
$UV python setups_ladder.py

# 5  Animations, renders and the gust video
for k in quad octo quad8k; do $UV python anim_glb.py $k; done
for k in quad octo; do "$BLENDER" -b --factory-startup -P blender_demo.py -- $k anim; $UV python encode.py $k; done
for k in quad octo quad8k; do "$BLENDER" -b --factory-startup -P blender_hero.py -- $k; done
for v in hero_quad_xray hero_quad_under hero_octo_xray hero_octo_under hero_quad8k_xray; do $UV python annotate.py $v; done
$UV python gust_sim.py quad8k 3.0
MD_TIMELINE=gust_timeline MD_TAG=gust $UV python anim_glb.py quad8k
MD_TIMELINE=gust_timeline MD_TAG=gust "$BLENDER" -b --factory-startup -P blender_demo.py -- quad8k anim
$UV python gust_encode.py quad8k
$UV python post_images.py
cp ../figures/reach_comparison.png .            # side view from the first CAD (legacy/drone_cad_v1.py)

# 6  Word documents
cd docs && npm install && npm run all
