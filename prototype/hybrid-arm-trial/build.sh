#!/bin/bash
# Full pipeline (run from prototype/hybrid-arm-trial). Needs: g++, python3+numpy+scipy+PIL, node+playwright (for the three.js check).
set -e
g++ -O2 -w -o armgen src/armgen.cpp        # shape generator (writes work/mesh.bin + untextured GLB)
g++ -O2 -w -o rast src/rast.cpp            # orthographic software rasteriser
python3 tools/masks.py                     # silhouette masks from the grey background
python3 tools/fit_profile.py               # per-row centre/width/depth of the arm from the 4 silhouettes -> work/profile.txt
./armgen output/untextured.glb
python3 tools/cams.py                      # silhouette IoU (arm rows only)
python3 tools/bake.py                      # projection texture bake -> output/arm.glb
python3 tools/evaluate.py renders/v2 output/arm.glb   # three.js renders + comparison sheets
