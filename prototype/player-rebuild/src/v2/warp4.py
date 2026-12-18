"""R9(左右対称ハル・L側のみ計算・辺長ガード・変位の面内平滑化)。R8: パーツ別強度・外れ頂点クランプ・反転面ガード付きワープ。 python -I warp2.py <repo> <in.npz> <out.npz>"""
import sys, os, numpy as np
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix, eye
B, fin, fout = sys.argv[1:4]
g = np.load(f'{B}/src/v2/hullgrid.npz'); keep = g['keep']; o = g['o']; step = float(g['step'])
from scipy.ndimage import distance_transform_edt
keep = keep & np.roll(keep[::-1], 1, axis=0)   # 左右対称ハル(x=0 が格子の中心)
if int(os.environ.get('ERODE', 0)) > 0:
    from scipy.ndimage import binary_erosion
    keep = binary_erosion(keep, iterations=int(os.environ['ERODE']), border_value=1); keep = keep & np.roll(keep[::-1], 1, axis=0)
_, idx = distance_transform_edt(~keep, return_indices=True)
STR = {'foot': float(os.environ.get('FOOTS', 0.0)), 'pelvis': float(os.environ.get('PELS', 0.3)), 'backpack': float(os.environ.get('PACKS', 0.6)), 'head': 1.0, 'upperarm': 1.0}   # 既定1.0
CAP = {"upperarm": float(os.environ.get("CAPV","0.04")), "default": float(os.environ.get("CAPV","0.045"))}
def target(p):
    ii = np.clip(np.round((p - o) / step).astype(int), 0, np.array(keep.shape) - 1)
    out = ~keep[ii[:, 0], ii[:, 1], ii[:, 2]]
    t = p.copy(); j = idx[:, ii[out, 0], ii[out, 1], ii[out, 2]].T.astype(float)
    t[out] = j * step + o; return t, out
def asp(p, tri):
    a = np.maximum(np.linalg.norm(np.cross(p[tri[:, 1]] - p[tri[:, 0]], p[tri[:, 2]] - p[tri[:, 0]]), axis=1) / 2, 1e-12)
    l = np.maximum.reduce([np.linalg.norm(p[tri[:, i]] - p[tri[:, (i + 1) % 3]], axis=1) for i in range(3)]); return l * l / (2 * a)
def fnorm(p, tri):
    n = np.cross(p[tri[:, 1]] - p[tri[:, 0]], p[tri[:, 2]] - p[tri[:, 0]]); l = np.linalg.norm(n, axis=1, keepdims=True); return n / np.maximum(l, 1e-12), l[:, 0]
D = np.load(fin); res = {}
for name in D.files:
    if '__' in name or name.endswith('_R'): continue
    p0 = D[name].copy(); arm = D[name + '__arm']; tri = D[name + '__tri']
    key = name.rsplit('_', 1)[0] if name[-2:] in ('_L', '_R') else name
    if name.startswith('hand_'): res[name] = p0; print(name, 'skip'); continue
    s = STR.get(key, 1.0); cap = CAP.get(key, CAP['default'])
    if s == 0 or not arm.any(): res[name] = p0; print(name, 'skip(強度0)'); continue
    p = p0.copy(); R = 0.03
    tree = cKDTree(p); sm = tree.sparse_distance_matrix(tree, R, output_type='coo_matrix')
    w = np.exp(-(sm.data / (R * 0.5)) ** 2)
    Wm = coo_matrix((w, (sm.row, sm.col)), shape=(len(p), len(p))).tocsr() + eye(len(p)); Wm = Wm.multiply(1 / np.asarray(Wm.sum(1))).tocsr()
    for it in range(8):
        t, out = target(p); d = t - p
        out = out & arm & (np.linalg.norm(d, axis=1) < float(os.environ.get("FAR","0.045"))); d[~out] = 0
        if out.sum() == 0: break
        ds = Wm @ d
        ds[out] = np.where(np.linalg.norm(ds[out], axis=1, keepdims=True) < np.linalg.norm(d[out], axis=1, keepdims=True), d[out], ds[out])
        ds[~arm] = 0; p = p + ds
    disp = (p - p0) * s; L = np.linalg.norm(disp, axis=1, keepdims=True); disp = disp * np.minimum(1, cap / np.maximum(L, 1e-9))
    # 非装甲(ピストン/ケーブル等)は個別に吸着させず、近傍の装甲変位を平滑に追従(形を保つ)
    wa = Wm.multiply(arm[None, :].astype(float)).tocsr(); sa = np.asarray(wa.sum(1)).ravel()
    fol = (wa @ disp) / np.maximum(sa, 1e-9)[:, None]; fol[sa < 0.05] = 0
    disp = np.where(arm[:, None], disp, 1.0 * fol * s)
    kk = np.round(p0 / 1e-6).astype(np.int64); _, gid = np.unique(kk, axis=0, return_inverse=True); gid = gid.ravel()
    def weld(d):
        cnt = np.bincount(gid)[:, None]; s_ = np.zeros((gid.max() + 1, 3)); np.add.at(s_, gid, d); return (s_ / cnt)[gid]
    disp = weld(disp)
    E = np.unique(np.sort(np.r_[tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]], axis=1), axis=0)
    A = coo_matrix((np.ones(len(E) * 2), (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])), shape=(len(p0), len(p0))).tocsr()
    deg = np.maximum(np.asarray(A.sum(1)).ravel(), 1)[:, None]
    sm_ = 0.5 * disp + 0.5 * (A @ disp) / deg
    for _ in range(2): sm_ = 0.5 * sm_ + 0.5 * (A @ sm_) / deg
    disp = np.where(arm[:, None], sm_, disp); disp = weld(disp)
    if name == 'head':   # バイザー格子(縦棒)は動かさない
        pr = (p0[:, 1] < -0.13) & (p0[:, 2] > 1.78) & (p0[:, 2] < 1.98) & (np.abs(p0[:, 0]) < 0.14); disp[pr] = 0
    el0 = np.linalg.norm(p0[E[:, 0]] - p0[E[:, 1]], axis=1)
    n0, _ = fnorm(p0, tri); q0 = asp(p0, tri)
    # 反転・潰れ面ガード: 悪い面の頂点は変位を縮め、近傍も平滑化
    nbr = Wm
    for it in range(40):
        pass
    for it in range(40):
        q = p0 + disp; n1, a1 = fnorm(q, tri); _, a0 = fnorm(p0, tri)
        bad = (((n0 * n1).sum(1) < 0.0) | (a1 < 0.1 * a0)) & (a0 > 1e-7)
        bad |= (asp(q, tri) > 35) & (asp(q, tri) > 1.3 * q0)
        el1 = np.linalg.norm(q[E[:, 0]] - q[E[:, 1]], axis=1); eb = (el0 > 1e-4) & ((el1 > 1.6 * el0) | (el1 < 0.4 * el0))
        if not bad.any() and not eb.any(): break
        bv = np.zeros(len(p0), bool); bv[tri[bad].ravel()] = True; bv[E[eb].ravel()] = True
        disp[bv & arm] *= 0.7; disp = weld(disp)
    if os.environ.get('NEARARM', '0') == '1' and arm.any() and (~arm).any():   # 非装甲(縞板・ボルト等)は、真下の装甲と同じ変位で動かす(相対位置を保つ)
        ta = cKDTree(p0[arm]); dd, ii = ta.query(p0[~arm]); disp[~arm] = np.where((dd < 0.05)[:, None], disp[arm][ii], disp[~arm]); disp = weld(disp)
    if os.environ.get('COMPAVG', '1') == '1':   # 非装甲の小部品は連結成分ごとに平行移動(板と縞帯の相対位置を保つ)
        from scipy.sparse.csgraph import connected_components
        nc, lab = connected_components(A, directed=False); lab = np.where(arm, -1, lab)
        ids = np.unique(lab[lab >= 0]); mn = {}; mx = {}; sz = {}
        for k in ids:
            q = p0[lab == k]; mn[k] = q.min(0); mx[k] = q.max(0); sz[k] = len(q)
        par = {k: k for k in ids}
        def fd(x):
            while par[x] != x: par[x] = par[par[x]]; x = par[x]
            return x
        big = [k for k in ids if sz[k] <= 400 and (mx[k] - mn[k]).max() > 0.012]   # 板(縞板など)になりうる成分
        for k in ids:
            if sz[k] > 400: continue
            c = (mn[k] + mx[k]) / 2
            for j in big:
                if j != k and np.all(c > mn[j] - 0.003) and np.all(c < mx[j] + 0.003): par[fd(k)] = fd(j); break
        grp = np.full(len(p0), -1); 
        for k in ids: grp[lab == k] = fd(k)
        mean = np.zeros_like(disp); small = np.zeros(len(p0), bool)
        for g_ in np.unique(grp[grp >= 0]):
            m = grp == g_; q = p0[m]
            if (q.max(0) - q.min(0)).max() < 0.35: mean[m] = disp[m].mean(0); small[m] = True
        disp = np.where(small[:, None], mean, disp); disp = weld(disp)
    q = p0 + disp; n1, a1 = fnorm(q, tri); _, a0 = fnorm(p0, tri)
    print(name, 'moved', int((np.linalg.norm(disp, axis=1) > 1e-4).sum()), 'bad left', int(((((n0 * n1).sum(1) < 0.0) | (a1 < 0.1 * a0)) & (a0 > 1e-7)).sum()), 'max', round(float(np.linalg.norm(disp, axis=1).max()), 3), flush=True)
    res[name] = q
np.savez(fout, **res)
