#!/bin/bash
# usage: run_hands.sh <outdir>   手を5本指に作り直し(build_hands.py)→ 引き金つきの構え(aim_pose2.py FINGS=1 FING=2)。
cd /home/user/m-file/prototype/player; P=/tmp/claude-0/s/581856396414/scratchpad; B=/home/user/m-file/bpyenv/bin/python
$B build_hands.py -- $P/mat/pb4m.blend $P/mat/pb4h.blend 2>&1 | grep -E "Error|Traceback|HAND"
mkdir -p $1
JTS=.7 EXT=.7399 HG=1 FG=1 DELUNDER=1 SCOPE=1.8 MAGS=1.8 HGW=.08 HGH=.07 BARR=1.8 HGL=.5 KEEPMAT=1 FINGS=1 FING=2 env $(cat $P/mat/env.sh | sed 's/JTS=.*//') PALMN=.065 PALMNR=.08 RGZ=-.1 RGX=-.039 RNY=.8 RNZ=0 TRX=-.05 TRY=.18 TRZ=-.09 GAR=60,60,40 $B aim_pose2.py -- $P/mat/pb4h.blend $P/mat/machine-gun-mat.glb $1 0 2>&1 | grep -E "Error|Traceback|EXPORTED"
$B gun_overlap.py -- $1/stageC_aim.blend 2>&1 | grep OVERLAP > $1/gates.txt
