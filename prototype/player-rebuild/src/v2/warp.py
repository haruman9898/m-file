"""各パーツの頂点を、ハルの外にある分だけ(平滑化した変位場で)内側へ寄せる。python -I warp.py <repo> <in.npz> <out.npz>"""
import sys, numpy as np
from scipy.spatial import cKDTree
B, fin, fout = sys.argv[1:4]
g = np.load(f'{B}/src/v2/hullgrid.npz'); keep = g['keep']; idx = g['idx']; o = g['o']; step = float(g['step'])
def target(p):
    ii = np.clip(np.round((p - o) / step).astype(int), 0, np.array(keep.shape) - 1)
    out = ~keep[ii[:, 0], ii[:, 1], ii[:, 2]]
    t = p.copy(); j = idx[:, ii[out, 0], ii[out, 1], ii[out, 2]].T.astype(float)
    t[out] = j * step + o; return t, out
D = np.load(fin); res = {}; stats = {}
for name in D.files:
    if name.startswith('hand_'):
        res[name] = D[name].copy(); print(name, 'skip(指は細く輪郭で彫らない)'); continue
    p = D[name].copy(); R = 0.03
    tree = cKDTree(p); sm = tree.sparse_distance_matrix(tree, R, output_type='coo_matrix')
    w = np.exp(-(sm.data / (R * 0.5)) ** 2); from scipy.sparse import coo_matrix
    Wm = coo_matrix((w, (sm.row, sm.col)), shape=(len(p), len(p))).tocsr(); Wm = Wm + __import__('scipy.sparse', fromlist=['eye']).eye(len(p)); Wm = Wm.multiply(1 / np.asarray(Wm.sum(1))).tocsr()
    n0 = int(target(p)[1].sum())
    for it in range(8):
        t, out = target(p); d = t - p
        far = np.linalg.norm(d, axis=1) > 0.045   # 細い突起(アンテナ等)は動かさない
        d[far] = 0; out = out & ~far
        if out.sum() == 0: break
        ds = Wm @ d
        ds[out] = np.where(np.linalg.norm(ds[out], axis=1, keepdims=True) < np.linalg.norm(d[out], axis=1, keepdims=True), d[out], ds[out])
        p = p + ds
    res[name] = p; stats[name] = (n0, int(target(p)[1].sum()), len(p), float(np.abs(p - D[name]).max()))
    print(name, stats[name], flush=True)
np.savez(fout, **res)
