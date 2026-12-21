import sys; sys.path.insert(0,'tools')
import numpy as np, cams, os, subprocess
import fit_profile as fp
S=cams.S; R0=cams.R0
ys=np.arange(0,0.7251,0.0125)
def edges(sil,x0,x1,row):
    idx=np.nonzero(sil[row,x0:x1])[0]
    return (idx.min()+x0,idx.max()+x0) if len(idx) else None
def run(it):
    corr_old={}
    if os.path.exists('work/corr.txt'):
        t=open('work/corr.txt').read().split('\n'); 
    subprocess.run(['./headgen','output/t.glb'],check=True,capture_output=True)
    sil={}
    for v in ('right','left','front','back'):
        cams.rast(v,'work/c_'+v); d=cams.load_ids('work/c_'+v); sil[v]=d['m']==0   # armor only
    dzf=[];dzb=[];dw=[]
    M=cams.MASK
    for y in ys:
        row=int(round(R0-y*S)); zf=[];zb=[]
        a=edges(sil['right'],670,1355,row); b=edges(M,670,1355,row)
        a2=edges(sil['left'],1955,2640,row); b2=edges(M,1955,2640,row)
        if a and b and a2 and b2:
            zf.append((b[1]-a[1])/S); zf.append(-(b2[0]-a2[0])/S)   # left view: z=(cx-col)/S => front edge is min col
            zb.append((b[0]-a[0])/S); zb.append(-(b2[1]-a2[1])/S)
        dzf.append(np.mean(zf) if zf else 0); dzb.append(np.mean(zb) if zb else 0)
    # width from front/back at rows given through camera mapping (use z=mid)
    for y in ys:
        zc=(fp_zc(y))
        row=int(round(cams.CAMS['front'][1]-cams.CFG.get('ky',1)*S*(y*np.cos(np.radians(cams.PIT))-zc*np.sin(np.radians(cams.PIT)))))
        a=edges(sil['front'],110,625,row); b=edges(M,110,625,row)
        dw.append(((b[1]-b[0])-(a[1]-a[0]))/2/S if (a and b) else 0)
    return np.array(dzf),np.array(dzb),np.array(dw)
def fp_zc(y):
    # rough shell centre from armour profile ~ (ZF+ZB)/2 using the tables of the generator is not accessible; use constants
    return float(np.interp(y,[0,.3,.5,.7],[.03,-.0,-.02,-.1]))
def smooth(a,k=3):
    p=np.pad(a,(k,k),mode='edge'); return np.convolve(p,np.ones(2*k+1)/(2*k+1),mode='valid')
if __name__=='__main__':
    n=int(sys.argv[1]) if len(sys.argv)>1 else 2
    tot={'W':np.zeros(len(ys)),'ZF':np.zeros(len(ys)),'ZB':np.zeros(len(ys))}
    if os.path.exists('work/corr.txt'): os.remove('work/corr.txt')
    for it in range(n):
        dzf,dzb,dw=run(it)
        # apply only where armour defines the boundary: ZF all y; ZB for y>=0.5 ; W for y>=0.28
        dzb=np.where(ys>=0.5,dzb,0); dw=np.where(ys>=0.28,dw,0)
        tot['ZF']+=0.8*smooth(np.clip(dzf,-0.06,0.06)); tot['ZB']+=0.8*smooth(np.clip(dzb,-0.06,0.06)); tot['W']+=0.8*smooth(np.clip(dw,-0.06,0.06))
        with open('work/corr.txt','w') as f:
            for k in ('W','ZF','ZB'):
                f.write('%s %d\n'%(k,len(ys)))
                for y,v in zip(ys,tot[k]): f.write('%.4f %.5f\n'%(y,v))
        r=cams.eval_all(); print(it,{k:round(float(v),3) for k,v in r.items()},flush=True)
