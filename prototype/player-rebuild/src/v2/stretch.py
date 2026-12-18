"""R10: 側面(右/左)の行ごとの前後端を、モデルがマスクより小さい所だけ外へ合わせる滑らかな y 方向の写像。python -I stretch.py <repo> <in.npz> <out.npz>
y'(z,y) = ymin' + (y-ymin_m)*(ymax'-ymin')/(ymax_m-ymin_m)  (ymin'=min(model,mask), ymax'=max(model,mask) を z で平滑化)。トゲを作らないよう滑らかさ・倍率を制限。"""
import sys, os, json, numpy as np, cv2
from scipy.ndimage import gaussian_filter1d, median_filter
B, fin, fout = sys.argv[1:4]; sys.argv = ['x', B, fin]
exec(open(B + '/src/v2/sil_iou.py').read().split("if __name__")[0])
SIG = float(os.environ.get('SIG', 0.025)); SMAX = float(os.environ.get('SMAX', 1.3)); GAIN = float(os.environ.get('GAIN', 1.0))
c = cal; rows = np.arange(2240); z = (c['right']['base'] - rows) / c['right']['ppm']
def ext(m, v):
    has = m.any(1); lo = np.where(has, m.argmax(1), -1); hi = np.where(has, m.shape[1] - 1 - m[:, ::-1].argmax(1), -1)
    ppm, xc = c[v]['ppm'], c[v]['xc']
    if v == 'right': y0 = (xc - hi) / ppm; y1 = (xc - lo) / ppm
    else: y0 = (lo - xc) / ppm; y1 = (hi - xc) / ppm
    return y0, y1, has
Y = {}
for v in ('right', 'left'):
    mk = cv2.imread(f'{B}/src/v2/masks/{v}.png', 0) > 0; mk = cv2.morphologyEx(mk.astype(np.uint8), cv2.MORPH_OPEN, np.ones((9, 9), np.uint8)) > 0
    md = sil(v)
    a0, a1, ha = ext(md, v); b0, b1, hb = ext(mk, v); Y[v] = (a0, a1, b0, b1, ha & hb)
ok = Y['right'][4] & Y['left'][4] & (z > 0.02) & (z < 2.05)
m0 = (Y['right'][0] + Y['left'][0]) / 2; m1 = (Y['right'][1] + Y['left'][1]) / 2; k0 = (Y['right'][2] + Y['left'][2]) / 2; k1 = (Y['right'][3] + Y['left'][3]) / 2
n0 = np.where(ok, np.minimum(m0, k0), m0); n1 = np.where(ok, np.maximum(m1, k1), m1)
d0 = np.where(ok, n0 - m0, 0) * GAIN; d1 = np.where(ok, n1 - m1, 0) * GAIN   # 負=前へ(-y)増、正=後ろへ増
DM = float(os.environ.get('DMAX', 0.03)); d0 = np.clip(d0, -DM, DM); d1 = np.clip(d1, -DM, DM)
s = SIG * c['right']['ppm']; d0 = gaussian_filter1d(median_filter(d0, 15), s); d1 = gaussian_filter1d(median_filter(d1, 15), s)
M0 = gaussian_filter1d(np.where(ok, m0, 0), s); M1 = gaussian_filter1d(np.where(ok, m1, 0), s)
scale = 1 + (d1 - d0) / np.maximum(M1 - M0, 0.05); scale = np.clip(scale, 1.0, SMAX)
out = {}
for n in D.files:
    if '__' in n: out[n] = D[n]; continue
    P = D[n].copy()
    if not n.startswith('hand_'):
        r = np.clip(np.round(c['right']['base'] - P[:, 2] * c['right']['ppm']).astype(int), 0, 2239)
        # 行ごとの写像: 範囲[M0,M1]を[M0+d0,M1+d1]へ
        a = M0[r]; b = M1[r]; t = np.where(b - a > 0.05, (P[:, 1] - a) / np.maximum(b - a, 0.05), 0.5)
        newy = np.where(b - a > 0.05, (a + d0[r]) + t * ((b + d1[r]) - (a + d0[r])), P[:, 1])
        P[:, 1] = np.where(r > 0, newy, P[:, 1])
    if not n.startswith('hand_') and os.environ.get('RIGID', '1') == '1':
        arm = D[n + '__arm']; tri = D[n + '__tri']; P0 = D[n]
        if (~arm).any():
            from scipy.sparse import coo_matrix
            from scipy.sparse.csgraph import connected_components
            E = np.r_[tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]
            kk = np.round(P0 / 1e-5).astype(np.int64); _, gid = np.unique(kk, axis=0, return_inverse=True); gid = gid.ravel()
            Gm = coo_matrix((np.ones(len(E)), (gid[E[:, 0]], gid[E[:, 1]])), shape=(gid.max() + 1,) * 2)
            nc, lb = connected_components(Gm, directed=False); lab = np.where(arm, -1, lb[gid])
            ids = np.unique(lab[lab >= 0]); mn = {}; mx = {}; sz = {}
            for k in ids:
                q = P0[lab == k]; mn[k] = q.min(0); mx[k] = q.max(0); sz[k] = len(q)
            par = {k: k for k in ids}
            def fd(x):
                while par[x] != x: par[x] = par[par[x]]; x = par[x]
                return x
            big = [k for k in ids if sz[k] <= 600 and (mx[k] - mn[k]).max() > 0.012]
            for k in ids:
                if sz[k] > 600: continue
                cc = (mn[k] + mx[k]) / 2
                for j in big:
                    if j != k and np.all(cc > mn[j] - 0.004) and np.all(cc < mx[j] + 0.004): par[fd(k)] = fd(j); break
            grp = np.full(len(P0), -1)
            for k in ids: grp[lab == k] = fd(k)
            for g_ in np.unique(grp[grp >= 0]):
                m = grp == g_
                if (P0[m].max(0) - P0[m].min(0)).max() < 0.35: P[m] = P0[m] + (P[m] - P0[m]).mean(0)
    out[n] = P
# R12: 左右対称の復元 (L側の結果を R側へ頂点対応でミラー)
from scipy.spatial import cKDTree
for n in D.files:
    if '__' in n or not n.endswith('_L'): continue
    nr = n[:-2] + '_R'
    if nr not in out: continue
    kk = np.round(D[n] / 1e-5).astype(np.int64); _, ui, inv = np.unique(kk, axis=0, return_index=True, return_inverse=True); inv = inv.ravel()
    U0 = D[n][ui].copy(); U1 = np.zeros_like(U0); cntu = np.bincount(inv); np.add.at(U1, inv, out[n]); U1 /= cntu[:, None]
    U0[:, 0] *= -1; U1[:, 0] *= -1
    dd, ix = cKDTree(U0).query(D[nr])
    bad = dd > 2e-4
    if bad.any(): print('MIRROR partial', n, int(bad.sum()), len(dd))
    out[nr][~bad] = U1[ix[~bad]]
np.savez(fout, **out); print('max dy mm', {n: round(float(np.abs(out[n][:, 1] - D[n][:, 1]).max() * 1000), 1) for n in D.files if '__' not in n and n in ('head', 'torso', 'shin_L', 'thigh_L', 'upperarm_L', 'backpack')})
