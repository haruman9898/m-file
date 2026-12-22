"""Per-texel bake: every triangle gets its own atlas chart and every texel blends the four drawings by its own normal and
visibility.  No per-triangle view switching, so no sawtooth seams.  Writes output/leg.glb"""
import sys, os, numpy as np
sys.path.insert(0,'tools')
import cams, bake
from PIL import Image, ImageFilter
ATLAS=4096; BODY=bool(os.environ.get('BODY')); MAXEDGE=0.06; PW=4.0
def subdivide(m):
    # split every triangle whose longest edge exceeds MAXEDGE (midpoint 4-split) so each chart has enough texels for its area
    P=m['pos'].astype(np.float64); N=m['nrm'].astype(np.float64); C=m['col3'].astype(np.float64)
    tris=np.stack([np.concatenate([P[m['idx']],N[m['idx']],C[m['idx']]],2)[:,k] for k in range(3)],1)   # (T,3,9)
    done=[]
    while len(tris):
        e=np.linalg.norm(tris[:,[1,2,0],:3]-tris[:,:,:3],axis=2).max(1); big=e>MAXEDGE
        done.append(tris[~big]); t=tris[big]
        if not len(t): break
        a,b,c=t[:,0],t[:,1],t[:,2]; ab,bc,ca=(a+b)/2,(b+c)/2,(c+a)/2
        tris=np.concatenate([np.stack(x,1) for x in ((a,ab,ca),(ab,b,bc),(ca,bc,c),(ab,bc,ca))])
    t=np.concatenate(done).reshape(-1,9)
    return dict(name=m['name'],pos=t[:,:3],nrm=t[:,3:6],col3=t[:,6:9],idx=np.arange(len(t)).reshape(-1,3))
def main(out='output/leg.glb'):
    ms=[subdivide(m) for m in bake.read_mesh('work/mesh.bin')]; names=['front','right','back','left']
    nv=[len(m['pos']) for m in ms]; voff=np.cumsum([0]+nv)
    PV=np.concatenate([m['pos'] for m in ms]).astype(np.float64); NV=np.concatenate([m['nrm'] for m in ms]).astype(np.float64)
    CV=np.concatenate([m['col3'] for m in ms]).mean(1)
    F=np.concatenate([m['idx']+voff[i] for i,m in enumerate(ms)]); T=len(F); TM=np.concatenate([np.full(len(m['idx']),i) for i,m in enumerate(ms)])
    src=np.array(Image.open('input/leg_4view.png').convert('RGB')).astype(np.float32)
    valid=~bake.dil(~cams.MASK,2)
    src2,_=bake.inpaint(src,valid); src2=bake.deshade(src2,np.ones_like(valid))
    blur=np.array(Image.fromarray(np.clip(src2,0,255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5))).astype(np.float32)
    Z={}
    for v in names:
        cams.rast(v,f'work/b_{v}'); Z[v]=cams.load_ids(f'work/b_{v}')['z']
    D={v:bake.cam_vec(v)[4] for v in names}
    # chart layout: two triangles per square cell
    cols=int(np.ceil(np.sqrt((T+1)//2))); C=ATLAS//cols; pad=3.2
    yy,xx=np.mgrid[0:C,0:C]; px=xx+0.5; py=yy+0.5
    charts=[]
    for half in (0,1):
        if half==0: c=np.array([[pad,pad],[C-pad*2.4,pad],[pad,C-pad*2.4]]); sel=(px+py)<=C
        else:       c=np.array([[C-pad,C-pad],[pad*2.4,C-pad],[C-pad,pad*2.4]]); sel=(px+py)>C
        a,b,d=c; M=np.array([b-a,d-a]).T; inv=np.linalg.inv(M)
        q=inv@np.stack([px[sel]-a[0],py[sel]-a[1]])
        b1=np.clip(q[0],0,1); b2=np.clip(q[1],0,1); s=np.maximum(b1+b2,1); b1/=s; b2/=s
        charts.append((c,np.nonzero(sel),np.stack([1-b1-b2,b1,b2],1)))
    atlas=np.zeros((ATLAS,ATLAS,3),np.uint8); UV=np.zeros((T,3,2))
    pf=np.loadtxt('work/profile.txt',skiprows=1)   # y xc hw zc hd
    cell=np.arange(T)//2; ox=(cell%cols)*C; oy=(cell//cols)*C
    for half in (0,1):
        c,(ty,tx),bary=charts[half]; tris=np.arange(half,T,2)
        UV[tris]=(c[None]+np.stack([ox[tris],oy[tris]],1)[:,None,:])/ATLAS
        for s0 in range(0,len(tris),1500):
            ids=tris[s0:s0+1500]; n,k=len(ids),len(bary)
            P=np.einsum('kj,njd->nkd',bary,PV[F[ids]]).reshape(-1,3)
            N=np.einsum('kj,njd->nkd',bary,NV[F[ids]]).reshape(-1,3); N/=np.linalg.norm(N,axis=1,keepdims=True)+1e-12
            mesh=np.repeat(TM[ids],k)
            acc=np.zeros((len(P),3)); ws=np.zeros(len(P)); accH=np.zeros((len(P),3)); wH=np.zeros(len(P))
            proj={}
            for v in names:
                col,row,dp=bake.project(P,v); ci=np.clip(col.astype(int),0,src.shape[1]-1); ri=np.clip(row.astype(int),0,src.shape[0]-1)
                proj[v]=(col,row,ci,ri)
                nd=N@D[v]; vis=(dp>=Z[v][ri,ci]-0.014)&valid[ri,ci]
                w=np.maximum(0,nd)**PW*vis
                smp=bake.bil(src2,col,row)
                if v=='back' and not BODY: smp=np.where((mesh==0)[:,None],np.minimum(smp*1.22,250),smp)
                acc+=smp*w[:,None]; ws+=w
                wh=(np.maximum(0,nd)**2+0.02)*valid[ri,ci]; accH+=bake.bil(blur,col,row)*wh[:,None]; wH+=wh
            # inner faces of the legs face each other and are hidden in every drawing: mirror the outer side view onto them
            inward=np.clip(-N[:,0]*np.sign(P[:,0]),0,1); leg=(P[:,1]<0.72)&(np.abs(P[:,0])>0.03)&(np.abs(P[:,0])<np.interp(P[:,1],pf[:,0],pf[:,1])-0.45*np.interp(P[:,1],pf[:,0],pf[:,2]))   # only the real inner wall of a leg
            for v,side in (('right',P[:,0]>0),('left',P[:,0]<0)):
                col,row,ci,ri=proj[v]; q=np.clip((0.72-P[:,1])/0.12,0,1); ramp=q*q*(3-2*q)   # fade out toward the crotch, where the front view shows cables rather than armour
                w=inward**PW*(leg&side)*valid[ri,ci]*0.9*ramp
                acc+=bake.bil(src2,col,row)*w[:,None]; ws+=w
            vis_col=acc/np.maximum(ws,1e-9)[:,None]; hid=accH/np.maximum(wH,1e-9)[:,None]
            hid=np.where(wH[:,None]>1e-6,hid,60.0)
            t=np.clip(ws/0.06,0,1)[:,None]; colr=vis_col*t+hid*(1-t)
            colr=np.where((mesh==2)[:,None],0.70*colr+0.30*np.array([38.,38,42]),colr)
            colr=np.where((mesh==3)[:,None],0.55*colr+0.45*np.array([122.,31,31]),colr)
            colr=np.where((mesh==2)[:,None],255*(np.clip(colr,0,255)/255)**0.8,colr)
            back=np.clip(-N[:,2],0,1)[:,None]   # faces turned away from the usual key light: lift the white so it matches the back drawing
            if not BODY: colr=np.where((mesh==0)[:,None],np.minimum(colr*(1+0.24*back),250),colr)
            tint=np.einsum('kj,nj->nk',bary,CV[F[ids]]).reshape(-1)
            kn=(tint>0.85)&(tint<0.95)
            if kn.any():
                Q=P[kn].copy(); cxs=np.sign(Q[:,0])*np.interp(0.47,pf[:,0],pf[:,1]); Q[:,0]=cxs+(Q[:,0]-cxs)*0.92; Q[:,1]=0.47+(Q[:,1]-0.47)*0.97
                c2,r2,_=bake.project(Q,'front'); colr[kn]=bake.bil(src2,c2,r2)
            colr[tint<0.5]=(34,34,37)
            colr[(tint>0.6)&(tint<0.675)]=(72,72,78); colr[(tint>=0.675)&(tint<0.8)]=(196,196,204)
            X=(ox[ids][:,None]+tx[None]).reshape(-1); Y=(oy[ids][:,None]+ty[None]).reshape(-1)
            atlas[Y,X]=np.clip(colr+0.5,0,255).astype(np.uint8)
    Image.fromarray(atlas).save('work/atlas.png')
    out_ms=[]
    for i,m in enumerate(ms):
        ids=np.nonzero(TM==i)[0]; gv=F[ids].reshape(-1)
        out_ms.append(dict(name=m['name'],pos=PV[gv].astype(np.float32),nrm=NV[gv].astype(np.float32),uv=UV[ids].reshape(-1,2).astype(np.float32),idx=np.arange(len(gv)).reshape(-1,3).astype(np.int32)))
    bake.write_glb(out,out_ms,atlas)
    print('charts',cols,'cell px',C,'tris',T)
if __name__=='__main__': main('output/leg_body.glb' if BODY else 'output/leg.glb')
