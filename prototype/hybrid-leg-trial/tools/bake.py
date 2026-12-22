"""Project the 4-view painting onto the C++ shape: per-triangle best view, z-buffer visibility, seam blending,
flat-colour patches for grazing/hidden triangles.  Writes work/atlas.png, work/mesh_tex.bin, output/head.glb"""
import sys, json, struct, numpy as np, os
sys.path.insert(0,'tools')
import cams
from PIL import Image, ImageFilter
S=cams.S
def read_mesh(path):
    d=open(path,'rb').read(); o=0; n=struct.unpack_from('<i',d,o)[0]; o+=4; ms=[]
    for _ in range(n):
        name=d[o:o+32].split(b'\0')[0].decode(); o+=32
        nv,nt=struct.unpack_from('<ii',d,o); o+=8
        col=struct.unpack_from('<3f',d,o); o+=12; metal,rough=struct.unpack_from('<ff',d,o); o+=8; ht=struct.unpack_from('<i',d,o)[0]; o+=4
        def arr(dt,c):
            nonlocal o
            a=np.frombuffer(d,dtype=dt,count=c,offset=o); o+=a.nbytes; return a
        pos=arr('<f4',nv*3).reshape(-1,3); nrm=arr('<f4',nv*3).reshape(-1,3); col3=arr('<f4',nv*3).reshape(-1,3); uv=arr('<f4',nv*2).reshape(-1,2); idx=arr('<i4',nt*3).reshape(-1,3)
        ms.append(dict(name=name,pos=pos.copy(),nrm=nrm.copy(),col3=col3.copy(),uv=uv.copy(),idx=idx.copy(),col=col,metal=metal,rough=rough))
    return ms
def write_mesh(path,ms,hastex):
    with open(path,'wb') as f:
        f.write(struct.pack('<i',len(ms)))
        for m in ms:
            f.write(m['name'].encode().ljust(32,b'\0')); f.write(struct.pack('<ii',len(m['pos']),len(m['idx']))); f.write(struct.pack('<3f',*m['col'])); f.write(struct.pack('<ffi',m['metal'],m['rough'],hastex))
            for k,dt in (('pos','<f4'),('nrm','<f4'),('col3','<f4'),('uv','<f4'),('idx','<i4')): f.write(np.ascontiguousarray(m[k],dtype=dt).tobytes())
def cam_vec(v):
    cx,ry,yaw,pit=cams.CAMS[v]; y=np.radians(yaw); p=np.radians(pit)
    D=np.array([np.sin(y)*np.cos(p),np.sin(p),np.cos(y)*np.cos(p)]); R=np.array([np.cos(y),0,-np.sin(y)]); U=np.cross(D,R)
    return cx,ry,R,U,D
KYV=lambda v: 1.0
def project(P,v):
    cx,ry,R,U,D=cam_vec(v); return cx+S*(P@R), ry-KYV(v)*S*(P@U), P@D
def bil(img,x,y):
    H,W=img.shape[:2]; x=np.clip(x-0.5,0,W-1.001); y=np.clip(y-0.5,0,H-1.001); x0=np.floor(x).astype(int); y0=np.floor(y).astype(int); fx=(x-x0)[:,None]; fy=(y-y0)[:,None]
    return img[y0,x0]*(1-fx)*(1-fy)+img[y0,x0+1]*fx*(1-fy)+img[y0+1,x0]*(1-fx)*fy+img[y0+1,x0+1]*fx*fy
def dil(a,n):
    for _ in range(n):
        b=a.copy(); b[1:]|=a[:-1]; b[:-1]|=a[1:]; b[:,1:]|=a[:,:-1]; b[:,:-1]|=a[:,1:]; a=b
    return a
def inpaint(img,valid,iters=40):
    img=img.copy(); valid=valid.copy()
    for _ in range(iters):
        if valid.all(): break
        acc=np.zeros_like(img); cnt=np.zeros(valid.shape,np.float32)
        for dy in (-1,0,1):
            for dx in (-1,0,1):
                if dy==0 and dx==0: continue
                sv=np.roll(np.roll(valid,dy,0),dx,1); si=np.roll(np.roll(img,dy,0),dx,1); acc+=si*sv[...,None]; cnt+=sv
        new=(~valid)&(cnt>0); img[new]=acc[new]/cnt[new][:,None]; valid=valid|new
    return img,valid
def boxblur(a,r,it=3):
    a=a.astype(np.float64)
    for _ in range(it):
        for ax in (0,1):
            c=np.cumsum(np.pad(a,[(r+1,r) if i==ax else (0,0) for i in range(a.ndim)],mode='edge'),axis=ax)
            n=a.shape[ax]; sl=lambda lo,hi:[slice(lo,hi) if i==ax else slice(None) for i in range(a.ndim)]
            a=(c[tuple(sl(2*r+1,2*r+1+n))]-c[tuple(sl(0,n))])/(2*r+1)
    return a
def deshade(img,valid,strength=0.95,target=212.,r=28):
    L=img.mean(2); m=valid.astype(np.float64)
    bl=boxblur(L*m,r)/np.maximum(boxblur(m,r),1e-3)
    w=np.clip((bl-95)/30,0,1); w=w*w*(3-2*w)
    ratio=np.clip(target/np.maximum(bl,1),0.8,1.5); g=1+strength*w*(ratio-1)
    return np.clip(img*g[...,None],0,255).astype(np.float32)
BLUR_R=4.0
ARMOR_ONLY_OWN=True
def main(DESHADE=True,SMOOTH=4,P_BLEND=6.0, GRAZE=0.26, GRAZE_DARK=0.45, out_glb='output/leg.glb'):
    cams.reload()
    ms=read_mesh('work/mesh.bin'); names=['front','right','back','left']
    nv=[len(m['pos']) for m in ms]; voff=np.cumsum([0]+nv); nt=[len(m['idx']) for m in ms]; toff=np.cumsum([0]+nt)
    PV=np.concatenate([m['pos'] for m in ms]).astype(np.float64); NV=np.concatenate([m['nrm'] for m in ms]).astype(np.float64)
    F=np.concatenate([m['idx']+voff[i] for i,m in enumerate(ms)]); T=len(F); TM=np.concatenate([np.full(nt[i],i) for i in range(len(ms))])
    fn=np.cross(PV[F[:,1]]-PV[F[:,0]],PV[F[:,2]]-PV[F[:,0]]); fn/=np.linalg.norm(fn,axis=1,keepdims=True)+1e-12
    cen=PV[F].mean(1)
    src=np.array(Image.open('input/leg_4view.png').convert('RGB')).astype(np.float32)
    valid=~dil(~cams.MASK,3)   # eroded
    src2,_=inpaint(src,valid); validf=valid
    if DESHADE: src2=deshade(src2,np.ones_like(valid)|valid)
    blur=np.array(Image.fromarray(np.clip(src2,0,255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(7))).astype(np.float32)
    # visibility buffers
    G={};B1={};B2={};Z={}
    for v in names:
        cams.rast(v,f'work/b_{v}'); d=cams.load_ids(f'work/b_{v}'); m=d['m']; g=np.where(m>=0,toff[np.maximum(m,0)]+d['t'],-1)
        G[v]=g;B1[v]=d['b1'];B2[v]=d['b2'];Z[v]=d['z']
    cnt={v:np.bincount(G[v][G[v]>=0],minlength=T) for v in names}
    Dv={v:cam_vec(v)[4] for v in names}
    fns=NV[F].mean(1); fns/=np.linalg.norm(fns,axis=1,keepdims=True)+1e-12
    score=np.stack([fns@Dv[v] for v in names],1)
    for _ in range(SMOOTH):   # vertex-averaged scores -> fewer view flips between neighbouring triangles
        vs=np.zeros((len(PV),4)); vc=np.zeros(len(PV))
        for k in range(3): np.add.at(vs,F[:,k],score); np.add.at(vc,F[:,k],1)
        vs/=np.maximum(vc,1)[:,None]; score=0.5*score+0.5*vs[F].mean(1)
    allowed=np.stack([cnt[v]>=1 for v in names],1)
    sc=np.where(allowed,score,-9); sel=sc.argmax(1); best=sc.max(1)
    thr=np.where(TM==0,GRAZE,GRAZE_DARK); flat=best<thr
    capdown=(fn[:,1]<-0.7)&(cen[:,1]<0.006)
    flat|=capdown
    cab=(TM>=2)&(best>-1)&(best<0.5)&~capdown     # v5: pipes/cables take the blurred painting (smooth, no stretched streaks)
    flat|=cab
    fingT=np.concatenate([m['col3'][m['idx']].mean((1,2)) for m in ms]); gm_f=fingT.copy(); fingT=np.zeros_like(fingT,bool)   # (no finger rule for the legs)
    flat|=fingT
    darkT=np.concatenate([m['col3'][m['idx']].mean((1,2)) for m in ms])<0.5   # tinted-dark primitives (thruster bores) -> flat dark patch
    flat|=darkT
    gm=np.concatenate([m['col3'][m['idx']].mean((1,2)) for m in ms]); greyT=(gm>0.6)&(gm<0.8); darkG=(gm>0.6)&(gm<0.675)   # v11: banded two-tone grey metal barrels (single grey scored lower)
    flat|=greyT
    blurflat=flat&(best>0.02)&~capdown&~darkT&~fingT&~greyT
    print('blur-sampled grazing tris',int(blurflat.sum()))
    # inner faces of the legs are hidden in every drawing: give them the outer-side painting of the same view (the legs are near-symmetric front to back)
    inner=(fns[:,0]*np.sign(cen[:,0])<-0.45)&(cen[:,1]<0.70)&(np.abs(cen[:,0])>0.03)
    soft=inner.astype(np.float64)
    for _ in range(4):   # average with neighbours, then re-threshold: straight boundary instead of a sawtooth
        vs=np.zeros(len(PV)); vc=np.zeros(len(PV))
        for k in range(3): np.add.at(vs,F[:,k],soft); np.add.at(vc,F[:,k],1)
        soft=(vs/np.maximum(vc,1))[F].mean(1)
    inner=(soft>0.5)&(cen[:,1]<0.70)&(np.abs(cen[:,0])>0.03)
    sel=np.where(inner,np.where(cen[:,0]>0,1,3),sel); flat=flat&~inner; blurflat=blurflat&~inner
    print('inner-face triangles mirrored',int(inner.sum()))
    print('triangles',T,'flat',int(flat.sum()),'per view',[int(((sel==i)&~flat).sum()) for i in range(4)])
    X0,X1,Y0,Y1=170,2495,545,1440; Wt=X1-X0; Hc=Y1-Y0; STRIP=96; Ht=2*Hc+STRIP
    atlas=np.zeros((Ht,Wt,3),np.float32); atlas[:Hc]=src2[Y0:Y1,X0:X1]
    # v3: second copy of the painting, blurred; grazing triangles that are still visible from their best view sample this (smooth, not flat patches)
    blr=np.array(Image.fromarray(np.clip(src2[Y0:Y1,X0:X1],0,255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(BLUR_R))).astype(np.float32); atlas[Hc:2*Hc]=blr
    # blend pass
    nblend=0
    for i,v in enumerate(names):
        g=G[v]; ys,xs=np.nonzero(g>=0)
        gi=g[ys,xs]; use=(sel[gi]==i)&(~flat[gi]); ys=ys[use]; xs=xs[use]; gi=gi[use]
        b1=B1[v][ys,xs][:,None].astype(np.float64); b2=B2[v][ys,xs][:,None].astype(np.float64); b0=1-b1-b2
        f=F[gi]; Pp=b0*PV[f[:,0]]+b1*PV[f[:,1]]+b2*PV[f[:,2]]; Nn=b0*NV[f[:,0]]+b1*NV[f[:,1]]+b2*NV[f[:,2]]; Nn/=np.linalg.norm(Nn,axis=1,keepdims=True)+1e-12
        tm0=TM[gi]
        acc=np.zeros((len(gi),3)); ws=np.zeros(len(gi))
        for u in names:
            c,r,dp=project(Pp,u); ci=np.clip(c.astype(int),0,2687); ri=np.clip(r.astype(int),0,1511)
            vis=dp>=Z[u][ri,ci]-0.012
            w=np.maximum(0,Nn@Dv[u])**P_BLEND*vis*validf[ri,ci]
            if u==v: w=w*3.0
            elif ARMOR_ONLY_OWN: w=w*np.where(tm0==0,0.15,1.0)   # v12: armour takes (almost) only its own view -> no ghosting
            col=bil(src2,c,r); acc+=col*w[:,None]; ws+=w
        ok=ws>1e-6; newc=np.where(ok[:,None],acc/np.maximum(ws,1e-9)[:,None],src2[ys,xs])
        tm=TM[gi]; k2=(tm==2)[:,None]; k3=(tm==3)[:,None]   # cables: charcoal material colour + thin painted dirt
        newc=np.where(k2,0.60*newc+0.40*np.array([38.,38,42]),newc); newc=np.where(k3,0.5*newc+0.5*np.array([122.,31,31]),newc)
        k12=((tm==1)|(tm==2))[:,None]; newc=np.where(k12,255.0*(np.clip(newc,0,255)/255.0)**0.72,newc)   # lift the dark metal so ring bands / highlights read
        if v=='back': newc=np.where((TM[gi]==0)[:,None],np.minimum(newc*1.24,250.0),newc)   # the back is unlit in viewers: lift its white armour
        atlas[ys-Y0,xs-X0]=newc; nblend+=len(ys)
    print('blended px',nblend)
    # uv
    uvT=np.zeros((T,3,2)); 
    for i,v in enumerate(names):
        m=(sel==i)&~flat
        if not m.any(): continue
        c,r,_=project(PV,v); 
        uvT[m]=np.stack([(c[F[m]]-X0)/Wt,(r[F[m]]-Y0)/Ht],-1)
    for i,v in enumerate(names):
        m=blurflat&(sel==i)
        if not m.any(): continue
        c,r,_=project(PV,v); uvT[m]=np.stack([(c[F[m]]-X0)/Wt,(r[F[m]]-Y0+Hc)/Ht],-1)
    flat=flat&~blurflat
    # flat patches
    fi=np.nonzero(flat)[0]; per=Wt//3
    FC=np.zeros((T,3))
    for t in fi:
        w=np.maximum(0,score[t])**2+1e-3; accc=np.zeros(3); ww=0
        for i,v in enumerate(names):
            c,r,_=project(cen[t:t+1],v); ci=int(np.clip(c[0],0,2687)); ri=int(np.clip(r[0],0,1511))
            if not cams.MASK[ri,ci]: continue
            accc+=blur[ri,ci]*w[i]; ww+=w[i]
        col=accc/ww if ww>0 else np.array([60.,60,60])
        if TM[t]!=0: col=np.minimum(col*0.6,72.)
        FC[t]=col
    fm=np.zeros(T,bool); fm[fi]=True
    for _ in range(3):
        vs=np.zeros((len(PV),3)); vc=np.zeros(len(PV))
        for k in range(3): np.add.at(vs,F[fm,k],FC[fm]); np.add.at(vc,F[fm,k],1)
        vs/=np.maximum(vc,1)[:,None]; FC[fm]=vs[F[fm]].mean(1)
    for k,t in enumerate(fi):
        col=FC[t]
        if capdown[t] or darkT[t]: col=np.array([34.,34,37])
        if fingT[t]: col=np.array([96.,96,102]) if gm_f[t]>0.565 else np.array([52.,52,58])
        if greyT[t]: col=np.array([60.,60,66]) if darkG[t] else np.array([132.,132,138])
        px=(k%per)*3; py=2*Hc+(k//per)*3
        assert py+3<=Ht,'strip too small'
        atlas[py:py+3,px:px+3]=col
        uvT[t,:,0]=(px+1.5)/Wt; uvT[t,:,1]=(py+1.5)/Ht
    A8=np.clip(atlas+0.5,0,255).astype(np.uint8); Image.fromarray(A8).save('work/atlas.png'); A8.tofile('work/atlas.rgb')
    # unindexed + dedupe
    key=np.concatenate([F.reshape(-1,1),np.round(uvT.reshape(-1,2)*20000).astype(np.int64)],1)
    # vertices unique by (gvert,u,v)
    _,first,inv=np.unique(key,axis=0,return_index=True,return_inverse=True); inv=inv.reshape(-1)
    newV=key[first]; gv=newV[:,0]; uvn=newV[:,1:]/20000.0
    idxn=inv.reshape(-1,3)
    out=[]
    for mi,m in enumerate(ms):
        tmask=TM==mi; ii=idxn[tmask]; used=np.unique(ii); remap=-np.ones(len(newV),int); remap[used]=np.arange(len(used))
        mm=dict(m); mm['pos']=PV[gv[used]].astype(np.float32); mm['nrm']=NV[gv[used]].astype(np.float32); mm['col3']=np.ones((len(used),3),np.float32); mm['uv']=uvn[used].astype(np.float32); mm['idx']=remap[ii].astype(np.int32); out.append(mm)
    write_mesh('work/mesh_tex.bin',out,1)
    write_glb(out_glb,out,A8)
    print('verts',[len(m['pos']) for m in out],'tris',[len(m['idx']) for m in out],'total',sum(len(m['idx']) for m in out))
def write_glb(path,ms,A8):
    import io
    png=io.BytesIO(); Image.fromarray(A8).save(png,'PNG',optimize=True); pngb=png.getvalue()
    bin_=bytearray(); bvs=[];acs=[];meshes=[];nodes=[];mats=[]
    def pad():
        while len(bin_)%4: bin_.append(0)
    def addbv(b,target=None):
        pad(); off=len(bin_); bin_.extend(b); d={'buffer':0,'byteOffset':off,'byteLength':len(b)}
        if target: d['target']=target
        bvs.append(d); return len(bvs)-1
    def addac(bv,ct,count,typ,mn=None,mx=None):
        d={'bufferView':bv,'componentType':ct,'count':int(count),'type':typ}
        if mn is not None: d['min']=mn;d['max']=mx
        acs.append(d); return len(acs)-1
    img_bv=addbv(pngb)
    rough={'armor':(0.1,0.6),'mechanism':(0.4,0.5),'cables_black':(0.4,0.5),'cables_red':(0.3,0.55)}
    for i,m in enumerate(ms):
        p=m['pos']; a0=addac(addbv(p.tobytes(),34962),5126,len(p),'VEC3',p.min(0).tolist(),p.max(0).tolist())
        a1=addac(addbv(m['nrm'].tobytes(),34962),5126,len(p),'VEC3'); a2=addac(addbv(m['uv'].astype('<f4').tobytes(),34962),5126,len(p),'VEC2')
        a3=addac(addbv(m['idx'].astype('<u4').tobytes(),34963),5125,m['idx'].size,'SCALAR')
        meshes.append({'name':m['name'],'primitives':[{'attributes':{'POSITION':a0,'NORMAL':a1,'TEXCOORD_0':a2},'indices':a3,'material':i,'mode':4}]})
        nodes.append({'name':m['name'],'mesh':i}); me,ro=rough[m['name']]
        mats.append({'name':m['name']+'_mat','emissiveTexture':{'index':0},'emissiveFactor':[0.40,0.40,0.40],'pbrMetallicRoughness':{'baseColorTexture':{'index':0},'baseColorFactor':[0.64,0.64,0.64,1],'metallicFactor':me*0.6,'roughnessFactor':ro}})
    pad()
    js={'asset':{'version':'2.0','generator':'hybrid-leg-trial (C++ shape + projected 4-view texture)'},'scene':0,'scenes':[{'nodes':list(range(len(ms)))}],'nodes':nodes,'meshes':meshes,'materials':mats,
        'textures':[{'source':0,'sampler':0}],'samplers':[{'magFilter':9729,'minFilter':9729,'wrapS':33071,'wrapT':33071}],'images':[{'bufferView':img_bv,'mimeType':'image/png'}],
        'buffers':[{'byteLength':len(bin_)}],'bufferViews':bvs,'accessors':acs}
    j=json.dumps(js,separators=(',',':')).encode(); j+=b' '*((4-len(j)%4)%4)
    total=12+8+len(j)+8+len(bin_)
    with open(path,'wb') as f:
        f.write(struct.pack('<III',0x46546C67,2,total)); f.write(struct.pack('<II',len(j),0x4E4F534A)); f.write(j); f.write(struct.pack('<II',len(bin_),0x004E4942)); f.write(bytes(bin_))
if __name__=='__main__':
    main()
