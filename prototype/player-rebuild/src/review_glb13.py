import json,struct,numpy as np
def load(p):
    b=open(p,'rb').read(); n=struct.unpack('<I',b[12:16])[0]; return json.loads(b[20:20+n])
def mat(n):
    if 'matrix' in n: return np.array(n['matrix']).reshape(4,4).T
    t=np.array(n.get('translation',[0,0,0])); q=n.get('rotation',[0,0,0,1]); s=np.array(n.get('scale',[1,1,1]))
    x,y,z,w=q; R=np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
    M=np.eye(4); M[:3,:3]=R*s; M[:3,3]=t; return M
def world(g):
    N=g['nodes']; par={}
    for i,n in enumerate(N):
        for c in n.get('children',[]): par[c]=i
    out={}
    def w(i):
        if i in out: return out[i]
        M=mat(N[i]); out[i]=(w(par[i])@M) if i in par else M; return out[i]
    return {N[i]['name']:(w(i),N[par[i]]['name'] if i in par else None) for i in range(len(N))}
A=world(load('output/player_robot.glb')); B=world(load('output/player_robot_v2.glb'))
print('nodes',len(A),len(B),set(A)==set(B))
md=0
for k in A:
    d=np.abs(A[k][0]-B[k][0]).max(); md=max(md,d)
    if d>1e-6 or A[k][1]!=B[k][1]: print('DIFF',k,d,A[k][1],B[k][1])
print('max world diff',md)
for k in ('grip_L','grip_R','support_L'):
    print(k,np.round(B[k][0][:3,3],4).tolist())
for k in sorted(B):
    if not k.startswith('grip') and not k.startswith('support'): pass
print({k:round(float(B[k][0][1,3]),3) for k in B})
import os; print(os.path.getsize('output/player_robot_v2.glb'))
print('materials',[m['name'] for m in load('output/player_robot_v2.glb')['materials']])
