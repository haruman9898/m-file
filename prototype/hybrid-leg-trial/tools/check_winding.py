"""Fail if any closed part of the mesh is inside-out (the arm's core was, for six versions)."""
import sys, os, numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import bake
from collections import defaultdict
bad=[]
for m in bake.read_mesh('work/mesh.bin'):
    P=m['pos'].astype(float); F=m['idx']; par=np.arange(len(P))
    def f(i):
        while par[i]!=i: par[i]=par[par[i]]; i=par[i]
        return i
    for a,b,c in F: par[f(b)]=f(a); par[f(c)]=f(a)
    G=defaultdict(list)
    for t,(a,b,c) in enumerate(F): G[f(a)].append(t)
    for ts in G.values():
        T=P[F[ts]]; cen=T.reshape(-1,3).mean(0); v=np.einsum('ij,ij->i',T[:,0]-cen,np.cross(T[:,1]-cen,T[:,2]-cen)).sum()/6
        if len(ts)>200 and v<0: bad.append((m['name'],len(ts),round(float(v),5),cen.round(2).tolist()))
print('winding check:', 'OK' if not bad else bad)
sys.exit(1 if bad else 0)
