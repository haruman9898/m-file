cd /home/user/m-file/prototype/weapons
for g in assault sniper; do
 SAMP=16 /home/user/m-file/bpyenv/bin/python src/render_weapons.py -- output/rifle_$g.blend renders $g right,left,front,back,top,q34f,q34b mat+clay+mask+dusk+white > renders/log_$g.txt 2>&1
done
echo ALLDONE > renders/done.txt
