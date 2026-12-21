import sys, numpy as np
from PIL import Image
sys.path.insert(0, __file__.rsplit('/',1)[0])
from glbio import load_glb
PPU = 770.0   # display px per unit height (matches reference sheet scale)
TW, TH = 800, 830
VIEWS = {  # name: (right vector, near vector, anchor x)
 'front': (np.array([1,0,0.]), np.array([0,0,1.]), 400),
 'right': (np.array([0,0,1.]), np.array([-1,0,0.]), 600),
 'back':  (np.array([-1,0,0.]), np.array([0,0,-1.]), 400),
 'left':  (np.array([0,0,-1.]), np.array([1,0,0.]), 200),
}
def srgb(c): return np.where(c<=0.0031308, 12.92*c, 1.055*np.power(np.maximum(c,1e-9),1/2.4)-0.055)
def render_view(meshes, view, bg, ss=2):
    right, near, ax = VIEWS[view]; up = np.array([0,1,0.])
    W, H = TW*ss, TH*ss; s = PPU*ss
    zb = np.full((H,W), -1e9, np.float32); img = np.zeros((H,W,3), np.float32); cov = np.zeros((H,W), bool)
    L1 = np.array([-0.45,0.65,0.62]); L1/=np.linalg.norm(L1); L2 = np.array([0.6,0.1,0.5]); L2/=np.linalg.norm(L2)
    Hh = (L1+np.array([0,0,1.])); Hh/=np.linalg.norm(Hh)
    for m in meshes:
        P = m['pos'].astype(np.float64); N = m['nrm'].astype(np.float64)
        sx = (ax + P@right*PPU)*ss; sy = (595 - P[:,1]*PPU)*ss; sz = P@near
        nv = np.stack([N@right, N@up, N@near],1)
        base = m['base']*m['col'];  # per-vertex linear colour
        for tri in m['idx']:
            a,b,c = tri
            x0=min(sx[a],sx[b],sx[c]); x1=max(sx[a],sx[b],sx[c]); y0=min(sy[a],sy[b],sy[c]); y1=max(sy[a],sy[b],sy[c])
            ix0=max(0,int(np.floor(x0))); ix1=min(W-1,int(np.ceil(x1))); iy0=max(0,int(np.floor(y0))); iy1=min(H-1,int(np.ceil(y1)))
            if ix1<ix0 or iy1<iy0: continue
            den=(sy[b]-sy[c])*(sx[a]-sx[c])+(sx[c]-sx[b])*(sy[a]-sy[c])
            if abs(den)<1e-9: continue
            xs=np.arange(ix0,ix1+1)+0.5; ys=np.arange(iy0,iy1+1)+0.5; X,Y=np.meshgrid(xs,ys)
            w0=((sy[b]-sy[c])*(X-sx[c])+(sx[c]-sx[b])*(Y-sy[c]))/den
            w1=((sy[c]-sy[a])*(X-sx[c])+(sx[a]-sx[c])*(Y-sy[c]))/den
            w2=1-w0-w1
            msk=(w0>=-1e-6)&(w1>=-1e-6)&(w2>=-1e-6)
            if not msk.any(): continue
            Z=w0*sz[a]+w1*sz[b]+w2*sz[c]
            sub=zb[iy0:iy1+1,ix0:ix1+1]; vis=msk&(Z>sub)
            if not vis.any(): continue
            n=(w0[...,None]*nv[a]+w1[...,None]*nv[b]+w2[...,None]*nv[c]); n/= (np.linalg.norm(n,axis=2,keepdims=True)+1e-9)
            col=w0[...,None]*base[a]+w1[...,None]*base[b]+w2[...,None]*base[c]
            d1=np.clip(n@L1,0,1); d2=np.clip(n@L2,0,1); sp=np.clip(n@Hh,0,1)**(8+40*(1-m['rough']))
            lit=0.20+0.85*d1[...,None]+0.15*d2[...,None]
            spec=(0.10+0.25*m['metal'])*sp[...,None]
            out=col*lit*(1-0.35*m['metal'])+spec*(0.4+0.6*(m['metal']>0.2))
            sub[vis]=Z[vis]; im=img[iy0:iy1+1,ix0:ix1+1]; im[vis]=out[vis]; cov[iy0:iy1+1,ix0:ix1+1]|=vis
    rgb=np.clip(srgb(np.clip(img,0,1)),0,1)*cov[...,None]
    rgb=rgb.reshape(TH,ss,TW,ss,3).mean((1,3)); a=cov.reshape(TH,ss,TW,ss).mean((1,3))
    return rgb,a
if __name__=='__main__':
    glb, prefix = sys.argv[1], sys.argv[2]
    js, meshes = load_glb(glb)
    names=['front','right','back','left']
    res=[render_view(meshes,v,None) for v in names]
    for bgname,bg in (('white',(255,255,255)),('gray',(154,151,148))):
        sheet=Image.new('RGB',(TW*4,TH),bg)
        for i,(rgb,a) in enumerate(res):
            out=rgb+(1-a[...,None])*(np.array(bg)/255.)
            t=Image.fromarray((np.clip(out,0,1)*255+0.5).astype(np.uint8)); sheet.paste(t,(i*TW,0)); t.save(f'{prefix}_{bgname}_{names[i]}.png')
        sheet.save(f'{prefix}_{bgname}.png')
