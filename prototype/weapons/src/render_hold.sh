#!/bin/bash
# usage: render_hold.sh <blend> <label>   -> renders/hold_<label>_<view>_mat.png (全体), holdR_/holdL_ (手のアップ)
cd /home/user/m-file/prototype/weapons; PY=/home/user/m-file/bpyenv/bin/python; B=$1; T=$2
C=$($PY src/centers.py -- $B 2>&1 | grep CENTERS); CR=$(echo $C | cut -d' ' -f2); CL=$(echo $C | cut -d' ' -f3)
export SAMP=${SAMP:-12}
CENTER=-0.15,-0.45,1.40 SCALE=1.1 RES=1100,1100 $PY src/render_weapons.py -- $B renders hold_$T front,right,q34f mat > /dev/null 2>&1
CENTER=$CR SCALE=0.30 RES=800,800 $PY src/render_weapons.py -- $B renders holdR_$T right,front,q34f mat > /dev/null 2>&1
CENTER=$CL SCALE=0.30 RES=800,800 $PY src/render_weapons.py -- $B renders holdL_$T right,front,q34f mat > /dev/null 2>&1
echo done
