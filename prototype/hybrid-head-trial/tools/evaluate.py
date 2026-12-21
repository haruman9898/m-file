import sys, json, subprocess, os
sys.path.insert(0,'tools')
import numpy as np
from PIL import Image, ImageDraw
import cams
HERE=os.getcwd(); OUT=sys.argv[1] if len(sys.argv)>1 else 'renders/eval'; GLB=sys.argv[2] if len(sys.argv)>2 else 'output/head.glb'; TAG=sys.argv[3] if len(sys.argv)>3 else 'hybrid'
os.makedirs(OUT,exist_ok=True)
MODELS=[('init','initial-unit/output/head.glb','paste-method (initial-unit head.glb)',0.343),('cpp5','cpp-head-trial/output/head.glb','C++ only (cpp-head-trial it5)',1.005),(TAG,'hybrid-head-trial/'+GLB,'HYBRID (this trial)',1.005)]
VIEWS=[('front',0,0,1,None),('right',-90,0,1,None),('back',180,0,1,None),('left',90,0,1,None),('q_front34',-34,12,1,None),('q_back34',214,12,1,None),('close',-25,8,2.4,'0.5,0.72,0.78')]
jobs=[];meta=[]
for key,g,label,hh in MODELS:
    for bg in ('white','gray'):
        for vn,yaw,pit,zm,cf in VIEWS:
            out=f'{HERE}/{OUT}/{key}_{vn}_{bg}.png'
            j=dict(glb=g,out=out,yaw=yaw,pitch=pit,zoom=zm,bg=bg,h=hh*1.18,w=600,hh=700)
            if cf: j['cf']=cf
            jobs.append(j)
json.dump(jobs,open('work/jobs.json','w'))
subprocess.run(['node','shoot.mjs',f'{HERE}/work/jobs.json',f'{HERE}/{OUT}/three_result.json'],cwd='tools/three',check=True)
res=json.load(open(f'{OUT}/three_result.json')); errs=sum(len(v.get('errs',[])) for v in res.values()); bad=sum(1 for v in res.values() if not v['ok'])
print('three.js loads:',len(res),'renders, not-ok',bad,'total errs',errs)
ref=Image.open('../cpp-head-trial/input/head_4view.png').convert('RGB')
CROP={'front':(100,320,640,1215),'right':(660,320,1360,1215),'back':(1390,320,1920,1215),'left':(1950,320,2650,1215)}
TW,TH=300,350
def fit(im,bg):
    im.thumbnail((TW,TH),Image.LANCZOS); t=Image.new('RGB',(TW,TH),bg); t.paste(im,((TW-im.width)//2,(TH-im.height)//2)); return t
for bg,bgc in (('white',(255,255,255)),('gray',(154,151,148))):
    sh=Image.new('RGB',(TW*7,TH*4),bgc); d=ImageDraw.Draw(sh)
    for i,(vn,*_) in enumerate(VIEWS):
        if vn in CROP: sh.paste(fit(ref.crop(CROP[vn]),bgc),(i*TW,0))
    d.text((4,4),'reference 4-view',fill=(255,0,0))
    for r,(key,g,label,hh) in enumerate(MODELS):
        for i,(vn,*_) in enumerate(VIEWS):
            sh.paste(Image.open(f'{OUT}/{key}_{vn}_{bg}.png').resize((TW,TH),Image.LANCZOS),(i*TW,TH*(r+1)))
        d.text((4,TH*(r+1)+4),label,fill=(255,0,0))
    sh.save(f'{OUT}/compare_{bg}.png')
