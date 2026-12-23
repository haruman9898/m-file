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
def bend(P,N,mx,angles):
    C=chains(P,mx);names=list(C)
    D=[];Sx=[]
    for n in names:
        p=C[n];dist=np.full(len(P),1e9);s=np.zeros(len(P));acc=0
        for i in range(len(p)-1):
            d,t=seg(P,p[i],p[i+1],clamp_lo=i>0);m=d<dist;dist[m]=d[m];s[m]=acc+t[m];acc+=np.linalg.norm(p[i+1]-p[i])
        D.append(dist);Sx.append(s)
    wrist=np.array([0,0,-0.02]);palm=np.min([seg(P,wrist,C[n][0])[0] for n in names],axis=0)
    D=np.array(D);best=D.argmin(0);finger=D.min(0)<palm
    Q=P.copy();M=N.copy();w=S.get('blend',0.007)
    for fi,n in enumerate(names):
        m=finger&(best==fi);p=C[n];s=Sx[fi][m];acc=np.r_[0,np.cumsum([np.linalg.norm(p[i+1]-p[i]) for i in range(len(p)-1)])]
        nrm=np.array(S['fingers'][n].get('toward',[1,0,0]),float)*(mx,1,1)
        q=Q[m];tip=q+M[m]*0.01
        for j in reversed(range(len(p)-1)):
            t=np.clip((s-acc[j]+w)/(2*w),0,1);t=t*t*(3-2*t)
            axis=np.cross(unit(p[j+1]-p[j]),unit(nrm));ang=t*math.radians(angles[n][j])
            q=rot(q,p[j],axis,ang);tip=rot(tip,p[j],axis,ang)
        Q[m]=q;M[m]=(tip-q)/0.01
    return Q,M,int(finger.sum())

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
    Q,M,moved=bend(P,N,mx,angles);M/=np.linalg.norm(M,axis=1)[:,None]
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
