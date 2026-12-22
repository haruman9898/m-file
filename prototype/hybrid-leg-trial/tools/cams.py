import numpy as np, subprocess, os, json
from PIL import Image
S=868.0; R0=1425.0
CAMS={ # name: (cx, ry, yaw, pitch)   orthographic; x=0 centre line, y=0 at the soles
 'front':(416.0,R0,0,0.0),'right':(1060.0,R0,-90,0.0),'back':(1688.0,R0,180,0.0),'left':(2321.0,R0,90,0.0)}
CFG={}
COLS={'front':(170,660),'right':(890,1200),'back':(1450,1920),'left':(2180,2490)}
ROWCUT=1440
def reload(): pass
def rast(view,pre,ss=1,tex=None,mesh='work/mesh.bin',W=2688,H=1512):
    os.environ['KY']='1.0'
    cx,ry,yaw,pit=CAMS[view]
    a=['./rast',mesh,pre,str(W),str(H),str(cx),str(ry),str(S),str(yaw),str(pit),str(ss)]
    if tex: a+=[tex[0],str(tex[1]),str(tex[2])]
    subprocess.run(a,check=True)
def load_ids(pre,W=2688,H=1512):
    d=np.fromfile(pre+'.ids',dtype=np.dtype([('m','<i4'),('t','<i4'),('b1','<f4'),('b2','<f4'),('z','<f4')]))
    return d.reshape(H,W)
def load_rgba(pre,W=2688,H=1512): return np.fromfile(pre+'.rgba',np.uint8).reshape(H,W,4)
MASK=np.array(Image.open('work/mask_all.png'))>0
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
