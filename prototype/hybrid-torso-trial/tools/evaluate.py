import sys, json, subprocess, os
from PIL import Image, ImageDraw
HERE=os.getcwd(); OUT=sys.argv[1] if len(sys.argv)>1 else 'renders/eval'; GLB=sys.argv[2] if len(sys.argv)>2 else 'output/torso.glb'
os.makedirs(OUT,exist_ok=True)
VIEWS=[('front',0,0,1,None),('right',-90,0,1,None),('back',180,0,1,None),('left',90,0,1,None),('q_front34',-34,12,1,None),('q_back34',214,12,1,None),('close',-25,8,2.2,'0.5,0.7,0.8')]
jobs=[]
for bg in ('white','gray'):
    for vn,yaw,pit,zm,cf in VIEWS:
        j=dict(glb='hybrid-torso-trial/'+GLB,out=f'{HERE}/{OUT}/torso_{vn}_{bg}.png',yaw=yaw,pitch=pit,zoom=zm,bg=bg,h=1.4,w=600,hh=700)
        if cf: j['cf']=cf
        jobs.append(j)
json.dump(jobs,open('work/jobs.json','w'))
subprocess.run(['node','shoot.mjs',f'{HERE}/work/jobs.json',f'{HERE}/{OUT}/three_result.json'],cwd='tools/three',check=True)
res=json.load(open(f'{OUT}/three_result.json')); print('three.js loads:',len(res),'renders, not-ok',sum(1 for v in res.values() if not v['ok']),'errs',sum(len(v.get('errs',[])) for v in res.values()))
ref=Image.open('input/torso_4view.png').convert('RGB')
CROP={'front':(150,215,700,715),'right':(780,215,1220,715),'back':(1400,215,1960,715),'left':(2180,215,2600,715)}
TW,TH=300,350
def fit(im,bg):
    im.thumbnail((TW,TH),Image.LANCZOS); t=Image.new('RGB',(TW,TH),bg); t.paste(im,((TW-im.width)//2,(TH-im.height)//2)); return t
for bg,bgc in (('white',(255,255,255)),('gray',(154,151,148))):
    sh=Image.new('RGB',(TW*7,TH*2),bgc); d=ImageDraw.Draw(sh)
    for i,(vn,*_) in enumerate(VIEWS):
        if vn in CROP: sh.paste(fit(ref.crop(CROP[vn]),bgc),(i*TW,0))
        sh.paste(Image.open(f'{OUT}/torso_{vn}_{bg}.png').resize((TW,TH),Image.LANCZOS),(i*TW,TH))
    d.text((4,4),'reference 4-view',fill=(255,0,0)); d.text((4,TH+4),'HYBRID torso',fill=(255,0,0))
    sh.save(f'{OUT}/compare_{bg}.png')
