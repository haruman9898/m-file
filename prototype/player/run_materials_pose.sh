#!/bin/bash
# usage: go.sh <outdir> <tag>
cd /home/user/m-file/prototype/player; P=/tmp/claude-0/s/581856396414/scratchpad; B=/home/user/m-file/bpyenv/bin/python
rm -rf $P/$1; mkdir -p $P/$1
JTS=.7 EXT=.7399 HG=1 FG=1 SCOPE=1.8 MAGS=1.8 HGW=.08 HGH=.07 BARR=1.8 HGL=.5 KEEPMAT=1 env $(cat $P/mat/env.sh) $B aim_pose2.py -- $P/mat/pb4m.blend $P/mat/machine-gun-mat.glb $P/$1 0 2>&1 | grep -E "Error|Traceback|EXPORTED"
SAMP=${SAMP:-32} $B render_compare.py -- $P/$1/stageC_aim.blend $P/mat/r_$2 $2 0 2>&1 | grep -E "Error|Traceback"
cd $P/mat/r_$2 && python3 -c "
from PIL import Image
n=['$2_front','$2_right','$2_back','$2_gun_right','$2_gun_3q']
ims=[Image.open(x+'.png').convert('RGB').resize((350,500)) for x in n]
W=Image.new('RGB',(1750,500));[W.paste(i,(k*350,0)) for k,i in enumerate(ims)];W.save('m.png')"
