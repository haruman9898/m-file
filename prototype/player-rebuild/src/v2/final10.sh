#!/bin/bash
cd /home/user/m-file/prototype/player-rebuild
rm -rf renders/v2; mkdir -p renders/v2/_raw
export CALFILE=$PWD/src/v2/hull_cal_full.json KEY=1.8 FILL=0.6 ENV=0.55
BP=/home/user/m-file/bpyenv/bin/python; V=front,right,back,left,q34f,q34b
SAMP=24 $BP src/render_views.py -- output/player_robot_v2.blend renders/v2/_raw $V mat+clay > /tmp/f10a.log 2>&1
touch /tmp/f10_a
SAMP=16 $BP src/render_views.py -- output/player_robot_v2.blend renders/v2/_raw $V shadow > /tmp/f10b.log 2>&1
touch /tmp/f10_b
SAMP=24 $BP src/render_views.py -- output/player_robot_v2.blend renders/v2/_raw $V dusk > /tmp/f10c.log 2>&1
touch /tmp/f10_c
python3 src/compose.py renders/v2 $V mat; python3 src/compose.py renders/v2 $V clay
touch /tmp/f10_done
