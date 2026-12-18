cd /home/user/m-file/prototype/weapons; PY=/home/user/m-file/bpyenv/bin/python; g=sniper
W=$(python3 -c "import json;print(','.join(map(str,json.load(open('output/fit3_$g.json'))['gun_pos'])))")
CENTER=-0.15,-0.35,1.45 SCALE=1.6 RES=1200,900 SAMP=10 $PY src/render_weapons.py -- output/robot_fit3_$g.blend renders fit_$g right,front,top,q34f mat > renders/log3b_$g.txt 2>&1
CENTER=$W SCALE=0.7 RES=1000,800 SAMP=10 $PY src/render_weapons.py -- output/robot_fit3_$g.blend renders fitzoom_$g right,top,q34f,back mat >> renders/log3b_$g.txt 2>&1
echo done > renders/done_r2b.txt
