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

def bake_group(group, part, views, pieces, force_view=None, maxw=2048, erode=3):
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
    Image.fromarray(np.clip(rgb2 + 0.5, 0, 255).astype(np.uint8)).save(f'{WORK}/tex/{group}.png')
    lum = 0.3 * rgb2[..., 0] + 0.59 * rgb2[..., 1] + 0.11 * rgb2[..., 2]
    red = ((rgb2[..., 0] - np.maximum(rgb2[..., 1], rgb2[..., 2])) > 28) & (rgb2[..., 0] > 90) & (rgb2[..., 0] > 1.45 * rgb2[..., 1])
    Image.fromarray((((lum >= 96) & ~red) * 255).astype(np.uint8)).save(f'{WORK}/tex/{group}_armor_mask.png')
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
    out_uv = {}; out_sel = {}
    for name, p in pieces.items():
        S = p['S']; F = p['F']; nf = len(F)
        n = np.cross(S[F[:, 1]] - S[F[:, 0]], S[F[:, 2]] - S[F[:, 0]]); n /= (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)
        cen = S[F].mean(1); UV = {}; ok = {}
        for v in views:
            col, row = view_col_row(v, S); px, py = to_png_xy(v, col, row)
            u = (px - x0) * a / Wt; w = 1 - (py - y0) * a / Ht; UV[v.vi] = np.stack([u, w], -1)
            cc, rr = view_col_row(v, cen); X, Y = to_png_xy(v, cc, rr); ix = np.clip(((X - x0) * a).astype(int), 0, Wt - 1); iy = np.clip(((Y - y0) * a).astype(int), 0, Ht - 1)
            av = alpha_ok[iy, ix]
            zb, c0, r0 = ZB[v.vi]; zi = np.clip(((cc - c0) * 2).astype(int), 0, zb.shape[1] - 1); zj = np.clip(((rr - r0) * 2).astype(int), 0, zb.shape[0] - 1)
            dc = depth_of(v.vi, cen); vis = dc >= zb[zj, zi] - 0.006
            ok[v.vi] = av & vis
        sc = np.stack([n @ CAM[vi] for vi in range(4)], 1)
        sel = np.zeros(nf, int)
        for fi in range(nf):
            best = -9; bv = int(np.argmax(sc[fi]))
            for vi in range(4):
                s = sc[fi, vi] - (0 if ok[vi][fi] else 10)
                if s > best: best = s; bv = vi
            sel[fi] = bv
        if force_view and force_view.get(name) is not None: sel[:] = force_view[name]
        uv = np.zeros((nf, 3, 2))
        for vi in range(4):
            m = sel == vi
            if m.any(): uv[m] = UV[vi][F[m]]
        # 水平に近い面(キャップ/上面/下面): 投影すると1行を引き伸ばして縁の色(白線)が出るので、面の内側へ少しずらした1点の色にする
        hz = np.abs(n[:, 2]) > 0.8
        for fi in np.where(hz)[0]:
            vi = sel[fi]; c = uv[fi].mean(0); dv = (6 if n[fi, 2] > 0 else -6) * a / Ht    # 上面は下(画像のv小=下)へ、下面は上へ
            uv[fi] = (c[0], c[1] - dv)
        out_uv[name] = uv; out_sel[name] = sel
    return out_uv, out_sel, dict(size=[int(Wt), int(Ht)], scale=float(a), crop=[int(x0), int(y0), int(x1), int(y1)])
