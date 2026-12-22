"""元の形を測る・拡大する(座標は規格: Y上・+Z前・+X左、左右は |x|)
断面: python measure.py -- --input raw.glb --spec rig_spec.json --x 0.12,0.19 --y 0.63,0.66,0.69 [--hist 1]
拡大: python measure.py -- --input raw.glb --spec rig_spec.json --center 0,1.17,0 --size 0.34 --az 180,140 --out dir
      (az 0=正面 180=背面。目盛りは size/10 ごと、画像中央が center)"""
import os,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
a=args('input','spec',x='0,0.05',y='',hist='',center='',size='0.34',az='180',out='.')
S=json.load(open(a.spec,encoding='utf-8'));o,bm=load_source(a.input,S);symmetrize(bm)
f=lambda s:[float(v) for v in s.split(',')]
if a.y:
    P=np.array([(v.co.x,v.co.z,-v.co.y) for v in bm.verts]);x0,x1=f(a.x)
    for y in f(a.y):
        m=(np.abs(P[:,0])>=x0)&(np.abs(P[:,0])<x1)&(np.abs(P[:,1]-y)<0.008)
        if not m.any(): print('CUT y',y,'なし');continue
        z=P[m,2];print('CUT y',y,'z',np.round([z.min(),z.max()],3),'点',int(m.sum()))
        if a.hist:
            h,e=np.histogram(z,bins=24);print('    ',' '.join(f'{e[i]:.3f}:{h[i]}' for i in range(len(h)) if h[i]))
if a.center:
    from PIL import Image,ImageDraw
    bm.to_mesh(o.data);size=float(a.size);os.makedirs(a.out,exist_ok=True)
    setup_render(900,900,size/1.08)
    for az in f(a.az):
        path=os.path.join(a.out,f'raw_{int(az)}.png');shot(path,az,bl(f(a.center)))
        im=Image.open(path).convert('RGB');d=ImageDraw.Draw(im)
        for i in range(-5,6):
            p=450+i*90;d.line([(p,0),(p,8)],fill=(255,80,80),width=2);d.line([(0,p),(8,p)],fill=(255,80,80),width=2)
            d.text((12,p-6),f'{-i*size/10:+.3f}',fill=(255,80,80))
        im.save(path);print('SHOT',os.path.abspath(path))
