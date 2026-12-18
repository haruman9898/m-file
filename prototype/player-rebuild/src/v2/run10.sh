#!/bin/bash
# usage: run10.sh <tag>  (env: SIG SMAX GAIN, PANEL_* など)  → src/v2/c_<tag>/final/player_robot_v2.{blend,glb}
cd /home/user/m-file/prototype/player-rebuild
BP=/home/user/m-file/bpyenv/bin/python; P=/tmp/claude-0/s/581856396414/scratchpad/v7/bin/python; T=$1; C=src/v2/c_$T; mkdir -p $C
export PANEL_THR=0.0016 PANEL_EDGE=0.015 PANEL_LIP=${PANEL_LIP:-0.005} PANEL_GRV=${PANEL_GRV:-0.0065} PANEL_GT=0.004
$BP src/build_robot.py -- $PWD/$C >/dev/null 2>&1
$BP src/v2/dump2.py -- $C/player_robot.blend $C/full.npz >/dev/null 2>&1
$P -I src/v2/warp4.py $PWD $C/full.npz $C/verts.npz > /tmp/w$T.log 2>&1
$BP src/v2/apply_verts.py -- $C/player_robot.blend $C/verts.npz $C/st1 >/dev/null 2>&1
GD=0 RND=0 NEAR=0 $BP src/v2/grooves9.py -- $C/st1/player_robot_v2.blend $C/g.blend $PWD > /tmp/g$T.log 2>&1
$BP src/v2/dump2.py -- $C/g.blend $C/gfull.npz >/dev/null 2>&1
$P -I src/v2/stretch.py $PWD $C/gfull.npz $C/stv.npz > /tmp/s$T.log 2>&1
$BP src/v2/apply_verts.py -- $C/g.blend $C/stv.npz $C/st2 >/dev/null 2>&1
mkdir -p $C/final; $BP src/v2/clean.py -- $C/st2/player_robot_v2.blend $C/final/player_robot_v2.blend $PWD > /tmp/c$T.log 2>&1
$P -I src/v2/sil_iou.py $PWD $C/stv.npz > $C/sil.json 2>&1
touch /tmp/done10$T
