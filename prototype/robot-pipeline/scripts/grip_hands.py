"""元の手の指を曲げて握り手を作る(元の形・UV・テクスチャのまま、頂点だけ動かす)
python grip_hands.py -- --dir weapons/rifle01 --src out/high --dst <出力先> [--fit out/high]
1. 銃の断面から指の通り道を決める(銃の座標)
2. 掌を変形させずに指の付け根が通り道の起点に乗るよう、手の位置と向きを逆算して hold.json に書く
3. 指を節ごとに通り道へ沿わせる。長さは元の指のまま(1.15倍まで)"""
import os,sys,json,math,struct
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
from mathutils import Vector as V,Quaternion as Q,Matrix as M
a=args('dir','src','dst',fit='')
K=json.load(open(a.dir+'/hold.json',encoding='utf-8'));G=K['gun'];S=K
bpy.ops.wm.read_factory_settings(use_empty=True);sc=bpy.context.scene
bpy.ops.import_scene.gltf(filepath=a.dir+'/input/raw.glb')
gun=[o for o in sc.objects if o.type=='MESH'][0];bpy.context.view_layer.update();gun.data.transform(gun.matrix_world)
C=[v.co for v in gun.data.vertices];c=(V(map(min,zip(*C)))+V(map(max,zip(*C))))/2;k=G['length']/G['source_length']
P=np.array([v.co[:] for v in gun.data.vertices]);P=(P-np.array(c)-G['origin_from_bbox_center'])*k-(G['center_x'],0,0)
bpy.data.objects.remove(gun)
def hull(pts):
    pts=sorted(set(map(tuple,np.round(pts,4))))
    def half(q):
        h=[]
        for p in q:
            while len(h)>1 and (h[-1][0]-h[-2][0])*(p[1]-h[-2][1])-(h[-1][1]-h[-2][1])*(p[0]-h[-2][0])<=0: h.pop()
            h.append(p)
        return h[:-1]
    return np.array(half(pts)+half(pts[::-1]))
def corners(H,angles,r,start):
    """関節を断面の角の外側に置く。節が銃の面をかすめるときは外へ押し出す"""
    pts=[np.array(start,float)]
    for th in np.radians(angles):
        d=np.array((math.cos(th),math.sin(th)));pts.append(H[np.argmax(H@d)]+d*r*1.1)
    for _ in range(4):
        for i in range(len(pts)-1):
            p0,p1=pts[i],pts[i+1];e=p1-p0;L=np.linalg.norm(e);e/=L;n=np.array((-e[1],e[0]))
            if n@((p0+p1)/2-H.mean(0))<0: n=-n
            s=(H-p0)@e;m=(s>0.1*L)&(s<0.9*L)
            if not m.any(): continue
            need=((H[m]-p0)@n).max()+r*0.95
            if need>0:
                if i: pts[i]=p0+n*need
                pts[i+1]=p1+n*need
    return pts
AXIS=np.array(G.get('grip_axis',(0,0.41,-0.912)),float);AXIS/=np.linalg.norm(AXIS)   # グリップの軸(下向き)
FWD=np.cross(AXIS,(1,0,0))*(1 if np.cross(AXIS,(1,0,0))[1]<0 else -1)          # 軸に直角で前
def gun_paths(s):
    """指ごとの通り道(銃の座標)。r は指の太さの半分+隙間"""
    r=K.get('finger_radius',{'R':0.015,'L':0.015})[s];out={}
    if s=='R':
        O=np.array((0,-0.008,0.03));along=(P-O)@AXIS;uv=np.stack([P[:,0],-(P-O)@FWD],1);sects=[]
        for st in (-0.010,0.017,0.044):
            m=(np.abs(along-st)<0.012)&(np.abs(uv[:,0])<0.045)&(np.abs(uv[:,1])<0.055)&(P[:,2]<0.075)
            sects.append((st,hull(uv[m])))
        u0=min(H[:,0].min() for _,H in sects)-r
        for n,(st,H) in zip(('middle','ring','pinky'),sects):
            out[n]=[O+AXIS*st+np.array((u,0,0))-FWD*v for u,v in corners(H,(228,312,372),r,(u0,0.008))]
        out['index']=[np.array(p) for p in ((-0.044,0.000,0.066),(-0.038,-0.058,0.070),(-0.024,-0.098,0.069),(-0.002,-0.108,0.067))]
        out['thumb']=[np.array(p) for p in ((-0.038,0.042,0.062),(-0.006,0.044,0.092),(0.036,0.016,0.092),(0.042,-0.030,0.086))]
    else:
        for n,y in zip(('index','middle','ring','pinky'),(-0.384,-0.357,-0.330,-0.303)):
            m=(np.abs(P[:,1]-y)<0.012)&(P[:,2]>0.097)&(P[:,2]<0.19);H=hull(P[m][:,[0,2]])
            out[n]=[np.array((x,y,z)) for x,z in corners(H,(228,180,148),r,(H[:,0].max()*0.55,H[:,1].min()-r))]
        m=(np.abs(P[:,1]+0.34)<0.05)&(P[:,2]>0.097)&(P[:,2]<0.19);xl=P[m][:,0].max()
        out['thumb']=[np.array(p) for p in ((xl*0.55,-0.292,0.078),(xl+r,-0.305,0.112),(xl+r+0.002,-0.340,0.132),(xl+r,-0.376,0.138))]
    return out
def unit(v): return v/np.linalg.norm(v)
def seg(P,p,q,clamp_lo=True):
    d=q-p;t=(P-p)@d/(d@d);tc=np.clip(t,0 if clamp_lo else -9,1);return np.linalg.norm(P-(p+np.outer(np.clip(t,0,1),d)),axis=1),tc*np.linalg.norm(d)
def rot(P,o,axis,ang):   # 点ごとに違う角度で回す
    k=unit(axis);v=P-o;c=np.cos(ang)[:,None];s=np.sin(ang)[:,None]
    return o+v*c+np.cross(k,v)*s+np.outer(v@k,k)*(1-c)
def chains(P,mx):
    """指ごとの関節位置。x は (y,z) の近くの頂点から取る"""
    out={}
    for n,c in S['fingers'].items():
        pts=[]
        for y,z in c['yz']:
            m=(np.hypot(P[:,1]-y,P[:,2]-z)<0.012)&((mx*P[:,0]>-0.004) if n=='thumb' else (mx*P[:,0]<0.004))
            pts.append(np.array([np.median(P[m,0]) if m.any() else 0.0,y,z]))
        if len(pts)==2: b,t=pts;pts=[b,b+(t-b)*0.42,b+(t-b)*0.72,t]
        out[n]=pts
    return out
def classify(P,C):
    """頂点ごとの指の番号(掌は -1)と、指に沿った位置"""
    names=list(C);D=[];Sx=[]
    for n in names:
        p=C[n];dist=np.full(len(P),1e9);s=np.zeros(len(P));acc=0
        for i in range(len(p)-1):
            d,t=seg(P,p[i],p[i+1],clamp_lo=i>0);m=d<dist;dist[m]=d[m];s[m]=acc+t[m];acc+=np.linalg.norm(p[i+1]-p[i])
        D.append(dist);Sx.append(s)
    wrist=np.array([0,0,-0.02]);palm=np.min([seg(P,wrist,C[n][0])[0] for n in names],axis=0)
    D=np.array(D);best=D.argmin(0);lab=np.where(D.min(0)<palm,best,-1)
    return lab,np.array(Sx)[best,np.arange(len(P))]
def load_positions(path):
    """部位GLBの頂点位置(Blender式)"""
    raw=open(path,'rb').read();n=struct.unpack('<I',raw[12:16])[0];J=json.loads(raw[20:20+n]);b=raw[28+n:];out=[]
    for m in J['meshes']:
        for pr in m['primitives']:
            A=J['accessors'][pr['attributes']['POSITION']];V=J['bufferViews'][A['bufferView']]
            v=np.frombuffer(b,'<f4',A['count']*3,V.get('byteOffset',0)+A.get('byteOffset',0)).reshape(-1,3).astype(float)
            out.append(np.stack([v[:,0],-v[:,2],v[:,1]],1))
    return np.vstack(out)

def relax(P,Q,M,I):
    """指と指・指と掌の境目で伸びた辺を、移動量を隣とならして直す(同じ位置の頂点は一緒に動かす)"""
    _,w=np.unique(np.round(P,5),axis=0,return_inverse=True);w=w.ravel();n=w.max()+1;c=np.bincount(w,minlength=n)[:,None]
    mean=lambda X:np.stack([np.bincount(w,X[:,i],n) for i in range(3)],1)/c
    p=mean(P);d=mean(Q-P);m=mean(M)
    E=w[np.vstack([I[:,[0,1]],I[:,[1,2]],I[:,[2,0]]])];E=np.unique(np.sort(E,1),axis=0);E=E[E[:,0]!=E[:,1]]
    L=np.linalg.norm(p[E[:,0]]-p[E[:,1]],axis=1)
    src=np.r_[E[:,0],E[:,1]];dst=np.r_[E[:,1],E[:,0]];deg=np.maximum(np.bincount(src,minlength=n),1)[:,None]
    avg=lambda X:np.stack([np.bincount(src,X[dst,i],n) for i in range(3)],1)/deg
    for it in range(1500):
        q=p+d;bad=(np.linalg.norm(q[E[:,0]]-q[E[:,1]],axis=1)>np.maximum(2.2*L,0.008))
        if not bad.any(): break
        sel=np.zeros(n,bool);sel[E[bad].ravel()]=True
        for _ in range(1+it//100): sel[dst[sel[src]]]=True      # 収束しないときは周りを広げる
        d[sel]=0.5*d[sel]+0.5*avg(d)[sel];m[sel]=0.5*m[sel]+0.5*avg(m)[sel]
    print('RELAX iterations',it,'stretched_edges_left',int(bad.sum()))
    return P+d[w],m[w]

def fit(P,mx,T,hint):
    """掌を変形させない手の置き方(回転 R, 位置 t): 銃の座標 = R@手の座標 + t"""
    C=chains(P,mx);names=[n for n in C if n!='thumb']
    A=[C[n][0] for n in names];B=[T[n][0] for n in names];W=[1.0]*4
    ka=np.mean(A,0);kb=np.mean(B,0)
    A+=[C['thumb'][0],np.array((ka[0],-0.02,-0.01))];B+=[T['thumb'][0],kb+unit(np.array(hint)-kb)*0.09];W+=[0.5,0.8]
    A,B,W=np.array(A),np.array(B),np.array(W)[:,None]
    ca=(A*W).sum(0)/W.sum();cb=(B*W).sum(0)/W.sum();U,_,Vt=np.linalg.svd(((A-ca)*W).T@(B-cb))
    D=np.diag((1,1,np.sign(np.linalg.det(Vt.T@U.T))));R=Vt.T@D@U.T
    return R,cb-R@ca
def along(path,s):
    acc=np.r_[0,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]
    if s>acc[-1]: return path[-1]+unit(path[-1]-path[-2])*(s-acc[-1])
    return np.array([np.interp(s,acc,path[:,i]) for i in range(3)])
def turn(a_,b_):
    return np.array(V(a_).rotation_difference(V(b_)).to_matrix())
def bend(P,N,mx,T):
    """T: 指ごとの通り道(手の座標)"""
    C=chains(P,mx);lab,par=classify(P,C);Q_=P.copy();M_=N.copy();w=K.get('blend',0.009)
    for fi,n in enumerate(C):
        m=lab==fi;p=C[n];L=[np.linalg.norm(p[i+1]-p[i]) for i in range(len(p)-1)];acc=np.r_[0,np.cumsum(L)]
        path=np.array([p[0]]+list(T[n][1:]))                      # 付け根は元の位置のまま
        tl=np.linalg.norm(np.diff(path,axis=0),axis=1).sum();k=min(1.15,max(1.0,tl/acc[-1]))
        J=[p[0]]+[along(path,acc[i+1]*k) for i in range(len(L))]
        rots=[];R=np.eye(3)
        for i in range(len(L)):
            R=turn(R@unit(p[i+1]-p[i]),unit(J[i+1]-J[i]))@R;rots.append(R)
        q=P[m];nn=N[m];s=par[m];res=np.zeros_like(q);nr=np.zeros_like(q);tot=np.zeros(len(q))
        weights=[];cur=np.ones(len(q))
        for i in range(len(L)):                                   # 掌→節1→節2→節3 を関節の前後でなめらかに切り替える
            t=np.clip((s-acc[i]+w)/(2*w),0,1);t=t*t*(3-2*t);weights.append(cur*(1-t));cur=cur*t
        weights.append(cur)
        res+=weights[0][:,None]*q;nr+=weights[0][:,None]*nn
        for i in range(len(L)):
            d=unit(p[i+1]-p[i]);stretch=np.linalg.norm(J[i+1]-J[i])/L[i]
            v=q-p[i];v=v+np.outer(np.clip(v@d,0,L[i]),d)*(stretch-1)
            res+=weights[i+1][:,None]*(J[i]+v@rots[i].T);nr+=weights[i+1][:,None]*(nn@rots[i].T)
        Q_[m]=res;M_[m]=nr/np.linalg.norm(nr,axis=1)[:,None]
    return Q_,M_,int((lab>=0).sum())
def edit_glb(src,dst,mx,T):
    raw=open(src,'rb').read();n=struct.unpack('<I',raw[12:16])[0];J=json.loads(raw[20:20+n]);bin_=bytearray(raw[20+n+8:])
    def view(i):
        A=J['accessors'][i];V=J['bufferViews'][A['bufferView']];off=V.get('byteOffset',0)+A.get('byteOffset',0)
        assert A['componentType']==5126 and A['type']=='VEC3' and V.get('byteStride',12)==12
        return np.frombuffer(bin_,'<f4',A['count']*3,off).reshape(-1,3),off,A
    prims=[p for m in J['meshes'] for p in m['primitives']]
    Ps=[view(p['attributes']['POSITION']) for p in prims];Ns=[view(p['attributes']['NORMAL']) for p in prims]
    g2b=lambda v:np.stack([v[:,0],-v[:,2],v[:,1]],1).astype(float)
    b2g=lambda v:np.stack([v[:,0],v[:,2],-v[:,1]],1).astype('<f4')
    P=g2b(np.vstack([p[0] for p in Ps]));N=g2b(np.vstack([p[0] for p in Ns]))
    I=[];base=0
    for pr,(p_,_,_) in zip(prims,Ps):
        A=J['accessors'][pr['indices']];V=J['bufferViews'][A['bufferView']]
        I.append(np.frombuffer(bytes(bin_),{5123:'<u2',5125:'<u4'}[A['componentType']],A['count'],V.get('byteOffset',0)+A.get('byteOffset',0)).reshape(-1,3).astype(int)+base);base+=len(p_)
    Q,M,moved=bend(P,N,mx,T);Q,M=relax(P,Q,M,np.vstack(I));M/=np.linalg.norm(M,axis=1)[:,None]
    i=0
    for (p,off,A),(_,noff,_A) in zip(Ps,Ns):
        c=A['count'];q=b2g(Q[i:i+c]);bin_[off:off+c*12]=q.tobytes();bin_[noff:noff+c*12]=b2g(M[i:i+c]).tobytes()
        A['min']=[float(v) for v in q.min(0)];A['max']=[float(v) for v in q.max(0)];i+=c
    js=json.dumps(J,separators=(',',':')).encode();js+=b' '*(-len(js)%4)
    out=struct.pack('<III',0x46546C67,2,12+8+len(js)+8+len(bin_))+struct.pack('<II',len(js),0x4E4F534A)+js+struct.pack('<II',len(bin_),0x004E4942)+bytes(bin_)
    open(dst,'wb').write(out)
    print('GRIP',os.path.basename(src),'moved',moved,'/',len(P))

os.makedirs(a.dst,exist_ok=True)
for f in os.listdir(a.src):
    if f.endswith('.glb') and not f.endswith('_hand.glb') and not os.path.exists(f'{a.dst}/{f}'): os.symlink(os.path.abspath(f'{a.src}/{f}'),f'{a.dst}/{f}')
for s,mx in (('R',1),('L',-1)):
    f=f'slot_arm_{s}_hand.glb';paths=gun_paths(s);h=K['hold'][s]
    R,t=fit(load_positions(f'{a.fit or a.src}/{f}'),mx,paths,h['wrist_hint'])
    t=t+np.array(h.get('offset',(0,0,0)))              # 掌を銃の面から離す量
    edit_glb(f'{a.src}/{f}',f'{a.dst}/{f}',mx,{n:[R.T@(p-t) for p in v] for n,v in paths.items()})
    q=M(R.tolist()).to_quaternion();h['rel']=[round(x,5) for x in q];h['point']=[round(float(x),4) for x in t+R@h['palm']]
    print('FIT',s,'wrist',[round(float(x),3) for x in t])
json.dump(K,open(a.dir+'/hold.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
