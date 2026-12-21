#!/bin/bash
# 再現(第2段階): 基準版=variant_master のみ。/home/user/m-file/prototype/initial-unit で実行。所要 約6分(各手順は10分未満)
set -e
cd /home/user/m-file/prototype/initial-unit
export TOL=1.5 NM=1.25
python3 src/master_mask.py 3
python3 src/frame.py
# (位置合わせ: src/register.py -> work/reg_fixed.json)
python3 src/build_parts.py master        # ロフト+手+投影テクスチャ(work/tex/*.png, UV)
python3 src/eval_iou.py master; python3 src/check_gaps.py master
/home/user/m-file/bpyenv/bin/python src/build_unit.py -- master output
mkdir -p output/textures; cp work/tex/*.png output/textures/; rm -f output/*.blend1
/home/user/m-file/bpyenv/bin/python src/render_unit.py -- output renders
python3 src/compose_bg.py renders
python3 src/compare.py renders renders/compare_master_vs_model_white.png
python3 src/compare.py renders renders/compare_master_vs_model_dark.png dark
# three.js確認: (cd ..; python3 -m http.server 8791 &) ; OUT=work/verify node src/verify_glb.mjs ; サーバーを止める
