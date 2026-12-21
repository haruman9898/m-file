import numpy as np
from PIL import Image
S=1157.; R0=1425.; CXF=401.; CXB=1680.; CXR=1010.; CXL=2334.
M=np.array(Image.open('work/mask_all.png'))>0
def ext(row,a,b):
    e=np.nonzero(M[row,a:b])[0]
    return (e.min()+a,e.max()+a) if len(e) else None
ys=np.round(np.arange(0,1.0001,0.01),3); out=[]
for y in ys:
    r=int(min(max(round(R0-S*y),270),1424)); f=ext(r,200,560); b=ext(r,1500,1850); rt=ext(r,820,1280); lf=ext(r,2100,2520)
    xc=[];hw=[]; zc=[];hd=[]
    if f: xc.append((f[0]+f[1])/2-CXF); hw.append((f[1]-f[0])/2)
    if b: xc.append(-((b[0]+b[1])/2-CXB)); hw.append((b[1]-b[0])/2)
    if rt: zc.append((rt[0]+rt[1])/2-CXR); hd.append((rt[1]-rt[0])/2)
    if lf: zc.append(-((lf[0]+lf[1])/2-CXL)); hd.append((lf[1]-lf[0])/2)
    out.append((np.mean(xc)/S if xc else 0,np.mean(hw)/S if hw else 0.02,np.mean(zc)/S if zc else 0,np.mean(hd)/S if hd else 0.02))
A=np.array(out)
def sm(a,k=2):
    p=np.pad(a,(k,k),mode='edge'); return np.convolve(p,np.ones(2*k+1)/(2*k+1),mode='valid')
for j in range(4): A[:,j]=sm(A[:,j],2)
with open('work/profile.txt','w') as f:
    f.write('%d\n'%len(ys))
    for y,r in zip(ys,A): f.write('%.3f %.4f %.4f %.4f %.4f\n'%(y,*r))
if __name__=='__main__':
    for i in range(0,101,5): print(ys[i],'xc %.3f hw %.3f zc %.3f hd %.3f'%tuple(A[i]))
