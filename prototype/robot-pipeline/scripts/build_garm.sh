#!/bin/bash
# 敵ガルムを作る:  bash scripts/build_garm.sh enemies/garm01 [game|high]
set -eo pipefail
cd "$(dirname "$0")/.."
W=$1; T=$W/.work; PY=${PYTHON:-.venv/bin/python}; mkdir -p "$T"
for v in ${2:-game high}; do
  "$PY" -I -c "import sys,runpy;p=sys.argv[1];sys.argv=['x','--']+sys.argv[2:];runpy.run_path(p,run_name='__main__')" "$PWD/scripts/garm.py" --dir "$W" --spec rig_spec.json --only $v > "$T/build.log" 2>&1 || { grep -E "^ERROR|Error|line [0-9]" "$T/build.log"; exit 1; }
  grep -E "^DONE" "$T/build.log"
  python3 -I -c "
import json,sys;s=json.load(open('rig_spec.json',encoding='utf-8'));s['parts']={'garm':{}};w=s['web'];w['game']['texture']=2048;w['high']['texture']=4096;json.dump(s,open(sys.argv[1],'w'))" "$T/spec.json"
  node scripts/compress.mjs --input "$W/out/$v" --outdir "$W/web/$v" --spec "$T/spec.json" --variant $v | grep MB
  node $W/three/check.mjs "$T/shot" $v
done
