#!/bin/bash
# R13: c_l(R12) の stv.npz に 太り補正(shrink)を掛け、ミラー→適用→clean。 usage: run13.sh <tag> (env: shrink 用 GP M MY KC PCT G)
cd /home/user/m-file/prototype/player-rebuild
BP=/home/user/m-file/bpyenv/bin/python; P=/tmp/claude-0/s/581856396414/scratchpad/v7/bin/python; T=$1; S=src/v2/c_l; C=src/v2/c_$T; mkdir -p $C/final
YEL=$PWD/$S/yel.npz $P -I src/v2/shrink.py $PWD $S/stv.npz $C/shr_L.npz > /tmp/shr$T.log 2>&1
$P -I src/v2/mirror_npz.py $S/stv.npz $C/shr_L.npz $C/shr.npz
$BP src/v2/apply_verts.py -- $S/g.blend $C/shr.npz $C/st3 >/dev/null 2>&1
$BP src/v2/clean.py -- $C/st3/player_robot_v2.blend $C/final/player_robot_v2.blend $PWD > /tmp/c$T.log 2>&1
$P -I src/v2/widths.py $PWD $C/shr.npz > $C/widths.txt 2>&1
$P -I src/v2/sil_iou.py $PWD $C/shr.npz > $C/sil.json 2>&1
touch /tmp/done13$T
