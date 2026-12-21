#!/bin/bash
# 再現: bash src/run_all.sh  (リポジトリルートから /home/user/m-file/prototype/initial-unit で実行)
set -e
cd /home/user/m-file/prototype/initial-unit
export TOL=1.5 NM=1.25
python3 src/master_mask.py 3                 # master前景マスク
python3 src/frame.py                          # 座標系(K, 基準列)
# (位置合わせ: src/register.py -> work/reg_fixed.json は頭 s=0.2575 / 腕 s=0.44 を register.joint で求めた値)
for m in r14 master; do python3 src/build_parts.py $m; python3 src/eval_iou.py $m; python3 src/check_gaps.py $m; done
/home/user/m-file/bpyenv/bin/python src/build_unit.py -- r14 output
/home/user/m-file/bpyenv/bin/python src/build_unit.py -- master output/variant_master
rm -f output/*.blend1 output/variant_master/*.blend1
/home/user/m-file/bpyenv/bin/python src/render_unit.py -- output renders
/home/user/m-file/bpyenv/bin/python src/render_unit.py -- output/variant_master renders/variant_master
python3 src/compose_bg.py renders; python3 src/compose_bg.py renders/variant_master
python3 src/compare.py renders renders/compare_master_r14.png
python3 src/compare.py renders/variant_master renders/variant_master/compare_master_variant.png
python3 src/trial_voxel.py
