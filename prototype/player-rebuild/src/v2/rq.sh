#!/bin/bash
# usage: rq.sh <blend> <outdir> <views> [mode]
cd /home/user/m-file/prototype/player-rebuild
rm -rf $2; mkdir -p $2
CALFILE=$PWD/src/v2/hull_cal_full.json KEY=1.8 FILL=0.6 ENV=0.55 SAMP=${SAMP:-24} /home/user/m-file/bpyenv/bin/python src/render_views.py -- $1 $2/_raw $3 ${4:-clay} > /tmp/rq.log 2>&1
python3 src/compose.py $2 $3 ${4:-clay} >/dev/null 2>&1
