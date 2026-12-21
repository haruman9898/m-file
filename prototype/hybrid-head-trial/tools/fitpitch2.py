import sys; sys.path.insert(0,'tools')
import numpy as np, cams
from PIL import Image
W=cams.WHITE.copy()
def dil(a,n):
    for _ in range(n):
        b=a.copy(); b[1:]|=a[:-1]; b[:-1]|=a[1:]; b[:,1:]|=a[:,:-1]; b[:,:-1]|=a[:,1:]; a=b
    return a
Wc=~dil(~dil(W,14),14)
# keep only rows above jaw region to avoid noise in metal highlights: armor part rows<1070
Image.fromarray((Wc*255).astype(np.uint8)).save('work/white_closed.png')
res=[]
for phi in range(0,45,5):
  for ry in range(920,1040,15):
    cams.CAMS['front']=(365.0,ry,0,phi); cams.CAMS['back']=(1654.5,ry,180,phi)
    sc=[]
    for v in ('front','back'):
        cams.rast(v,'work/fp'); d=cams.load_ids('work/fp'); sc.append(cams.iou(d['m']==0,v,ref=Wc))
    res.append((sum(sc),phi,ry,sc)); print(res[-1],flush=True)
print(max(res))
