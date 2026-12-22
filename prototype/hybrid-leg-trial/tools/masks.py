import numpy as np
from PIL import Image
from scipy import ndimage as ndi
im=np.array(Image.open('input/leg_4view.png').convert('RGB')).astype(np.float32)
bg=np.median(im[:60].reshape(-1,3),0)
d=np.abs(im-bg).max(2)
m=(d>22)|((im.mean(2)-bg.mean())>16)
m=ndi.binary_opening(m,iterations=2)
m=ndi.binary_closing(m,iterations=7)
m=ndi.binary_fill_holes(m)
lab,n=ndi.label(m); sz=ndi.sum(m,lab,range(1,n+1)); keep=[i+1 for i,s in enumerate(sz) if s>8000]
m=np.isin(lab,keep)
# front / back views: below the crotch each leg is solid, but pale armour close to the grey was missed -> fill each leg row between its outer edges
for a,c,b in ((170,416,660),(1450,1688,1920)):
    for r in range(840,1335):
        for lo,hi in ((a,c),(c,b)):
            e=np.nonzero(m[r,lo:hi])[0]
            if len(e): m[r,lo+e.min():lo+e.max()+1]=True
Image.fromarray((m*255).astype(np.uint8)).save('work/mask_all.png')
for i in keep:
    ys,xs=np.nonzero(lab==i); print('comp',xs.min(),xs.max(),ys.min(),ys.max())
