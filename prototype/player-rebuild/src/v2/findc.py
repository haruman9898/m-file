import sys, numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
D = np.load(sys.argv[1]); pts = [(0.358, 1.795), (0.447, 1.69), (0.30, 1.87)]
for name in D.files:
    if '__' in name: continue
    P = D[name]; T = D[name + '__tri']
    kk = np.round(P / 1e-5).astype(np.int64); _, gid = np.unique(kk, axis=0, return_inverse=True); gid = gid.ravel()
    r = np.r_[gid[T[:, 0]], gid[T[:, 1]], gid[T[:, 2]]]; c = np.r_[gid[T[:, 1]], gid[T[:, 2]], gid[T[:, 0]]]
    nc, lab = connected_components(coo_matrix((np.ones(len(r)), (r, c)), shape=(gid.max() + 1,) * 2), directed=False); vl = lab[gid]
    for k in range(nc):
        q = P[vl == k]; m = q.mean(0); d = (q.max(0) - q.min(0)) * 1000
        for px, pz in pts:
            if abs(abs(m[0]) - px) < 0.035 and abs(m[2] - pz) < 0.035 and d.max() < 90:
                print(name, k, np.round(m, 3), np.round(d, 1), len(q)); break
