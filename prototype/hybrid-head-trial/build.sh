#!/bin/bash
# Full pipeline (run from prototype/hybrid-head-trial). Needs: g++, python3+numpy+PIL, node+playwright (for the three.js check).
set -e
g++ -O2 -w -o headgen src/headgen.cpp      # shape generator (writes work/mesh.bin + untextured GLB)
g++ -O2 -w -o rast src/rast.cpp            # orthographic software rasteriser (ids / shaded preview)
python3 tools/masks.py && python3 tools/white.py       # silhouette masks from the grey background
echo '{"pitch":15,"ky":1.105,"ry_front":996,"ry_back":996}' > work/cams.json   # front/back camera (see 反復記録.md)
python3 tools/fit_profile.py 15 996 >/dev/null         # neck profile from the silhouettes -> work/profile.txt
python3 tools/fit_corr.py 2                            # silhouette-IoU fitting of the head profile -> work/corr.txt
./headgen output/untextured.glb
python3 tools/cams.py                                  # silhouette IoU of the 4 views
python3 tools/bake.py                                  # projection texture bake -> output/head.glb
python3 tools/evaluate.py renders/final output/head.glb hybrid   # three.js renders + comparison sheets
