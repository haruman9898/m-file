#!/bin/bash
# usage: run9b.sh <PANEL_THR> <PANEL_EDGE> <tag> <GD> <RND> <EMIN> <NEAR> <GW>
cd /home/user/m-file/prototype/player-rebuild
BP=/home/user/m-file/bpyenv/bin/python; P=/tmp/claude-0/s/581856396414/scratchpad/v7/bin/python; T=$3
mkdir -p src/v2/b_$T
PANEL_THR=$1 PANEL_EDGE=$2 PANEL_LIP=${PL:-0.0015} PANEL_GRV=${PG:-0.0035} PANEL_GT=${PGT:-0.0035} $BP src/build_robot.py -- $PWD/src/v2/b_$T >/dev/null 2>&1
$BP src/v2/dump2.py -- src/v2/b_$T/player_robot.blend src/v2/b_$T/full.npz >/dev/null 2>&1
$P -I src/v2/warp3.py $PWD src/v2/b_$T/full.npz src/v2/b_$T/verts.npz > /tmp/w$T.log 2>&1
$BP src/v2/apply_verts.py -- src/v2/b_$T/player_robot.blend src/v2/b_$T/verts.npz src/v2/b_$T/st >/dev/null 2>&1
GD=$4 RND=$5 EMIN=$6 NEAR=$7 GW=$8 $BP src/v2/grooves9.py -- src/v2/b_$T/st/player_robot_v2.blend src/v2/b_$T/g.blend $PWD > /tmp/g$T.log 2>&1
rm -rf renders/$T; mkdir -p renders/$T
CALFILE=$PWD/src/v2/hull_cal_full.json KEY=1.8 FILL=0.6 ENV=0.55 SAMP=24 $BP src/render_views.py -- src/v2/b_$T/g.blend renders/$T/_raw front,right,back,left clay > /tmp/r$T.log 2>&1
python3 src/compose.py renders/$T front,right,back,left clay >/dev/null 2>&1
$P -I src/v2/metrics_v8.py $PWD $T > /tmp/m$T.txt 2>&1
touch /tmp/done$T
