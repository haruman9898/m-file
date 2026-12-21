import numpy as np
from PIL import Image
im=np.array(Image.open('../cpp-head-trial/input/head_4view.png').convert('RGB')).astype(np.float32)
H,W,_=im.shape
bg=np.median(im[:60].reshape(-1,3),0); print('bg',bg,im.shape)
# local bg: large-scale: use median of border rows per column? use simple distance
d=np.abs(im-bg).max(2)
# heavy smooth bg: bg gradient
from PIL import ImageFilter
m=(d>22)
# remove specks: morphological via numpy
def dil(a,n):
    for _ in range(n):
        b=a.copy(); b[1:]|=a[:-1]; b[:-1]|=a[1:]; b[:,1:]|=a[:,:-1]; b[:,:-1]|=a[:,1:]; a=b
    return a
def ero(a,n): return ~dil(~a,n)
m=ero(dil(m,3),3)
Image.fromarray((m*255).astype(np.uint8)).save('work/mask_all.png')
# connected col ranges
cols=np.where(m.any(0))[0]; 
segs=[];s=cols[0];p=cols[0]
for c in cols[1:]:
    if c-p>40: segs.append((s,p)); s=c
    p=c
segs.append((s,p))
for a,b in segs:
    rows=np.where(m[:,a:b+1].any(1))[0]; print('seg',a,b,'rows',rows.min(),rows.max())
