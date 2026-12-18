import numpy as np, json, sys
sys.argv=['x']
exec(open('/home/user/m-file/prototype/player-rebuild/src/review_measure.py').read().split("res={}")[0])
from PIL import ImageDraw
def fillholes(m):
    im=Image.fromarray((m*255).astype(np.uint8)); 
    pad=Image.new('L',(im.width+2,im.height+2),0); pad.paste(im,(1,1))
    ImageDraw.floodfill(pad,(0,0),128)
    a=np.asarray(pad)[1:-1,1:-1]; return a!=128
def refmask(v,th=0.58):
    rg=lum(load(B+f'input/{v}.png')); return fillholes(ero(dil(rg<th,3),3))
def rmask(p): return np.asarray(Image.open(p).convert('RGBA'))[...,3]>128
SRC={'R12':B+'renders/review/r12_base/_raw/','R14':B+'renders/v2/_raw/'}
# parts: (view -> name -> (x0,x1,y0,y1) or list of boxes)
FB=lambda: {'head':(440,680,259,470),'shoulder':(20,1100,520,640),'chest':(350,770,640,960),'waist':(240,880,960,1100),
 'upperarm':[(20,350,640,850),(770,1100,640,850)],'forearm':[(20,350,850,1065),(770,1100,850,1065)],'hand':[(20,350,1065,1280),(770,1100,1065,1280)],
 'thigh':(240,880,1100,1480),'shin':(240,880,1480,1990),'foot':(200,920,1990,2115)}
P={'front':FB(),'back':FB(),
 'right':{'head':(440,720,236,470),'torso':(395,800,470,960),'thigh':(380,770,960,1480),'shin':(380,770,1480,1990),'foot':(380,780,1990,2115)},
 'left':{'head':(400,680,236,470),'torso':(320,725,470,960),'thigh':(350,740,960,1480),'shin':(350,740,1480,1990),'foot':(340,740,1990,2115)}}
def bm(shape,b):
    return boxmask(shape,tuple(b) if isinstance(b,list) else b)
out={}; old=json.load(open(B+'output/review_width_round13.json'))
for th in (0.58,0.65):
  for v in P:
    ref=refmask(v,th); 
    for tag,d in SRC.items():
        w=rmask(d+f'{v}_mat_raw.png')
        out.setdefault(th,{}).setdefault(v,{})[tag]={'area':float(w.sum()/ref.sum()),'ref_area':int(ref.sum()),'area_px':int(w.sum()),
          'iou':float((ref&w).sum()/(ref|w).sum()),'parts':{n:float((w&bm(w.shape,b)).sum()/max((ref&bm(w.shape,b)).sum(),1)) for n,b in P[v].items()}}
json.dump(out,open(B+'output/review_width_round14.json','w'),indent=1)
print('--- R12 R13 R14 (th 0.58)')
for v in P:
    o=old['0.58'][v]
    print(v,'area %.3f %.3f %.3f'%(out[0.58][v]['R12']['area'],o['R13']['area'],out[0.58][v]['R14']['area']),'iou %.3f %.3f %.3f'%(out[0.58][v]['R12']['iou'],o['R13']['iou'],out[0.58][v]['R14']['iou']))
    print('  ',' '.join('%s %.2f/%.2f/%.2f'%(n,out[0.58][v]['R12']['parts'][n],o['R13']['parts'][n],out[0.58][v]['R14']['parts'][n]) for n in P[v]))
