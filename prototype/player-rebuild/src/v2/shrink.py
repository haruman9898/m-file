"""R13: 太り補正。パーツごと・高さ(z)ごとに、モデルの x/y 範囲が左右対称ビジュアルハルの断面を超える分だけ内向きへ滑らかに写像する(縮める方向のみ)。
python -I shrink.py <repo> <in.npz> <out.npz(L+中央のみ)>   env: M(余白m) SMIN DMAX SIG
その後 mirror_npz.py で R 側を L のミラーにする。"""
import sys, os, numpy as np
from scipy.ndimage import gaussian_filter1d
B, fin, fout = sys.argv[1:4]
M = float(os.environ.get('M', 0.004)); SMIN = float(os.environ.get('SMIN', 0.8)); DMAX = float(os.environ.get('DMAX', 0.04)); SIG = float(os.environ.get('SIG', 1.5)); PAD = float(os.environ.get('PAD', 0.03)); G = float(os.environ.get('G', 1.0)); KC = float(os.environ.get('KC', 1.0)); PCT = float(os.environ.get('PCT', 0.0))
MY = float(os.environ.get('MY', M))
g = np.load(f'{B}/src/v2/hullgrid.npz'); keep = g['keep'] & np.roll(g['keep'][::-1], 1, axis=0); o = g['o']; st = float(g['step'])
SKIP = os.environ.get('SKIP', '').split(',')
D = np.load(fin); out = {}; YEL = np.load(os.environ['YEL']) if os.environ.get('YEL') else None; BW = 0.01
def interp_nan(a):
    k = ~np.isnan(a)
    if k.sum() < 2: return np.full_like(a, np.nan)
    x = np.arange(len(a)); r = np.interp(x, x[k], a[k]); r[(x < x[k][0]) | (x > x[k][-1])] = np.nan; return r
def _pm(k): return dict(kv.split('=') for kv in os.environ.get(k, '').split(',') if kv)
GOY = _pm('GOY'); GPY = _pm('GY'); GOM = _pm('GO'); MPM = _pm('MP')
GP = dict(kv.split('=') for kv in os.environ.get('GP', '').split(',') if kv)
def fit(P, ax, other_ax, G=G, GO=0.0, MG=None):
    """ax=0(x) か 1(y) の行ごと範囲を ハル断面へ収める。返り値: 新しい P[:,ax]"""
    z = P[:, 2]; nb = int(2.2 / BW); kb = np.clip((z / BW).astype(int), 0, nb - 1)
    lo = np.full(nb, np.nan); hi = np.full(nb, np.nan); cnt = np.zeros(nb)
    for k in range(nb):
        m = (kb >= k - 1) & (kb <= k + 1)
        if m.sum() >= 6: lo[k] = np.percentile(P[m, ax], PCT); hi[k] = np.percentile(P[m, ax], 100 - PCT); cnt[k] = m.sum()
    hl = np.full(nb, np.nan); hh = np.full(nb, np.nan)
    for k in range(nb):
        if np.isnan(lo[k]): continue
        zi = int(round((k * BW + BW / 2 - o[2]) / st))
        if zi < 0 or zi >= keep.shape[2]: continue
        m = (kb >= k - 1) & (kb <= k + 1)
        q0 = P[m, 1 - ax].min() - PAD; q1 = P[m, 1 - ax].max() + PAD   # 窓: もう一方の軸の範囲
        # x を縮める場合: 窓は x 範囲(自軸)。y を縮める場合: 窓は x 範囲(他軸)
        if ax == 0:
            w0 = lo[k] - PAD; w1 = hi[k] + PAD
            i0 = max(int((w0 - o[0]) / st), 0); i1 = min(int((w1 - o[0]) / st) + 1, keep.shape[0])
            sl = keep[i0:i1, :, zi].any(axis=1); idx = np.where(sl)[0]
            if len(idx): hl[k] = (i0 + idx[0]) * st + o[0] - st / 2; hh[k] = (i0 + idx[-1]) * st + o[0] + st / 2
        else:
            xm = m
            w0 = P[xm, 0].min() - PAD; w1 = P[xm, 0].max() + PAD
            i0 = max(int((w0 - o[0]) / st), 0); i1 = min(int((w1 - o[0]) / st) + 1, keep.shape[0])
            sl = keep[i0:i1, :, zi].any(axis=0); idx = np.where(sl)[0]
            if len(idx): hl[k] = idx[0] * st + o[1] - st / 2; hh[k] = idx[-1] * st + o[1] + st / 2
    mg = (M if ax == 0 else MY) if MG is None else MG
    DO = DMAX if GO > 0 else 0.0
    da = np.clip(np.nan_to_num(hl + mg - lo, nan=0.0), -DO, DMAX); db = np.clip(np.nan_to_num(hi - (hh - mg), nan=0.0), -DO, DMAX)
    w = np.maximum(hi - lo, 1e-3); da = np.where(da < 0, da * GO, da); db = np.where(db < 0, db * GO, db); tot = da + db; lim = (1 - SMIN) * w; f = np.where(tot > lim, lim / np.maximum(tot, 1e-9), 1.0); da *= f; db *= f
    ok = ~np.isnan(lo); da = np.where(ok, da, 0); db = np.where(ok, db, 0)
    zb = (np.arange(nb) + 0.5) * BW; Gv = np.full(nb, G[0]) if isinstance(G, tuple) else np.full(nb, G)
    if isinstance(G, tuple): Gv = G[0] + (G[1] - G[0]) / (1 + np.exp(-(zb - G[2]) / 0.015))
    da = np.where(da > 0, da * Gv, da); db = np.where(db > 0, db * Gv, db); da = gaussian_filter1d(da, SIG); db = gaussian_filter1d(db, SIG)
    lo_i = interp_nan(lo); hi_i = interp_nan(hi); lo_i = np.where(np.isnan(lo_i), 0, lo_i); hi_i = np.where(np.isnan(hi_i), 1, hi_i)
    lo_s = gaussian_filter1d(lo_i, SIG); hi_s = gaussian_filter1d(hi_i, SIG)
    zf = np.clip(z / BW - 0.5, 0, nb - 1); L = np.interp(zf, np.arange(nb), lo_s); H = np.interp(zf, np.arange(nb), hi_s); A = np.interp(zf, np.arange(nb), da); Bb = np.interp(zf, np.arange(nb), db)
    wid = np.maximum(H - L, 0.02); s = 1 - (A + Bb) / wid
    xn = np.where((A + Bb) > 1e-5, L + A + (P[:, ax] - L) * s, P[:, ax])
    if KC < 1.0:
        KCe = 1 - (1 - KC) * np.clip(np.interp(zf, np.arange(nb), Gv), 0, 1)
        hli = interp_nan(hl); hhi = interp_nan(hh); hli = np.where(np.isnan(hli), -9, hli); hhi = np.where(np.isnan(hhi), 9, hhi)
        HL = np.interp(zf, np.arange(nb), hli) + mg; HH = np.interp(zf, np.arange(nb), hhi) - mg
        xn = np.where(xn > HH, HH + (xn - HH) * KCe, np.where(xn < HL, HL + (xn - HL) * KCe, xn))
    return xn
for n in D.files:
    if '__' in n or n.endswith('_R'): continue
    P = D[n].copy()
    if n in SKIP: out[n] = P; continue
    key = n
    gs = GP.get(n.rsplit('_', 1)[0] if n.endswith('_L') else n, str(G)); gn = tuple(float(x) for x in gs.split('/')) if '/' in gs else float(gs)
    base = n.rsplit('_', 1)[0] if n.endswith('_L') else n
    gys = GPY.get(base, gs); gy = tuple(float(x) for x in gys.split('/')) if '/' in gys else float(gys)
    go = float(GOM.get(base, 0.0)); mp = float(MPM[base]) if base in MPM else None
    P0 = P.copy(); P[:, 0] = fit(P0, 0, 1, gn, go, mp); P[:, 1] = fit(np.c_[P[:, 0], P0[:, 1], P0[:, 2]], 1, 0, gy, float(GOY.get(base, 0.0)), mp)
    # 溶接頂点(同位置)が同じ位置へ行くことは位置のみの写像なので保証される
    P0r = D[n].copy()
    if os.environ.get('RIGID', '1') == '1':
        arm = D[n + '__arm']; tri = D[n + '__tri']; P0 = P0r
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
                ex_ = P0[m].max(0) - P0[m].min(0); q_ = P0[m] - P0[m].mean(0); th_ = np.ptp(q_ @ np.linalg.svd(q_, full_matrices=False)[2][-1])
                if ex_.max() < 0.35 and ((YEL is not None and YEL[n][m].any()) or (YEL is None and th_ < float(os.environ.get('RTH', 0.0065)))): P[m] = P0[m] + (P[m] - P0[m]).mean(0)
    sx = float(_pm('SCX').get(base, 1.0))
    if sx != 1.0: cx = (P[:, 0].min() + P[:, 0].max()) / 2 if n.endswith('_L') else 0.0; P[:, 0] = cx + (P[:, 0] - cx) * sx
    out[n] = P; print(n, 'max shift mm', round(float(np.abs(P - P0).max()) * 1000, 1), 'mean', round(float(np.abs(P - P0).mean()) * 1000, 2))
np.savez(fout, **out)
