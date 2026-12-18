"""python -I mirror_npz.py <orig.npz> <new.npz(L+中央のみ)> <out.npz> : new の L側を R側へ頂点対応でミラーして全パーツ揃える"""
import sys, numpy as np
from scipy.spatial import cKDTree
O = np.load(sys.argv[1]); N = np.load(sys.argv[2]); out = {k: O[k] for k in O.files}
for n in N.files: out[n] = N[n]
for n in N.files:
    if '__' in n or not n.endswith('_L'): continue
    nr = n[:-2] + '_R'
    kk = np.round(O[n] / 1e-5).astype(np.int64); _, ui, inv = np.unique(kk, axis=0, return_index=True, return_inverse=True); inv = inv.ravel()
    U0 = O[n][ui].copy(); U1 = np.zeros_like(U0); cnt = np.bincount(inv); np.add.at(U1, inv, N[n]); U1 /= cnt[:, None]
    U0[:, 0] *= -1; U1[:, 0] *= -1; dd, ix = cKDTree(U0).query(O[nr]); bad = dd > 2e-4
    if bad.any(): print('MIRROR partial', n, int(bad.sum()))
    q = O[nr].copy(); q[~bad] = U1[ix[~bad]]; out[nr] = q
np.savez(sys.argv[3], **out)
