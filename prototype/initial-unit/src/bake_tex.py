"""投影テクスチャ: パーツPNG(4視点)をそのままアトラスにし、ロフト面ごとに最適な視点を選んでUVを投影で決める。
面ごとの視点選択 = 法線·視線 の最大(ただし z-buffer で隠れる面・パーツ画像の透明域に落ちる面は除外)。
出力: アトラスPNG(work/tex/<group>.png), 装甲マスクPNG(<group>_armor_mask.png), 各面のUV (F,3,2) と選択視点 (F,)
"""
import numpy as np, os
from PIL import Image, ImageDraw
from geom import K, GY, CXF, CXB, CYR, CYL, WORK, REF
CAM = {0: np.array((0, -1.0, 0)), 2: np.array((0, 1.0, 0)), 1: np.array((-1.0, 0, 0)), 3: np.array((1.0, 0, 0))}
os.makedirs(f'{WORK}/tex', exist_ok=True)

def view_col_row(v, S):
    """S(master座標 m, 腕は軸ローカル) -> そのViewのmaster px (col,row) 連続値(画素インデックス基準)"""
    x, y, z = S[:, 0], S[:, 1], S[:, 2]; row = GY - z / K; vi = v.vi
    coord = x if vi in (0, 2) else y; sg = 1 if vi in (0, 3) else -1
    if v.axis is not None: col = np.interp(row, v.axis[0], v.axis[1]) + sg * coord / K
    else: col = {0: CXF + x / K, 2: CXB - x / K, 1: CYR - y / K, 3: CYL + y / K}[vi]
    return col, row
def to_png_xy(v, col, row):
    """master px -> 元PNG座標(連続値, 画素中心=+0.5)"""
    return v.px0 + (col - v.c0 + 0.5) / v.sc, v.py0 + (row - v.r0 + 0.5) / v.sc
def depth_of(vi, S):
    x, y = S[:, 0], S[:, 1]; return {0: -y, 2: y, 1: -x, 3: x}[vi]

def dilate(img, valid, iters=24):
    img = img.astype(np.float32).copy(); valid = valid.copy()
    for _ in range(iters):
        if valid.all(): break
        acc = np.zeros_like(img); cnt = np.zeros(valid.shape, np.float32)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dy == 0 and dx == 0: continue
                sv = np.roll(np.roll(valid, dy, 0), dx, 1); si = np.roll(np.roll(img, dy, 0), dx, 1)
                acc += si * sv[..., None]; cnt += sv
        new = (~valid) & (cnt > 0); img[new] = acc[new] / cnt[new][:, None]; valid = valid | new
    return img, valid

def bake_group(group, part, views, pieces, force_view=None, maxw=2048, erode=3, refine=None, tex_flags=None):
    """pieces: {name: dict(S,F)} (同じ views を共有するパーツ群)。force_view: {name: (viewindex or None)}
    戻り: uv{name:(F,3,2)}, sel{name:(F,)}"""
    full = np.array(Image.open(f'{REF}/{part}.png').convert('RGBA'))
    x0 = max(0, min(v.px0 for v in views) - 8); x1 = min(full.shape[1], max(v.px0 + v.mask0.shape[1] for v in views) + 8)
    y0 = max(0, min(v.py0 for v in views) - 8); y1 = min(full.shape[0], max(v.py0 + v.mask0.shape[0] for v in views) + 8)
    crop = full[y0:y1, x0:x1]; a = min(1.0, maxw / crop.shape[1])
    Wt = int(round(crop.shape[1] * a)); Ht = int(round(crop.shape[0] * a))
    rgb = np.array(Image.fromarray(crop[..., :3]).resize((Wt, Ht), Image.LANCZOS)).astype(np.float32)
    al = np.array(Image.fromarray(crop[..., 3]).resize((Wt, Ht), Image.LANCZOS)).astype(np.float32) / 255
    valid = al > 0.99
    # 縁の白/黒ハロを避けるため erode 画素だけ内側へ
    vi_ = valid.copy()
    for _ in range(erode):
        n = vi_.copy(); n[1:] &= vi_[:-1]; n[:-1] &= vi_[1:]; n[:, 1:] &= vi_[:, :-1]; n[:, :-1] &= vi_[:, 1:]; vi_ = n
    rgb[~vi_] = 0
    rgb2, filled = dilate(rgb, vi_, 28)
    mean = rgb[vi_].mean(0) if vi_.any() else np.array([128, 128, 128])
    rgb2[~filled] = mean
    alpha_ok = vi_
    # 視点ごとの z-buffer (2x master px)
    ZB = {}
    allS = np.vstack([p['S'] for p in pieces.values()]); box = {}
    for v in views:
        col, row = view_col_row(v, allS); c0 = int(col.min()) - 4; r0 = int(row.min()) - 4; W = int(col.max()) - c0 + 8; H = int(row.max()) - r0 + 8
        zb = Image.new('F', (W * 2, H * 2), -9.0); d = ImageDraw.Draw(zb)
        polys = []
        for p in pieces.values():
            S = p['S']; F = p['F']; c, r = view_col_row(v, S); dp = depth_of(v.vi, S)
            for f in F: polys.append((dp[f].mean(), [((c[i] - c0) * 2, (r[i] - r0) * 2) for i in f], dp[f].max()))
        polys.sort(key=lambda t: t[0])
        for dm, pts, dmax in polys: d.polygon(pts, fill=float(dm))
        ZB[v.vi] = (np.array(zb), c0, r0)
    out_uv = {}; out_sel = {}; tiles = []; cellrefs = []   # cellrefs: (piece, face idxs, c, tile idx, kind)
    P_ = 4.0; THR = 0.93; CMAX = 56; CMIN = 6
    def bil(img, ax, ay):
        H, W = img.shape[:2]; x = np.clip(ax - 0.5, 0, W - 1.001); y = np.clip(ay - 0.5, 0, H - 1.001)
        x0 = np.floor(x).astype(int); y0 = np.floor(y).astype(int); fx = (x - x0)[:, None]; fy = (y - y0)[:, None]
        return (img[y0, x0] * (1 - fx) * (1 - fy) + img[y0, x0 + 1] * fx * (1 - fy) + img[y0 + 1, x0] * (1 - fx) * fy + img[y0 + 1, x0 + 1] * fx * fy)
    def px_of(v, Sp):
        col, row = view_col_row(v, Sp); X, Y = to_png_xy(v, col, row); return (X - x0) * a, (Y - y0) * a
    def texel_color(Sp, Nn, fallback_view):
        """3D点群Sp(n,3), 法線Nn(n,3) -> 重み付きブレンド色(n,3)"""
        n = len(Sp); acc = np.zeros((n, 3), np.float32); wsum = np.zeros(n, np.float32); fb = np.zeros((n, 3), np.float32)
        for v in views:
            ax, ay = px_of(v, Sp); col = bil(rgb2, ax, ay)
            ix = np.clip(ax.astype(int), 0, Wt - 1); iy = np.clip(ay.astype(int), 0, Ht - 1); av = alpha_ok[iy, ix]
            zb, c0, r0 = ZB[v.vi]; cc, rr = view_col_row(v, Sp); zi = np.clip(((cc - c0) * 2).astype(int), 0, zb.shape[1] - 1); zj = np.clip(((rr - r0) * 2).astype(int), 0, zb.shape[0] - 1)
            vis = depth_of(v.vi, Sp) >= zb[zj, zi] - 0.006
            w = np.maximum(0, Nn @ CAM[v.vi]) ** P_ * (av & vis)
            acc += col * w[:, None]; wsum += w
            if v.vi == fallback_view: fb = col
        out = np.where(wsum[:, None] > 1e-6, acc / np.maximum(wsum[:, None], 1e-6), fb)
        return out
    def vnormals(S, F):
        n = np.cross(S[F[:, 1]] - S[F[:, 0]], S[F[:, 2]] - S[F[:, 0]]); acc = np.zeros_like(S)
        for k in range(3): np.add.at(acc, F[:, k], n)
        return acc / (np.linalg.norm(acc, axis=1, keepdims=True) + 1e-12)
    def subdivide(p):
        F = p['F']; nV = len(p['V'])
        ed = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); ed.sort(1); key = ed[:, 0].astype(np.int64) * (nV + 1) + ed[:, 1]
        uk, inv = np.unique(key, return_inverse=True); ea = uk // (nV + 1); eb = uk % (nV + 1); m = nV + inv.reshape(3, -1)
        for k in ('V', 'S'): p[k] = np.vstack([p[k], 0.5 * (p[k][ea] + p[k][eb])])
        v0, v1, v2 = F.T; m01, m12, m20 = m
        c0 = np.stack([v0, m01, m20], 1); c3 = np.stack([m01, m12, m20], 1); c1 = np.stack([m01, v1, m12], 1); c2 = np.stack([m20, m12, v2], 1)
        p['F'] = np.stack([c0, c3, c1, c2], 1).reshape(-1, 3); p['cls'] = np.repeat(p['cls'], 4)
    def displace(p, amp):
        S = p['S']; F = p['F']; Nv = vnormals(S, F); col = texel_color(S, Nv, 0); lum = 0.3 * col[:, 0] + 0.59 * col[:, 1] + 0.11 * col[:, 2]
        d = np.interp(lum, [30, 60, 100, 140], [-0.008, -0.004, 0.0, 0.004]) * amp
        ed = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); ed = np.vstack([ed, ed[:, ::-1]]); deg = np.bincount(ed[:, 0], minlength=len(S)).astype(float)
        for _ in range(2):
            nb = np.zeros(len(S)); np.add.at(nb, ed[:, 0], d[ed[:, 1]]); d = 0.5 * d + 0.5 * nb / np.maximum(deg, 1)
        z = S[:, 2]; t = np.minimum(z - z.min(), z.max() - z) / 0.02; d = d * np.clip(t, 0, 1)
        p['V'] = p['V'] + Nv * d[:, None]; p['disp'] = d
    if refine:
        for name, (nsub, amp) in refine.items():
            for _ in range(nsub): subdivide(pieces[name])
            displace(pieces[name], amp)
    for name, p in pieces.items():
        S = p['S']; F = p['F']; nf = len(F)
        n = np.cross(S[F[:, 1]] - S[F[:, 0]], S[F[:, 2]] - S[F[:, 0]]); area = np.linalg.norm(n, axis=1); n /= (area[:, None] + 1e-12)
        cen = S[F].mean(1); AXY = {}; ok = {}
        for v in views:
            ax, ay = px_of(v, S); AXY[v.vi] = np.stack([ax, ay], -1)
            ax2, ay2 = px_of(v, cen); ix = np.clip(ax2.astype(int), 0, Wt - 1); iy = np.clip(ay2.astype(int), 0, Ht - 1); av = alpha_ok[iy, ix]
            zb, c0, r0 = ZB[v.vi]; cc, rr = view_col_row(v, cen); zi = np.clip(((cc - c0) * 2).astype(int), 0, zb.shape[1] - 1); zj = np.clip(((rr - r0) * 2).astype(int), 0, zb.shape[0] - 1)
            ok[v.vi] = av & (depth_of(v.vi, cen) >= zb[zj, zi] - 0.006)
        sc = np.stack([n @ CAM[vi] for vi in range(4)], 1)
        sel = np.zeros(nf, int)
        for fi in range(nf):
            best = -9; bv = int(np.argmax(sc[fi]))
            for vi in range(4):
                s_ = sc[fi, vi] - (0 if ok[vi][fi] else 10)
                if s_ > best: best = s_; bv = vi
            sel[fi] = bv
        if force_view and force_view.get(name) is not None: sel[:] = force_view[name]
        hz = np.abs(n[:, 2]) > 0.8
        # 頂点法線(面ごと: 近い向きの隣接面だけで平均)
        inc = {}
        for fi in range(nf):
            for k in range(3): inc.setdefault(int(F[fi, k]), []).append(fi)
        Nc = np.zeros((nf, 3, 3))
        for fi in range(nf):
            for k in range(3):
                g = [j for j in inc[int(F[fi, k])] if n[j] @ n[fi] > 0.5]; m = (n[g] * area[g][:, None]).sum(0); Nc[fi, k] = m / (np.linalg.norm(m) + 1e-12)
        Wc = np.maximum(0, np.einsum('fkc,vc->fkv', Nc, np.stack([CAM[v.vi] for v in views]))) ** P_
        frac = Wc.max(2) / (Wc.sum(2) + 1e-9)
        blend = (frac.min(1) < THR) & ~hz
        if force_view and force_view.get(name) is not None: blend[:] = False
        uvp = np.zeros((nf, 3, 2))      # atlas px
        for vi in range(4):
            m = (sel == vi) & ~blend
            if m.any(): uvp[m] = AXY[vi][F[m]]
        for fi in np.where(hz)[0]:
            c = uvp[fi].mean(0) if not blend[fi] else AXY[sel[fi]][F[fi]].mean(0); uvp[fi] = (c[0], c[1] + (6 if n[fi, 2] > 0 else -6) * a)
        # ブレンド面: 辺を共有する連続2三角形を (a,d,c),(a,c,b) の形に回して正方セルに詰める
        def pair_perm(fa, fb):
            for i in range(3):
                u, w = fa[i], fa[(i + 1) % 3]
                for j in range(3):
                    if fb[j] == w and fb[(j + 1) % 3] == u: return [(i + 1) % 3, (i + 2) % 3, i], [j, (j + 1) % 3, (j + 2) % 3]
            return None
        done = np.zeros(nf, bool); cells = []
        for fi in range(nf):
            if not blend[fi] or done[fi]: continue
            fs = [fi]; perms = [[0, 1, 2]]
            if fi + 1 < nf and blend[fi + 1]:
                pp = pair_perm(F[fi], F[fi + 1])
                if pp: fs = [fi, fi + 1]; perms = list(pp)
            L = 0
            for f in fs:
                P2 = AXY[sel[f]][F[f]]; L = max(L, max(np.linalg.norm(P2[i] - P2[(i + 1) % 3]) for i in range(3)))
            c = int(np.clip(round(L), CMIN, CMAX)); cells.append((fs, c, perms)); done[fs] = True
        pend = []; pn = 0
        def flush():
            nonlocal pend, pn
            if not pend: return
            P_all = np.vstack([q[0] for q in pend]); N_all = np.vstack([q[1] for q in pend]); fvs = np.concatenate([np.full(len(q[0]), q[2]) for q in pend])
            col_all = np.zeros((len(P_all), 3), np.float32)
            for fv in np.unique(fvs):
                mm = fvs == fv; col_all[mm] = texel_color(P_all[mm], N_all[mm], int(fv))
            o = 0
            for q in pend:
                k = len(q[0]); tiles.append(col_all[o:o + k].reshape(q[3] + 2, q[3] + 2, 3)); cellrefs.append((name, q[4], q[3], len(tiles) - 1, q[5])); o += k
            pend = []; pn = 0
        TA = np.array([(0, 0), (0, 1), (1, 1)], float); TB = np.array([(0, 0), (1, 1), (1, 0)], float)
        for fs, c, perms in cells:
            g = np.arange(c + 2) - 0.5; xc, yc = np.meshgrid(g, g)
            xc = xc.ravel(); yc = yc.ravel(); pts = np.zeros((len(xc), 3)); nn = np.zeros((len(xc), 3))
            for ti, (f, pm) in enumerate(zip(fs, perms)):
                T = (TA if ti == 0 else TB) * c
                m = (yc >= xc) if ti == 0 else (yc < xc)
                if len(fs) == 1: m = np.ones(len(xc), bool)
                Mx = np.array([[T[1, 0] - T[0, 0], T[2, 0] - T[0, 0]], [T[1, 1] - T[0, 1], T[2, 1] - T[0, 1]]]); lam = np.linalg.solve(Mx, np.stack([xc[m] - T[0, 0], yc[m] - T[0, 1]]))
                l1, l2 = lam[0], lam[1]; l0 = 1 - l1 - l2; Sf = S[F[f][pm]]; Nf = Nc[f][pm]
                pts[m] = l0[:, None] * Sf[0] + l1[:, None] * Sf[1] + l2[:, None] * Sf[2]
                Nk = l0[:, None] * Nf[0] + l1[:, None] * Nf[1] + l2[:, None] * Nf[2]; nn[m] = Nk / (np.linalg.norm(Nk, axis=1, keepdims=True) + 1e-9)
            pend.append((pts, nn, int(sel[fs[0]]), c, fs, perms)); pn += len(pts)
            if pn > 150000: flush()
        flush()
        out_uv[name] = uvp; out_sel[name] = sel
    # 詰め込み(棚詰め)して拡張アトラスを作る
    order = sorted(range(len(tiles)), key=lambda i: -tiles[i].shape[0]); pos = {}; x = 0; y = Ht; rowh = 0
    for i in order:
        t = tiles[i].shape[0]
        if x + t > Wt: x = 0; y += rowh; rowh = 0
        pos[i] = (x, y); x += t; rowh = max(rowh, t)
    H2 = y + rowh if tiles else Ht
    atlas = np.zeros((H2, Wt, 3), np.float32); atlas[:Ht] = rgb2
    for i, (ox, oy) in pos.items(): t = tiles[i].shape[0]; atlas[oy:oy + t, ox:ox + t] = tiles[i]
    for name, fs, c, ti, perms in cellrefs:
        ox, oy = pos[ti]; uvp = out_uv[name]
        TA = [(0, 0), (0, c), (c, c)]; TB = [(0, 0), (c, c), (c, 0)]
        for f, T, pm in zip(fs, (TA, TB), perms):
            for k in range(3): uvp[f, pm[k]] = (ox + 1 + T[k][0], oy + 1 + T[k][1])
    for name in pieces:
        uvp = out_uv[name]; out_uv[name] = np.stack([uvp[..., 0] / Wt, 1 - uvp[..., 1] / H2], -1)
    Image.fromarray(np.clip(atlas + 0.5, 0, 255).astype(np.uint8)).save(f'{WORK}/tex/{group}.png')
    lum = 0.3 * atlas[..., 0] + 0.59 * atlas[..., 1] + 0.11 * atlas[..., 2]
    red = ((atlas[..., 0] - np.maximum(atlas[..., 1], atlas[..., 2])) > 28) & (atlas[..., 0] > 90) & (atlas[..., 0] > 1.45 * atlas[..., 1])
    Image.fromarray((((lum >= 96) & ~red) * 255).astype(np.uint8)).save(f'{WORK}/tex/{group}_armor_mask.png')
    return out_uv, out_sel, dict(size=[int(Wt), int(H2)], scale=float(a), crop=[int(x0), int(y0), int(x1), int(y1)], blend_cells=len(tiles), blend_faces=int(sum(len(c[1]) for c in cellrefs)))
