"""手の部位の指を曲げて「握り手」を作る(頂点だけを動かす。UV・テクスチャはそのまま)
python grip_hands.py --src out/high --dst out/high_grip --spec rifle_grip.json
座標は部位GLBの原点(手首)基準で Blender 式(x, y, z)。右手で定義し、左手は x を反転する。"""
import argparse,json,math,os,struct
import numpy as np
ap=argparse.ArgumentParser();[ap.add_argument('--'+n,required=True) for n in ('src','dst','spec')];a=ap.parse_args()
S=json.load(open(a.spec,encoding='utf-8'))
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
def bend_one(q,s,p,acc,n,mx,ang,tip=None):
    w=S.get('blend',0.007);nrm=np.array(S['fingers'][n].get('toward',[1,0,0]),float)*(mx,1,1)
    for j in reversed(range(len(p)-1)):
        t=np.clip((s-acc[j]+w)/(2*w),0,1);t=t*t*(3-2*t)
        axis=np.cross(unit(p[j+1]-p[j]),unit(nrm));a_=t*math.radians(ang[j])
        q=rot(q,p[j],axis,a_)
        if tip is not None: tip=rot(tip,p[j],axis,a_)
    return q if tip is None else (q,tip)
def bend(P,N,mx,angles):
    C=chains(P,mx);lab,par=classify(P,C);Q=P.copy();M=N.copy()
    for fi,n in enumerate(C):
        m=lab==fi;p=C[n];acc=np.r_[0,np.cumsum([np.linalg.norm(p[i+1]-p[i]) for i in range(len(p)-1)])]
        q,tip=bend_one(Q[m],par[m],p,acc,n,mx,angles[n],tip=Q[m]+M[m]*0.01)
        Q[m]=q;M[m]=(tip-q)/0.01
    return Q,M,int((lab>=0).sum())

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

def edit_glb(src,dst,mx,angles):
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
    Q,M,moved=bend(P,N,mx,angles);Q,M=relax(P,Q,M,np.vstack(I));M/=np.linalg.norm(M,axis=1)[:,None]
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
    if f.endswith('.glb') and not f.endswith('_hand.glb'):
        d=os.path.join(a.dst,f)
        if not os.path.exists(d): os.symlink(os.path.abspath(os.path.join(a.src,f)),d)
for side,mx in (('R',1),('L',-1)):
    f=f'slot_arm_{side}_hand.glb';edit_glb(os.path.join(a.src,f),os.path.join(a.dst,f),mx,S['pose'][side])
