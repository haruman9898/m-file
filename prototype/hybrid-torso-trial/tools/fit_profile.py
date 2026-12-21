import numpy as np, sys
from PIL import Image
S=470.; R0=701.; CXF=418.; CXB=1686.; CXR=1015.; CXL=2372.
M=np.array(Image.open('work/mask_all.png'))>0
def ext(row,a,b):
    e=np.nonzero(M[row,a:b])[0]
    return (e.min()+a,e.max()+a) if len(e) else None
ys=np.round(np.arange(0,1.0001,0.01),3)
HW=[];ZF=[];ZB=[];RAW=[]
for y in ys:
    r=int(round(R0-S*y)); r=min(max(r,232),700)
    f=ext(r,150,700); b=ext(r,1400,1960); rt=ext(r,780,1220); lf=ext(r,2180,2600)
    hw=max((f[1]-f[0])/2/S if f else 0,(b[1]-b[0])/2/S if b else 0)
    zf=[];zb=[]
    if rt: zf.append((rt[1]-CXR)/S); zb.append((rt[0]-CXR)/S)
    if lf: zf.append((CXL-lf[0])/S); zb.append((CXL-lf[1])/S)
    ZF.append(np.mean(zf) if zf else 0); ZB.append(np.mean(zb) if zb else 0); HW.append(hw)
HW=np.array(HW);ZF=np.array(ZF);ZB=np.array(ZB)
if __name__=='__main__':
    for i in range(0,101,5): print(ys[i],'HW %.3f ZF %.3f ZB %.3f'%(HW[i],ZF[i],ZB[i]))
