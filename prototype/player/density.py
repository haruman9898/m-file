"""密度測定: 4面図(参照)と、同角度のレンダリングの「暗いピクセルの割合」を、シルエット内で露出を揃えて比べる。
使い方: python3 density.py <sheet.png> <prefix_of_alpha_renders_with_RGB> ... 各レンダリングは render_alpha.py の出力(RGBA)。
領域は z 範囲(元座標 -0.5..0.5 を出力 0..2 に換算)で区切る。"""
import sys, json
import numpy as np
from PIL import Image
sheet = np.array(Image.open(sys.argv[1]).convert('RGB')).astype(float) / 255
panels = {'front': 0, 'right': 1, 'back': 2, 'left': 3}
H, Wd = sheet.shape[:2]; pw = Wd // 4
def lum(a): return a @ np.array([.299, .587, .114])
def sil_mask(p):   # 参照: 背景(明るい灰)との差
    bg = np.median(np.concatenate([p[:5].reshape(-1, 3), p[-5:].reshape(-1, 3)]), axis=0)
    return (np.abs(p - bg).max(-1) > .10)
def crop_norm(img, mask, H_out=1000):
    ys, xs = np.where(mask); y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max()
    return y0, y1, x0, x1
def regions(y0, y1, x0, x1, view):
    # 高さ方向を元座標 z(-.5..0.5) に対応させ、y0..y1 = z .5..-.5。領域は z バンドで定義
    def band(za, zb): return (int(y0 + (0.5 - za) * (y1 - y0)), int(y0 + (0.5 - zb) * (y1 - y0)))
    return {'head': band(.5, .365), 'torso': band(.365, .105), 'pelvis': band(.105, -.047), 'thigh': band(-.047, -.175), 'shin': band(-.175, -.375), 'foot': band(-.375, -.5)}
res = {}
for name in sys.argv[2:]:
    pref = name
    for v, idx in panels.items():
        ref = sheet[:, idx * pw:(idx + 1) * pw]; rm = sil_mask(ref); ry0, ry1, rx0, rx1 = crop_norm(ref, rm)
        new = np.array(Image.open(f'{pref}_{v}.png').convert('RGBA')).astype(float) / 255; nm_ = new[..., 3] > .5; new = new[..., :3]
        ny0, ny1, nx0, nx1 = crop_norm(new, nm_)
        # 露出を揃える: シルエット内の輝度の中央値を 0.4 に正規化
        def dens(img, m, bands, thr=.32):
            L = lum(img); med = np.median(L[m]); L = L * (.4 / max(med, 1e-3)); out = {}
            for k, (a, b) in bands.items():
                mm = m[a:b]; out[k] = float(((L[a:b] < thr) & mm).sum() / max(mm.sum(), 1))
            return out
        dr = dens(ref, rm, regions(ry0, ry1, rx0, rx1, v)); dn = dens(new, nm_, regions(ny0, ny1, nx0, nx1, v))
        res.setdefault(pref, {})[v] = {k: round(dn[k] / max(dr[k], 1e-6), 2) for k in dr}
        res[pref][v + '_ref'] = {k: round(dr[k], 3) for k in dr}
print(json.dumps(res, indent=1))
