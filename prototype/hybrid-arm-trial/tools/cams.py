import numpy as np, subprocess, os, json
from PIL import Image
S=1157.0; R0=1425.0
CAMS={ # name: (cx, ry, yaw, pitch)   orthographic, pitch 0; x=0 / z=0 at the shoulder cap centre, y=0 at the fingertips
 'front':(401.0,R0,0,0.0),'right':(1010.0,R0,-90,0.0),'back':(1680.0,R0,180,0.0),'left':(2334.0,R0,90,0.0)}
CFG={}
COLS={'front':(200,560),'right':(820,1280),'back':(1500,1850),'left':(2100,2520)}
ROWCUT=1105   # IoU over the arm only (the hands are drawn in a different pose in every view)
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
