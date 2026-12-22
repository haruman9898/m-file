#!/bin/bash
# 工程ごとのビルド:  bash scripts/build.sh <機体フォルダ> <rig|game|full|web>
#   rig  対称性の検査、部位の色分けと関節の重ね図(review/01)
#   game プレイ用だけを .work に作り、拡大と曲げ姿勢を撮る(直しの繰り返し用)
#   full 両版を作り、エラー0なら out/ を差し替えて review/ の画像を更新
#   web  圧縮して検査し、エラー0なら web/ を差し替える
# 出力先を変える(納品済みを残して試す): OUT_ROOT=<別フォルダ>
set -eo pipefail
P=$(cd "$(dirname "$0")/.." && pwd)
U=$(cd "$1" && pwd); STAGE=$2
O=${OUT_ROOT:-$U}; mkdir -p "$O/review"; O=$(cd "$O" && pwd)
W=$O/.work; mkdir -p "$W"
PY=${PYTHON:-$P/.venv/bin/python}
SPEC=$U/rig_spec.json
get() { "$PY" -c "import json,sys;d=json.load(open(sys.argv[1],encoding='utf-8'));print(d['source'].get(sys.argv[2],''))" "$SPEC" "$1"; }
RAW=$U/$(get glb); REF=$(get ref)
run() { local log=$W/$1.log; shift; if ! "$@" >"$log" 2>&1; then grep -E "^(ERROR|TOTAL)|Traceback|Error" -A3 "$log" | head -30; echo "失敗: $log"; exit 1; fi; }
sheet() { local out=$1; shift; "$PY" "$P/scripts/sheet.py" "$out" "$@"; }
contact() { run "shot_$(basename "$1")_$3" "$PY" "$P/scripts/contact.py" -- --parts "$1" --spec "$SPEC" --outdir "$2" --only "$3" "${@:4}"; }
names() { "$PY" -c "import json,sys;print(*[c[0] for c in json.load(open(sys.argv[1],encoding='utf-8'))[sys.argv[2]]])" "$SPEC" "$1"; }

case $STAGE in
rig)
  run symmetry "$PY" "$P/scripts/symmetry.py" -- --input "$RAW" --spec "$SPEC"; grep -E "^(SYM|WARN)" "$W/symmetry.log"
  run segment "$PY" "$P/scripts/segment.py" -- --input "$RAW" --spec "$SPEC" --outdir "$W/seg"
  run overlay "$PY" "$P/scripts/overlay.py" --spec "$SPEC" --dir "$W/seg" --out "$O/review/01_parts_joints.png"
  echo "見る: $O/review/01_parts_joints.png" ;;
game)
  rm -rf "$W/out" "$W/shot"; mkdir -p "$W/shot"
  run process "$PY" "$P/scripts/process.py" -- --input "$RAW" --spec "$SPEC" --outdir "$W/out" --variants game
  grep -E "^TOTAL" "$W/process.log"
  contact "$W/out/game" "$W/shot" asm; contact "$W/out/game" "$W/shot" close; contact "$W/out/game" "$W/shot" posec --frame 0
  sheet "$W/asm.png" "$W"/shot/asm_{front,q34,side,back,q34b}.png
  c=(); for n in $(names closeups); do c+=("$W/shot/close_$n.png"); done; sheet "$W/close.png" "${c[@]}"
  shopt -s nullglob; k=("$W"/shot/bend_knee_*.png "$W"/shot/pose_knee_*.png); [ ${#k[@]} -gt 0 ] && sheet "$W/knee.png" "${k[@]}"
  echo "見る: $W/asm.png $W/close.png $W/knee.png  (three.js 表示は verify_web.mjs)"
  run web_game node "$P/scripts/compress.mjs" --input "$W/out/game" --outdir "$W/web" --spec "$SPEC" --variant game
  (cd "$P" && run verify node scripts/verify_web.mjs --before "$W/out/game" --after "$W/web" --spec "$SPEC" --shots "$W/three")
  sheet "$W/three.png" "$W"/three/after_{front,q,back}.png; echo "見る: $W/three.png"
  if [ -n "$REF" ]; then
    run compare "$PY" "$P/scripts/compare.py" -- --parts "$W/out/game" --spec "$SPEC" --ref "$U/$REF" --raw "$RAW" --outdir "$W/cmp"
    echo "見る: $W/cmp/compare_{side_by_side,outline,detail}.png"
  fi ;;
full)
  rm -rf "$W/out" "$W/chk"
  run process "$PY" "$P/scripts/process.py" -- --input "$RAW" --spec "$SPEC" --outdir "$W/out"
  grep -E "^TOTAL" "$W/process.log"
  rm -rf "$O/out"; mkdir -p "$O/out"; cp -r "$W/out/game" "$W/out/high" "$O/out/"
  for v in game high; do mkdir -p "$W/chk/$v"; contact "$O/out/$v" "$W/chk/$v" all; done
  R=$O/review; G=$W/chk/game; H=$W/chk/high
  sheet "$R/02_game_assembled.png" $G/asm_{front,q34,side,back,q34b}.png
  sheet "$R/03_game_pose.png" $G/pose_{front,q34,side}.png
  sheet "$R/04_high_assembled.png" $H/asm_{front,q34,side,back,q34b}.png
  sheet "$R/05_game_bend.png" $G/bend_{front,q34,side}.png
  c=(); for n in $(names closeups); do c+=("$G/close_$n.png"); done; sheet "$R/06_game_close.png" "${c[@]}"
  sheet "$R/07_high_close.png" "${c[@]//\/chk\/game\//\/chk\/high\/}"
  if [ -n "$REF" ]; then
    run compare "$PY" "$P/scripts/compare.py" -- --parts "$O/out/high" --spec "$SPEC" --ref "$U/$REF" --raw "$RAW" --outdir "$W/cmp"
    cp "$W/cmp/compare_side_by_side.png" "$R/09_ref_vs_model.png"; cp "$W/cmp/compare_outline.png" "$R/10_ref_outline.png"; cp "$W/cmp/compare_detail.png" "$R/11_ref_detail.png"
  fi
  echo "見る: $R/02〜11" ;;
web)
  rm -rf "$W/web_new"
  for v in game high; do
    run "web_$v" node "$P/scripts/compress.mjs" --input "$O/out/$v" --outdir "$W/web_new/$v" --spec "$SPEC" --variant $v
    grep MB "$W/web_$v.log" || true
    (cd "$P" && run "verify_$v" node scripts/verify_web.mjs --before "$O/out/$v" --after "$W/web_new/$v" --spec "$SPEC" --shots "$W/shots_$v")
    grep -E "^parts" "$W/verify_$v.log"
  done
  rm -rf "$O/web"; mv "$W/web_new" "$O/web"
  sheet "$O/review/13_web_game_before_after.png" "$W"/shots_game/{before,after}_{front,q,back}.png
  sheet "$O/review/14_web_high_before_after.png" "$W"/shots_high/{before,after}_{front,q,back}.png ;;
*) echo "使い方: bash scripts/build.sh <機体フォルダ> <rig|game|full|web>"; exit 2 ;;
esac
