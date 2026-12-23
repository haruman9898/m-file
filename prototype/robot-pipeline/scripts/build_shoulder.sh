#!/bin/bash
# 肩武器を作る:  bash scripts/build_shoulder.sh weapons/missile01
set -eo pipefail
cd "$(dirname "$0")/.."
W=$1; T=$W/.work; PY=${PYTHON:-.venv/bin/python}; rm -rf "$T"; mkdir -p "$T"
"$PY" -I -c "import sys,runpy;p=sys.argv[1];sys.argv=['x','--']+sys.argv[2:];runpy.run_path(p,run_name='__main__')" "$PWD/scripts/shoulder.py" --dir "$W" --spec rig_spec.json > "$T/build.log" 2>&1 || { grep -E "^ERROR|Error|line [0-9]" "$T/build.log"; exit 1; }
grep -E "^(DROP|ANCHOR|DONE|HIT)" "$T/build.log"
python3 -I -c "
import json,sys;s=json.load(open('rig_spec.json',encoding='utf-8'));s['parts']={'missile':{}};json.dump(s,open(sys.argv[1],'w'))" "$T/spec.json"
for v in game high; do node scripts/compress.mjs --input "$W/out/$v" --outdir "$W/web/$v" --spec "$T/spec.json" --variant $v | grep MB; done
node three/check_shoulder.mjs "$T/shot" "$W"
