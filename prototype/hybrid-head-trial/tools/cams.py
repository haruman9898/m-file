import numpy as np, subprocess, os, json
from PIL import Image
S=846.0; R0=950.0
CFG=json.load(open('work/cams.json')) if os.path.exists('work/cams.json') else {}
PIT=CFG.get('pitch',25.0); RYF=CFG.get('ry_front',R0+110); RYB=CFG.get('ry_back',R0+110)
CAMS={ # name: (cx, ry, yaw, pitch)
 'front':(365.0,RYF,0,PIT),'right':(1012.0,R0,-90,0),'back':(1654.5,RYB,180,PIT),'left':(2295.5,R0,90,0)}
COLS={'front':(110,625),'right':(670,1355),'back':(1400,1910),'left':(1955,2640)}
ROWCUT=1130
def reload():
    global CFG,PIT,RYF,RYB,CAMS
    CFG=json.load(open('work/cams.json')) if os.path.exists('work/cams.json') else {}
    PIT=CFG.get('pitch',25.0); RYF=CFG.get('ry_front',R0+110); RYB=CFG.get('ry_back',R0+110)
    CAMS['front']=(365.0,RYF,0,PIT); CAMS['back']=(1654.5,RYB,180,PIT)
def rast(view,pre,ss=1,tex=None,mesh='work/mesh.bin',W=2688,H=1512):
    os.environ['KY']=str(CFG.get('ky',1.0) if view in ('front','back') else 1.0)
    cx,ry,yaw,pit=CAMS[view]
    a=['./rast',mesh,pre,str(W),str(H),str(cx),str(ry),str(S),str(yaw),str(pit),str(ss)]
    if tex: a+=[tex[0],str(tex[1]),str(tex[2])]
    subprocess.run(a,check=True)
def load_ids(pre,W=2688,H=1512):
    d=np.fromfile(pre+'.ids',dtype=np.dtype([('m','<i4'),('t','<i4'),('b1','<f4'),('b2','<f4'),('z','<f4')]))
    return d.reshape(H,W)
def load_rgba(pre,W=2688,H=1512): return np.fromfile(pre+'.rgba',np.uint8).reshape(H,W,4)
MASK=np.array(Image.open('work/mask_all.png'))>0
WHITE=np.array(Image.open('work/mask_white.png'))>0
def iou(sil,view,ref=MASK):
    a,b=COLS[view]; m=np.zeros_like(ref); m[:ROWCUT,a:b]=True
    A=sil&m; B=ref&m; return (A&B).sum()/max(1,(A|B).sum())
def eval_all(prefix='work/v'):
    out={}
    for v in CAMS:
        rast(v,f'{prefix}_{v}'); d=load_ids(f'{prefix}_{v}'); sil=d['m']>=0
        out[v]=iou(sil,v)
    return out
if __name__=='__main__':
    r=eval_all(); print({k:round(v,3) for k,v in r.items()}, 'mean',round(sum(r.values())/4,3))
