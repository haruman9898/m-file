#!/bin/bash
cd /home/user/m-file/prototype/player-rebuild
rm -rf renders/v2; mkdir -p renders/v2
CALFILE=$PWD/src/v2/hull_cal_full.json KEY=1.8 FILL=0.6 ENV=0.55 SAMP=24 /home/user/m-file/bpyenv/bin/python src/render_views.py -- output/player_robot_v2.blend renders/v2/_raw front,right,back,left,q34f,q34b both > /tmp/rfin.log 2>&1
python3 src/compose.py renders/v2 front,right,back,left,q34f,q34b mat >/dev/null 2>&1
python3 src/compose.py renders/v2 front,right,back,left,q34f,q34b clay >/dev/null 2>&1
touch /tmp/donefin
