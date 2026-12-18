#!/bin/bash
# usage: pose_4view.sh <pose.blend> <outdir> [res] [samp]  -> <outdir>/r14_assault_4view.png
BL=$1; OD=$2; RES=${3:-560,920}; SAMP=${4:-48}
mkdir -p $OD/_views; cd /home/user/m-file/prototype/weapons/src
CENTER=0,0,1.03 SCALE=2.3 RES=$RES SAMP=$SAMP /home/user/m-file/bpyenv/bin/python render_weapons.py -- $BL $OD/_views v front,right,back,left dusk+clay 2>&1 | tail -1
/tmp/claude-0/s/581856396414/scratchpad/v7/bin/python -I - <<PY
import cv2, numpy as np
od='$OD'; rows=[]
for mode in ('dusk','clay'):
    cols=[]
    for v,lab in (('front','FRONT (muzzle side)'),('right','RIGHT'),('back','BACK'),('left','LEFT')):
        im=cv2.imread(f'{od}/_views/v_{v}_{mode}.png'); cv2.putText(im,lab,(14,34),cv2.FONT_HERSHEY_SIMPLEX,0.8,(255,255,255) if mode=='dusk' else (30,30,30),2,cv2.LINE_AA); cols.append(im)
    rows.append(np.hstack(cols))
cv2.imwrite(f'{od}/r14_assault_4view.png',np.vstack(rows)); print('ok')
PY
