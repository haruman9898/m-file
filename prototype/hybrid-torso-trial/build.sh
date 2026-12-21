#!/bin/bash
# Full pipeline (run from prototype/hybrid-torso-trial). Needs: g++, python3+numpy+scipy+PIL, node+playwright (for the three.js check).
set -e
g++ -O2 -w -o torsogen src/torsogen.cpp     # shape generator (writes work/mesh.bin + untextured GLB)
g++ -O2 -w -o rast src/rast.cpp             # orthographic software rasteriser (ids / shaded preview)
python3 tools/masks.py                      # silhouette masks from the grey background
./torsogen output/untextured.glb
python3 tools/autofit.py 2                  # (optional, ~4 min/2 sweeps) coordinate-descent fit of work/params.txt to the silhouette IoU
python3 tools/cams.py                       # silhouette IoU of the 4 views
python3 tools/bake.py                       # projection texture bake -> output/torso.glb
python3 tools/evaluate.py renders/v1 output/torso.glb   # three.js renders + comparison sheets
