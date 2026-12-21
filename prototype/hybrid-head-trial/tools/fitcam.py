import numpy as np
from PIL import Image
w=np.array(Image.open('work/mask_white.png'))>0
S=846.0; CXR=1012.0
# largest component of white in right view at 1/2 res, via iterative flood with numpy
def largest(a):
    h,wd=a.shape; lab=np.zeros((h,wd),np.int32); n=0; best=(0,0)
    ys,xs=np.nonzero(a); 
    import sys; sys.setrecursionlimit(10**7)
    for y0,x0 in zip(ys,xs):
        if lab[y0,x0]: continue
        n+=1; st=[(y0,x0)]; lab[y0,x0]=n; c=0
        while st:
            y,x=st.pop(); c+=1
            for dy,dx in ((1,0),(-1,0),(0,1),(0,-1)):
                yy,xx=y+dy,x+dx
                if 0<=yy<h and 0<=xx<wd and a[yy,xx] and not lab[yy,xx]: lab[yy,xx]=n; st.append((yy,xx))
        if c>best[0]: best=(c,n)
    return lab==best[1]
def comp(a0,x0,x1):
    sub=a0[:,x0:x1+1]; sm=sub[::2,::2]
    # close small gaps by dilation first
    d=sm.copy()
    for _ in range(2):
        b=d.copy(); b[1:]|=d[:-1]; b[:-1]|=d[1:]; b[:,1:]|=d[:,:-1]; b[:,:-1]|=d[:,1:]; d=b
    l=largest(d); l&=True
    out=np.zeros_like(a0); big=np.kron(l,np.ones((2,2),bool))
    out[:big.shape[0],x0:x0+big.shape[1]]=big[:out.shape[0]]
    return out&a0|(out&True)
res={}
for nm,(a,b) in dict(front=(127,603),right=(694,1331),back=(1423,1886),left=(1976,2615)).items():
    c=comp(w,a,b); res[nm]=c
    rows=np.where(c.any(1))[0]; print(nm,'comp rows',rows.min(),rows.max(),'cols',np.where(c.any(0))[0].min(),np.where(c.any(0))[0].max())
    Image.fromarray((c*255).astype(np.uint8)).save(f'work/armor_{nm}.png')
