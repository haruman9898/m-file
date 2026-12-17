from PIL import Image
import numpy as np, json
out={}
for n in ['front','right','back','left']:
    a=np.asarray(Image.open(f'input/{n}.png').convert('RGB')).astype(float)/255
    L=a.mean(2)
    m=L<0.40
    ys,xs=np.where(m)
    out[n]=dict(x0=int(xs.min()),x1=int(xs.max()),y0=int(ys.min()),y1=int(ys.max()))
    print(n,out[n], 'bg',L[50,50],L[2000,100])
    np.save(f'/tmp/claude-0/s/581856396414/scratchpad/mask_{n}.npy',m)
json.dump(out,open('src/ref_bbox.json','w'))
# width profile at heights
m=np.load('/tmp/claude-0/s/581856396414/scratchpad/mask_front.npy')
for y in range(280,2240,60):
    xs=np.where(m[y])[0]
    # runs
    runs=[];s=None
    for x in range(1120):
        if m[y,x] and s is None:s=x
        if not m[y,x] and s is not None:
            if x-s>6:runs.append((s,x))
            s=None
    print(y,runs)
