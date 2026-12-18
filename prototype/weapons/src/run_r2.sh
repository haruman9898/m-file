cd /home/user/m-file/prototype/weapons; PY=/home/user/m-file/bpyenv/bin/python
for g in assault sniper; do
 SAMP=12 $PY src/render_weapons.py -- output/rifle_$g.blend renders $g right,left,front,back,top mat+clay+mask+dusk+white > renders/log_$g.txt 2>&1
 RES=1200,900 SCALE=1.7 SAMP=12 $PY src/render_weapons.py -- output/rifle_$g.blend renders $g q34f,q34b mat+clay+dusk+white > renders/log2_$g.txt 2>&1
 RES=1200,900 SCALE=1.7 SAMP=12 $PY src/render_weapons.py -- output/rifle_$g.blend renders _m$g q34f,q34b mask >> renders/log2_$g.txt 2>&1
done
$PY src/compare3.py -- $PWD/renders/compare3_round2.png $PWD/output/compare3_round2.json > renders/log_c3.txt 2>&1
for g in assault sniper; do
 W=$(python3 -c "import json;print(','.join(map(str,json.load(open('output/fit3_$g.json'))['gun_pos'])))")
 CENTER=-0.15,-0.35,1.45 SCALE=1.6 RES=1200,900 SAMP=10 $PY src/render_weapons.py -- output/robot_fit3_$g.blend renders fit_$g right,front,top,q34f mat > renders/log3_$g.txt 2>&1
 CENTER=$W SCALE=0.7 RES=1000,800 SAMP=10 $PY src/render_weapons.py -- output/robot_fit3_$g.blend renders fitzoom_$g right,top,q34f,back mat >> renders/log3_$g.txt 2>&1
done
echo done > renders/done_r2.txt
