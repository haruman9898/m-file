#!/bin/bash
# 武器一式を作る:  bash scripts/build_weapon.sh weapons/rifle01 <Mixamo FBX のフォルダ(idle aiming.fbx がある所)>
set -eo pipefail
cd "$(dirname "$0")/.."
W=$1; FBX=$2; T=$W/.work; PY=${PYTHON:-.venv/bin/python}
py() { local s=$1; shift; "$PY" -I -c "import sys,runpy;p=sys.argv[1];sys.argv=['x','--']+sys.argv[2:];runpy.run_path(p,run_name='__main__')" "$PWD/scripts/$s" "$@"; }
rm -rf "$T"; mkdir -p "$T"
for v in game high; do py mech_hands.py --dir "$W" --src out/$v --dst "$T/grip_$v" --variant $v | grep -E "^HAND"; done
py mx_hold.py --anim "$FBX/idle aiming.fbx" --parts "$T/grip_high" --spec rig_spec.json --gun "$W/input/raw.glb" --grip "$W/hold.json" --out "$T/aim" --save "$W/pose.json" > "$T/hold.log" 2>&1
grep -E "^(BUTT|HOLD)" "$T/hold.log"
py weapon.py --dir "$W" --spec rig_spec.json > "$T/weapon.log" 2>&1 || { grep -E "^ERROR|Error" "$T/weapon.log"; exit 1; }
grep -E "^DONE" "$T/weapon.log"
for v in game high; do mkdir -p "$W/out/$v"; cp "$T/grip_$v"/slot_arm_{L,R}_hand.glb "$W/out/$v/"; done
python3 -I -c "
import json,sys;s=json.load(open('rig_spec.json',encoding='utf-8'));s['parts']={n:{} for n in ('rifle','slot_arm_L_hand','slot_arm_R_hand')};json.dump(s,open(sys.argv[1],'w'))" "$T/spec.json"
for v in game high; do node scripts/compress.mjs --input "$W/out/$v" --outdir "$W/web/$v" --spec "$T/spec.json" --variant $v | grep MB; done
node three/check_weapon.mjs "$T/shot" "$W"
"$PY" scripts/sheet.py "$W/.work/browser.png" "$T"/shot/{game,high}_{q,s,h}.png
echo "見る: $T/aim_{q,s,gr,gl}.png $T/browser.png"
