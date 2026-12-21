import numpy as np, sys, json
from PIL import Image
sys.path.insert(0,'tools')
import cams
S=cams.S; R0=cams.R0
M=cams.MASK; Wm=cams.WHITE
def smooth(a,k):
    k=int(k); 
    if k<1: return a
    p=np.pad(a,(k,k),mode='edge'); return np.convolve(p,np.ones(2*k+1)/(2*k+1),mode='valid')
def runs_ok(row):  # extreme cols of a boolean row ignoring isolated specks (<6px run)
    idx=np.nonzero(row)[0]
    if len(idx)==0: return None
    # drop outlying groups: keep groups with >=6 px
    groups=np.split(idx,np.nonzero(np.diff(idx)>8)[0]+1)
    g=[x for x in groups if len(x)>=6]
    if not g: return None
    return g[0][0],g[-1][-1]
KY=cams.CFG.get('ky',1.0)
YT=0.72; ys=np.arange(0,YT+1e-6,0.01); ys_n=np.arange(-0.24,0.5+1e-6,0.01)
def side_ext(mask_r,mask_l,y,use='white'):
    row=int(round(R0-y*S)); out=[]
    e1=runs_ok(mask_r[row,670:1355]); e2=runs_ok(mask_l[row,1955:2640])
    z=[]
    if e1: z.append(((e1[0]+670-1012)/S,(e1[1]+670-1012)/S))
    if e2: z.append(((2295.5-(e2[1]+1955))/S,(2295.5-(e2[0]+1955))/S))
    if not z: return None
    return (np.mean([a for a,b in z]),np.mean([b for a,b in z]))
def build(phi,ryf):
    ph=np.radians(phi)
    # armor ZB/ZF from white side silhouette
    zb=[];zf=[]
    for y in ys:
        e=side_ext(Wm,Wm,y)
        zb.append(e[0] if e else np.nan); zf.append(e[1] if e else np.nan)
    zb=np.array(zb);zf=np.array(zf)
    def fill(a):
        i=np.arange(len(a)); g=~np.isnan(a); return np.interp(i,i[g],a[g])
    zb=fill(zb);zf=fill(zf)
    # full silhouette z extents for neck
    nb=[];nf=[]
    for y in ys_n:
        e=side_ext(M,M,y); nb.append(e[0] if e else np.nan); nf.append(e[1] if e else np.nan)
    nb=fill(np.array(nb)); nf=fill(np.array(nf))
    zc=lambda y:(np.interp(y,ys,zf)+np.interp(y,ys,zb))/2
    def width(mask,cx,x0,x1,sign,cam_ry,zfun,sg):
        res={}
        for row in range(330,1160):
            e=runs_ok(mask[row,x0:x1])
            if not e: continue
            # y from row: row=ry - S*(y cos - sg*z sin)  (sg=+1 front,-1 back)
            y=0.0
            for _ in range(6): y=((cam_ry-row)/(S*KY)+sg*zfun(y)*np.sin(ph))/np.cos(ph)
            res[row]=(y,(e[0]+x0-cx)/S,(e[1]+x0-cx)/S)
        return res
    zfn=lambda y: zc(y) if y>=0 else np.interp(y,ys_n,(nb+nf)/2)
    fr_w=width(Wm,365.0,110,625,1,ryf,zc if True else None,1)
    fr_a=width(M,365.0,110,625,1,ryf,zfn,1)
    bk_a=width(M,1654.5,1400,1910,1,ryf,zfn,-1)
    def tab(res,yv,sym=True):
        yy=np.array([v[0] for v in res.values()]); lo=np.array([v[1] for v in res.values()]); hi=np.array([v[2] for v in res.values()])
        o=np.argsort(yy); yy=yy[o]; hw=((hi-lo)/2)[o]; c=((hi+lo)/2)[o]
        return np.interp(yv,yy,hw,left=np.nan,right=np.nan)
    Wa=tab(fr_w,ys); Wa=np.where(np.isnan(Wa),0.03,Wa)
    Wn_f=tab(fr_a,ys_n); Wn_b=tab(bk_a,ys_n)
    Wn=np.where(np.isnan(Wn_f),Wn_b,np.where(np.isnan(Wn_b),Wn_f,np.maximum(Wn_f,Wn_b)))
    Wn=np.where(np.isnan(Wn),0.2,Wn)
    return dict(ys=ys,Wa=smooth(Wa,2),zf=smooth(zf,2),zb=smooth(zb,2),ys_n=ys_n,Wn=smooth(Wn,2),nb=smooth(nb,2),nf=smooth(nf,2))
def write(p,path='work/profile.txt'):
    with open(path,'w') as f:
        for k,yk in (('W','ys'),('ZF','ys'),('ZB','ys')):
            arr={'W':p['Wa'],'ZF':p['zf'],'ZB':p['zb']}[k]
            f.write(k+' %d\n'%len(arr)); 
            for y,v in zip(p[yk],arr): f.write('%.4f %.4f\n'%(y,v))
        for k,arr in (('NW',p['Wn']),('NZF',p['nf']),('NZB',p['nb'])):
            f.write(k+' %d\n'%len(arr))
            for y,v in zip(p['ys_n'],arr): f.write('%.4f %.4f\n'%(y,v))
if __name__=='__main__':
    phi=float(sys.argv[1]) if len(sys.argv)>1 else 25; ryf=float(sys.argv[2]) if len(sys.argv)>2 else R0+110
    p=build(phi,ryf); write(p)
    for y in (0,0.1,0.2,0.3,0.4,0.5,0.6,0.7):
        i=int(round(y/0.01)); print(y,'W',round(p['Wa'][i],3),'ZF',round(p['zf'][i],3),'ZB',round(p['zb'][i],3))
    for y in (-0.2,-0.1,0,0.1,0.3):
        i=int(round((y+0.24)/0.01)); print('neck',y,'W',round(p['Wn'][i],3),'z',round(p['nb'][i],3),round(p['nf'][i],3))
