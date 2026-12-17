import numpy as np, json, os
from PIL import Image
B='/home/user/m-file/prototype/player-rebuild/'
def lum(a): return 0.2126*a[...,0]+0.7152*a[...,1]+0.0722*a[...,2]
def load(p): return np.asarray(Image.open(p).convert('RGB')).astype(float)/255
def dil(m,n):
    for _ in range(n):
        p=np.pad(m,1); m=p[:-2,1:-1]|p[2:,1:-1]|p[1:-1,:-2]|p[1:-1,2:]|m
    return m
def ero(m,n): return ~dil(~m,n)
def blur(g):
    p=np.pad(g,1,mode='edge'); return (p[:-2,:-2]+2*p[:-2,1:-1]+p[:-2,2:]+2*p[1:-1,:-2]+4*p[1:-1,1:-1]+2*p[1:-1,2:]+p[2:,:-2]+2*p[2:,1:-1]+p[2:,2:])/16
def sobel(g):
    p=np.pad(g,1,mode='edge')
    gx=(p[:-2,2:]+2*p[1:-1,2:]+p[2:,2:])-(p[:-2,:-2]+2*p[1:-1,:-2]+p[2:,:-2])
    gy=(p[2:,:-2]+2*p[2:,1:-1]+p[2:,2:])-(p[:-2,:-2]+2*p[:-2,1:-1]+p[:-2,2:])
    return np.hypot(gx,gy)/4
REG={'front':{'head':(440,680,255,470),'chest':(350,770,470,960),'arms':((20,350,480,1280),(770,1100,480,1280)),'pelvis_thigh':(240,880,960,1500),'shin':(240,880,1500,1990),'feet':(200,920,1990,2115)},
'back':{'head':(440,680,255,470),'backpack':(350,770,400,900),'arms':((20,350,480,1280),(770,1100,480,1280)),'pelvis_thigh':(240,880,960,1500),'shin':(240,880,1500,1990),'feet':(200,920,1990,2115)},
'right':{'head':(440,720,236,470),'backpack':(235,395,370,900),'torso':(395,800,470,960),'legs':(380,770,960,1990),'feet':(380,780,1990,2115)},
'left':{'head':(400,680,236,470),'backpack':(725,885,370,900),'torso':(320,725,470,960),'legs':(350,740,960,1990),'feet':(340,740,1990,2115)}}
def boxmask(shape,boxes):
    if isinstance(boxes[0],int): boxes=(boxes,)
    m=np.zeros(shape,bool)
    for x0,x1,y0,y1 in boxes: m[y0:y1,x0:x1]=True
    return m
def localstd(g,m,s=32):
    H,W=g.shape; v=[]
    for y in range(0,H-s,s):
        for x in range(0,W-s,s):
            mm=m[y:y+s,x:x+s]
            if mm.mean()>0.95: v.append(g[y:y+s,x:x+s].std())
    return float(np.mean(v)) if v else None
res={}
for v,regs in REG.items():
    ref=load(B+f'input/{v}.png'); rg=lum(ref); rm=ero(dil(rg<0.58,3),3)
    raw=B+f'renders/_raw/{v}_mat_raw.png'
    wm=np.asarray(Image.open(raw).convert('RGBA'))[...,3]>128
    W=load(B+f'renders/{v}_white.png'); C=load(B+f'renders/{v}_clay.png'); D=load(B+f'renders/{v}_dusk.png')
    res[v]={}
    for r,b in regs.items():
        bm=boxmask(rg.shape,b); a=rm&bm; c=wm&bm
        # 内部のみ(輪郭の影響を除く)
        ai=ero(a,6)&bm; ci=ero(c,6)&bm
        out={}
        out['mask_px']=[int(a.sum()),int(c.sum())]
        for th in (0.30,):
            out['dark']=[float((rg[a]<th).mean()),float((lum(W)[c]<th).mean()),float((lum(D)[c]<th).mean())]
        # 形のみ: 各画素を部位内平均輝度で正規化し、平均の0.6倍未満の割合(明度に依らない)
        def rel(g,m): 
            mu=g[m].mean(); return float((g[m]<0.6*mu).mean())
        out['rel_dark']=[rel(rg,ai),rel(lum(W),ci)]
        es=sobel(blur(rg)); ec=sobel(blur(lum(C)))
        # clay: 輪郭を除いて内部のみ。しきい値は両者0.05固定
        out['edge']=[float((es[ai]>0.05).mean()),float((ec[ci]>0.05).mean())]
        out['edge_w']=[float((es[ai]>0.05).mean()),float((sobel(blur(lum(W)))[ci]>0.05).mean())]
        out['lstd']=[localstd(rg,ai),localstd(lum(W),ci),localstd(lum(C),ci)]
        res[v][r]=out
json.dump(res,open(B+'output/review_measure_round'+os.environ.get('RND','1')+'_kenbi.json','w'),indent=1)
print('view part dark(ref,white,dusk) ratio | reldark(ref,new) ratio | edge(ref,clay) ratio | lstd(ref,white,clay) ratio_w')
for v,d in res.items():
    for r,o in d.items():
        k=o['dark'];rd=o['rel_dark'];e=o['edge'];l=o['lstd']
        print(v,r,[round(x,2) for x in k],round(k[1]/k[0],2),'|',[round(x,3) for x in rd],round(rd[1]/max(rd[0],1e-6),2),'|',[round(x,3) for x in e],round(e[1]/max(e[0],1e-6),2),'|',[round(x,3) for x in l],round(l[1]/l[0],2))
