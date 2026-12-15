#!/bin/bash
# usage: run2.sh <n> [ENV=VAL ...]
P=/tmp/claude-0/s/581856396414/scratchpad; B=/home/user/m-file/bpyenv/bin/python; n=$1; shift; mkdir -p $P/ph$n; rm -f $P/ph$n/fin
cd /home/user/m-file/prototype/player
env "$@" $B aim_pose2.py -- ${STAGEB:-$P/pb3/stageB_rigged.blend} $P/prpack/player-robot-rigging-pack/machine-gun.glb $P/ph$n 0 > $P/ph$n/log 2>&1
$B render_3q.py -- $P/ph$n/stageC_aim.blend $P/ph$n/v > /dev/null 2>&1
python3 -c "
from PIL import Image
P='$P/ph$n/v_'
W=Image.new('RGB',(1400,1000))
for i,n in enumerate(('3q_fl','3q_fr')): W.paste(Image.open(P+n+'.png').convert('RGB'),(i*700,0))
W.save('$P/ph${n}_3q.png')"
echo fin > $P/ph$n/fin
