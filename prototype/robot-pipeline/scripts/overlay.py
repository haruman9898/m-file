"""関節と骨を確認画像に重ねる: python overlay.py --spec rig_spec.json --dir <segment.pyの出力> --out sheet.png"""
import json,argparse
from PIL import Image,ImageDraw
ap=argparse.ArgumentParser();[ap.add_argument(a,required=True) for a in ('--spec','--dir','--out')];a=ap.parse_args()
S=json.load(open(a.spec,encoding='utf-8'));H=S['height'];ppm=1200/(H*1.08)
sheet=Image.new('RGB',(2400,1200))
for i,(n,axis,sign) in enumerate((('front',0,1),('side',2,-1),('back',0,-1))):
  im=Image.open(f'{a.dir}/parts_{n}.png').convert('RGB');d=ImageDraw.Draw(im)
  uv=lambda p:(400+sign*p[axis]*ppm,600-(p[1]-H/2)*ppm)
  for j,p in S['joints'].items():
    if n=='side' and j.endswith('_R'): continue
    par=S['bones'][j]
    if par and par!='root' and not (n=='side' and j.startswith(('shoulder','backpack'))): d.line([uv(p),uv(S['joints'][par])],fill=(0,0,0),width=3)
  for j,p in S['joints'].items():
    if j=='root' or (n=='side' and j.endswith('_R')): continue
    u,v=uv(p);d.ellipse([u-6,v-6,u+6,v+6],fill=(255,255,255),outline=(0,0,0),width=2)
  d.text((10,10),n,fill=(0,0,0));sheet.paste(im,(i*800,0))
sheet.save(a.out)
