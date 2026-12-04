#!/bin/bash
# rebuild spec: starter -> authored -> PBR evidence per material (idempotent)
S=/home/user/img2threejs/img2threejs
python3 $S/forge/stage2_spec/new_sculpt_spec.py "RES-12M rescue helicopter" --image refs/res12m-front-quarter.webp --assessment assessment.json --out object-sculpt-spec.json --force >/dev/null 2>&1
python3 author_spec.py
for m in hullPaint glassTint blackRubber bareMetal darkMetal burntMetal bladeGrey orangeStripe; do
  python3 $S/forge/stage1_intake/extract_pbr_evidence.py crops/$m.png --out-dir pbr/$m --material-id $m --spec object-sculpt-spec.json --in-place --target-threshold 0.5 --allow-low-confidence >/dev/null 2>&1
done
python3 $S/forge/stage2_spec/validate_sculpt_spec.py object-sculpt-spec.json --strict-quality 2>&1 | head -30
