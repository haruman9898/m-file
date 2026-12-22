#!/bin/bash
# 全身の組み立て（prototype/hybrid-body-trial で実行）。python3+numpy+scipy+PIL, g++, node+playwright。
# 胴と脚は全身用の形（BODY=1）を作り直してから組み立てる。単体の torso.glb / leg.glb は変えない。
# 事前に各部品の work/（masks.py・fit_profile.py の出力）が必要。
set -e
(cd ../hybrid-torso-trial && g++ -O2 -w -o torsogen src/torsogen.cpp && g++ -O2 -w -o rast src/rast.cpp && BODY=1 ./torsogen output/untextured_body.glb | tail -1 && python3 tools/bake2.py)
(cd ../hybrid-leg-trial && g++ -O2 -w -o leggen src/leggen.cpp && g++ -O2 -w -o rast src/rast.cpp && BODY=1 ./leggen output/untextured_body.glb | tail -1 && python3 tools/check_winding.py | tail -1 && BODY=1 python3 tools/bake2.py)
python3 tools/assemble.py                      # placement.json に従って配置 -> output/body.glb
python3 tools/evaluate.py renders/${1:-v11}     # 全身図と同じ縮尺の4面比較、斜め、継ぎ目の拡大
