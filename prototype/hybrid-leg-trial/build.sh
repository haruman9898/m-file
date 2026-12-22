#!/bin/bash
# Full pipeline (run from prototype/hybrid-leg-trial). Needs: g++, python3+numpy+scipy+PIL, node+playwright.
set -e
g++ -O2 -w -o leggen src/leggen.cpp         # shape generator
g++ -O2 -w -o rast src/rast.cpp             # orthographic software rasteriser
python3 tools/masks.py                      # silhouette masks
python3 tools/fit_profile.py                # per-row profile of one leg -> work/profile.txt
./leggen output/untextured.glb
python3 tools/check_winding.py              # fails if any closed part is inside-out
python3 tools/cams.py                       # silhouette IoU
python3 tools/bake2.py                      # projection texture bake -> output/leg.glb
python3 tools/evaluate.py renders/v12 output/leg.glb
