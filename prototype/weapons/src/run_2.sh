cd /home/user/m-file/prototype/weapons; PY=/home/user/m-file/bpyenv/bin/python
for g in assault sniper; do
 RES=1200,900 SCALE=1.7 SAMP=16 $PY src/render_weapons.py -- output/rifle_$g.blend renders $g q34f,q34b mat+clay+dusk+white > renders/log2_$g.txt 2>&1
done
for g in assault sniper; do
 CENTER=-0.15,-0.35,1.45 SCALE=1.6 RES=1200,900 SAMP=12 $PY src/render_weapons.py -- output/robot_fit_$g.blend renders fit_$g right,front,top,q34f mat > renders/log3_$g.txt 2>&1
 CENTER=-0.22,-0.45,1.50 SCALE=0.7 RES=1000,800 SAMP=12 $PY src/render_weapons.py -- output/robot_fit_$g.blend renders fitzoom_$g right,top,q34f mat >> renders/log3_$g.txt 2>&1
done
echo done > renders/done2.txt
