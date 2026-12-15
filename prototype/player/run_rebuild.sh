#!/bin/bash
cd /home/user/m-file/prototype/player; P=/tmp/claude-0/s/581856396414/scratchpad; B=/home/user/m-file/bpyenv/bin/python
python3 -I compose_tex.py $P/mat/robot robot >/dev/null && python3 -I compose_tex.py $P/mat/gun gun >/dev/null && $B apply_material.py -- $P/mat/pb4u.blend $P/mat/robot $P/mat/pb4m.blend robot 2>&1 | grep -E "Error"; $B apply_material.py -- $P/prpack/player-robot-rigging-pack/machine-gun.glb $P/mat/gun $P/mat/machine-gun-mat.glb gun 2>&1 | grep -E "Error"
$P/mat/go.sh $1 $2 >/dev/null
cd $P/mat/t3x 2>/dev/null; cd $P/t3 && cp $P/$1/player-robot-rigged-gun.glb g.glb
(python3 -m http.server 8792 >/dev/null 2>&1 & echo $! > $P/srv.pid); sleep 1; cd $P
for v in full gun; do NODE_PATH=$(npm root -g) timeout 100 node shot3.js g.glb 1 $v $P/mat/three_$2_$v.png 2>&1|head -2; done; kill $(cat $P/srv.pid)
python3 - <<PY
from PIL import Image
P='$P/mat/'
ims=[Image.open(P+f'three_$2_{v}.png').convert('RGB').resize((420,600)) for v in ('full','gun')]+[Image.open(P+f'r_$2/$2_{k}.png').convert('RGB').resize((420,600)) for k in ('right','gun_right')]
W=Image.new('RGB',(1680,600));[W.paste(i,(k*420,0)) for k,i in enumerate(ims)];W.save(P+'chk_$2.png')
PY
