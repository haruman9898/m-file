import sys, numpy as np, json, collections
sys.path.insert(0, __file__.rsplit('/',1)[0])
from glbio import load_glb
js, meshes = load_glb(sys.argv[1])
tot = 0; ok = True
print('asset', js['asset'], 'nodes', [n['name'] for n in js['nodes']])
for m in meshes:
    P = m['pos'].astype(np.float64); I = m['idx']
    assert I.max() < len(P), 'index out of range'
    assert np.isfinite(P).all() and np.isfinite(m['nrm']).all()
    t = P[I]; vol = np.einsum('ij,ij->i', t[:,0], np.cross(t[:,1], t[:,2])).sum()/6.0
    # weld by quantised position, count edge usage
    key = {}; ids = np.empty(len(P), int)
    q = np.round(P*1e5).astype(np.int64)
    for i,k in enumerate(map(tuple, q)): ids[i] = key.setdefault(k, len(key))
    E = collections.Counter()
    for a,b,c in ids[I]:
        for u,v in ((a,b),(b,c),(c,a)): E[(u,v)] += 1
    open_e = sum(1 for (u,v),n in E.items() if E.get((v,u),0) != n)  # directed edge without matching reverse
    nonman = sum(1 for n in E.values() if n > 1)
    # normal agreement: face normal vs stored vertex normals
    fn = np.cross(t[:,1]-t[:,0], t[:,2]-t[:,0]); vn = m['nrm'][I].sum(1)
    agree = (np.einsum('ij,ij->i', fn, vn) > 0).mean()
    nz = (np.linalg.norm(m['nrm'], axis=1) > 0.99).mean()
    print(f"{m['name']:14s} verts={len(P):6d} tris={len(I):6d} signedVolume={vol:+.5f} openEdges={open_e} dupDirectedEdges={nonman} faceVsVertexNormalAgree={agree:.4f} unitNormals={nz:.3f}")
    if vol <= 0 or open_e: ok = False
    tot += len(I)
allp = np.concatenate([m['pos'] for m in meshes]); print('bbox min', allp.min(0), 'max', allp.max(0), 'size', allp.max(0)-allp.min(0))
print('TOTAL TRIS', tot, 'LIMIT 50000', 'OK' if tot <= 50000 else 'OVER')
print('RESULT', 'PASS' if ok else 'FAIL')
