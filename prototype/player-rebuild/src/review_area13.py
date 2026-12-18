import numpy as np, sys
sys.argv=['x']
exec(open('/home/user/m-file/prototype/player-rebuild/src/review_measure.py').read().split("res={}")[0])
for v in ['front','back','right','left']:
    ref=load(B+f'input/{v}.png'); rg=lum(ref)
    for th in (0.58,0.8,0.9):
        m=ero(dil(rg<th,3),3)
        ys,xs=np.where(m)
        print(v,th,'area',m.sum(),'bbox',xs.min(),xs.max(),ys.min(),ys.max())
    # corner bg
    print(' bg corner lum',rg[:50,:50].mean(),'row2150 mean',rg[2150:2200].mean())
    w=np.asarray(Image.open(B+f'renders/v2/_raw/{v}_mat_raw.png').convert('RGBA'))[...,3]>128
    ys,xs=np.where(w); print(' R13 area',w.sum(),'bbox',xs.min(),xs.max(),ys.min(),ys.max())
