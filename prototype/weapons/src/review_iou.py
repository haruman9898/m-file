import numpy as np, json
from PIL import Image
def crop(x):
    ys,xs=np.where(x); return x[ys.min():ys.max()+1,xs.min():xs.max()+1]
def iou(A,B,mode):
    H=max(A.shape[0],B.shape[0]);W=max(A.shape[1],B.shape[1])
    def put(x):
        C=np.zeros((H,W),bool); h,w=x.shape
        if mode=='center': y0=(H-h)//2;x0=(W-w)//2
        elif mode=='topleft': y0=0;x0=0
        elif mode=='botright': y0=H-h;x0=W-w
        C[y0:y0+h,x0:x0+w]=x; return C
    a,b=put(A),put(B); return float((a&b).sum()/(a|b).sum()), float(b.sum()/a.sum())
out={}
for g in ('assault','sniper'):
    out[g]={}
    for v,rv in (('side','right'),('top','top'),('front','front')):
        m=np.asarray(Image.open(f'input/{g}_{v}_mask.png').convert('L'))>0
        im=np.asarray(Image.open(f'renders/{g}_{rv}_mask.png').convert('RGB')).astype(int)
        r=~((im[...,1]<70)&(im[...,0]>140)&(im[...,2]>140))
        if v=='side': r=r[:,::-1]
        A,B=crop(m),crop(r)
        # also erode-free check: shape-size diffs
        res={md:iou(A,B,md) for md in ('center','topleft','botright')}
        out[g][v]={'center':round(res['center'][0],3),'topleft':round(res['topleft'][0],3),'botright':round(res['botright'][0],3),'area':round(res['center'][1],3),'A':A.shape[::-1],'B':B.shape[::-1]}
        # also IoU after 4px dilation tolerance (boundary-tolerant)
print(json.dumps(out,default=lambda o:list(map(int,o))))
json.dump(out,open('output/review_iou_round1.json','w'),default=lambda o:list(map(int,o)),indent=1)
