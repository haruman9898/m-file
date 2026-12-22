"""Per-row profile of one leg (mirrored average): xc (distance from the centre line), half width, z centre, half depth -> work/profile.txt"""
import numpy as np
from PIL import Image
S=868.; R0=1425.; CXF=416.; CXB=1688.; CXR=1060.; CXL=2321.
M=np.array(Image.open('work/mask_all.png'))>0
def ext(r,a,b):
    e=np.nonzero(M[r,a:b])[0]
    return (e.min()+a,e.max()+a+1) if len(e) else None
ys=np.round(np.arange(0,1.0001,0.01),2); A=np.full((len(ys),4),np.nan)
for i,y in enumerate(ys):
    r=int(min(max(round(R0-S*y),566),1415))
    if y<=0.74:
        v=[]
        for cx,a,b in ((CXF,170,660),(CXB,1450,1920)):
            for lo,hi in ((a,int(cx)),(int(cx),b)):
                e=ext(r,lo,hi)
                if e: v.append((abs((e[0]+e[1])/2-cx)/S,(e[1]-e[0])/2/S))
        if v: A[i,0],A[i,1]=np.mean(v,0)
    z=[]
    def main_run(a,b):
        e=np.nonzero(M[r,a:b])[0]
        if not len(e): return None
        if y>0.40: return (e.min()+a,e.max()+a+1)
        g=max(np.split(e,np.nonzero(np.diff(e)>1)[0]+1),key=len); return (g[0]+a,g[-1]+a+1)
    e=main_run(890,1200)
    if e: z.append(((e[0]+e[1])/2-CXR, (e[1]-e[0])/2))
    e=main_run(2180,2490)
    if e: z.append((CXL-(e[0]+e[1])/2, (e[1]-e[0])/2))
    if z: A[i,2],A[i,3]=np.mean(z,0)/S
# above the crotch the two legs merge: thigh keeps its width, its centre follows the outer silhouette edge
hw0=np.nanmean(A[60:69,1])
for i,y in enumerate(ys):
    if y>0.62:
        r=int(max(round(R0-S*y),566)); o=[]
        for cx,a,b in ((CXF,170,660),(CXB,1450,1920)):
            e=ext(r,a,b)
            if e: o.append((e[1]-e[0])/2/S)
        outer=np.mean(o) if o else 0.2
        new=(outer-hw0,hw0)
        t=min(max((y-0.62)/0.12,0),1); t=t*t*(3-2*t)     # crossfade the two ways of reading the profile instead of switching at one row
        old=(A[i,0],A[i,1]) if not np.isnan(A[i,0]) else new
        A[i,0],A[i,1]=(1-t)*old[0]+t*new[0],(1-t)*old[1]+t*new[1]
def sm(a,k=2):
    n=np.arange(len(a)); g=~np.isnan(a); a=np.interp(n,n[g],a[g]); p=np.pad(a,(k,k),mode='edge'); return np.convolve(p,np.ones(2*k+1)/(2*k+1),mode='valid')
for j in range(4): A[:,j]=sm(A[:,j])
with open('work/profile.txt','w') as f:
    f.write('%d\n'%len(ys))
    for y,r in zip(ys,A): f.write('%.2f %.4f %.4f %.4f %.4f\n'%(y,*r))
if __name__=='__main__':
    for i in range(0,101,5): print(ys[i],'xc %.3f hw %.3f zc %.3f hd %.3f'%tuple(A[i]))
