import sys, numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
D = np.load(sys.argv[1]); name = sys.argv[2]; P = D[name]; T = D[name + '__tri']; n = len(P)
# 位置一致の頂点は同一視
kk = np.round(P / 1e-5).astype(np.int64); _, gid = np.unique(kk, axis=0, return_inverse=True); gid = gid.ravel()
r = np.r_[gid[T[:, 0]], gid[T[:, 1]], gid[T[:, 2]]]; c = np.r_[gid[T[:, 1]], gid[T[:, 2]], gid[T[:, 0]]]
A = coo_matrix((np.ones(len(r)), (r, c)), shape=(gid.max() + 1,) * 2); nc, lab = connected_components(A, directed=False)
vl = lab[gid]; res = []
for k in range(nc):
    m = vl == k; q = P[m]; d = q.max(0) - q.min(0); ft = lab[gid[T[:, 0]]] == k
    res.append((int(m.sum()), int(ft.sum()), np.round(np.sort(d) * 1000, 1).tolist(), np.round(q.mean(0), 3).tolist()))
res.sort(key=lambda x: sorted(x[2])[2] if True else 0)
print(name, 'components', nc)
for x in res[:int(sys.argv[3]) if len(sys.argv) > 3 else 40]: print(x)
print('--- thin strips (min<=5mm, max>=20mm, mid<=12mm)')
for x in sorted(res, key=lambda x: -x[2][2]):
    d = x[2]
    if d[0] <= 6 and d[2] >= 20 and d[1] <= 40: print(x)
