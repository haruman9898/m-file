#!/bin/bash
# usage: run9.sh <GD> <tag> [GW]
cd /home/user/m-file/prototype/player-rebuild
BP=/home/user/m-file/bpyenv/bin/python; P=/tmp/claude-0/s/581856396414/scratchpad/v7/bin/python
$BP src/v2/apply_verts.py -- output/player_robot.blend src/v2/v9_verts.npz src/v2/stage9 >/dev/null 2>&1
GD=$1 GW=${3:-3.6} $BP src/v2/grooves9.py -- src/v2/stage9/player_robot_v2.blend src/v2/stage9/g$2.blend $PWD > /tmp/g$2.log 2>&1
rm -rf renders/$2; mkdir -p renders/$2
CALFILE=$PWD/src/v2/hull_cal_full.json KEY=1.8 FILL=0.6 ENV=0.55 SAMP=24 $BP src/render_views.py -- src/v2/stage9/g$2.blend renders/$2/_raw front,right,back,left clay > /tmp/r$2.log 2>&1
python3 src/compose.py renders/$2 front,right,back,left clay >/dev/null 2>&1
$P -I src/v2/metrics_v8.py $PWD $2 > /tmp/m$2.txt 2>&1
touch /tmp/done$2
