import sys; sys.path.insert(0,'tools')
import numpy as np, cams
from PIL import Image
views=sys.argv[1:] or ['front','right','back','left']
ref=np.array(Image.open('../cpp-head-trial/input/head_4view.png').convert('RGB'))
tiles=[]
for v in views:
    cams.rast(v,f'work/v_{v}',ss=1); d=cams.load_ids(f'work/v_{v}'); sil=d['m']>=0
    a,b=cams.COLS[v]; r0,r1=320,1210
    diff=np.zeros(ref.shape,np.uint8)+255
    M=cams.MASK
    diff[M&sil]=(200,200,200); diff[sil&~M]=(230,60,60); diff[M&~sil]=(60,60,230)
    rg=cams.load_rgba(f'work/v_{v}'); bg=np.full(ref.shape,(154,151,148),np.uint8); al=rg[...,3:]/255.
    comp=(rg[...,:3]*al+bg*(1-al)).astype(np.uint8)
    t=np.concatenate([ref[r0:r1,a:b],comp[r0:r1,a:b],diff[r0:r1,a:b]],1); tiles.append(t)
W=max(t.shape[1] for t in tiles); tiles=[np.pad(t,((0,0),(0,W-t.shape[1]),(0,0)),constant_values=255) for t in tiles]
Image.fromarray(np.concatenate(tiles,0)).save('work/viz.png')
