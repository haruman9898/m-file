#!/bin/bash
# 全身の組み立て（prototype/hybrid-body-trial で実行）。4部品の output/*.glb が必要。python3+numpy+PIL, node+playwright.
set -e
python3 tools/assemble.py                      # placement.json に従って配置 -> output/body.glb
python3 tools/evaluate.py renders/${1:-v2}     # 全身図と同じ縮尺の4面比較、斜め、継ぎ目の拡大
