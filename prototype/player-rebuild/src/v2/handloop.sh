#!/bin/bash
cd /home/user/m-file/prototype/player-rebuild
BP=/home/user/m-file/bpyenv/bin/python; P=/tmp/claude-0/s/581856396414/scratchpad/v7/bin/python
PANEL_THR=0.0016 PANEL_EDGE=0.015 PANEL_LIP=0.005 PANEL_GRV=0.0065 PANEL_GT=0.004 $BP src/build_robot.py -- $PWD/src/v2/b_t >/dev/null 2>&1
$BP src/v2/dump2.py -- src/v2/b_t/player_robot.blend /tmp/bt.npz >/dev/null 2>&1
$P -I - <<'PY'
import numpy as np
a=dict(np.load('/tmp/v2full.npz')); b=np.load('/tmp/bt.npz')
for k in b.files:
    if k.startswith('hand_'): a[k]=b[k]
np.savez('/tmp/hand_test.npz',**a)
PY
$P -I src/v2/sil_iou.py $PWD /tmp/hand_test.npz hand
