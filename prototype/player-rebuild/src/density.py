"""暗い画素の割合（パーツ領域別）。参照 input/*.png とレンダ(white)を同じ式・同じ領域箱で測る。
実行: python3 density.py <renders dir> <round>   → output/density_round<N>.json
暗画素: 輝度 Y=0.2126R+0.7152G+0.0722B (sRGB値/255) < 0.30。機体マスク: 参照=輝度<0.58を閉じ処理 / レンダ=alpha>0.5(_raw)。
領域箱(参照px, 1120x2240)。側面は backpack/torso/head/legs/feet のみ（腕は胴と重なるため除外）。"""
import sys, json, os, numpy as np
from PIL import Image
D, RND = sys.argv[1], sys.argv[2]; BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
TH = 0.30
def lum(a): return 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]
def dil(m, n):
    for _ in range(n):
        p = np.pad(m, 1); m = p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:] | m
    return m
def ero(m, n): return ~dil(~m, n)
def ref_mask(a):
    m = lum(a) < 0.58; m = ero(dil(m, 3), 3); return m
REG = {
    'front': {'head': (440, 680, 255, 470), 'torso': (350, 770, 470, 960), 'arms': ((20, 350, 480, 1280), (770, 1100, 480, 1280)), 'legs': (240, 880, 960, 1990), 'feet': (200, 920, 1990, 2115)},
    'back':  {'head': (440, 680, 255, 470), 'backpack': (350, 770, 400, 900), 'arms': ((20, 350, 480, 1280), (770, 1100, 480, 1280)), 'legs': (240, 880, 960, 1990), 'feet': (200, 920, 1990, 2115)},
    'right': {'head': (440, 720, 236, 470), 'backpack': (235, 395, 370, 900), 'torso': (395, 800, 470, 960), 'legs': (380, 770, 960, 1990), 'feet': (380, 780, 1990, 2115)},
    'left':  {'head': (400, 680, 236, 470), 'backpack': (725, 885, 370, 900), 'torso': (320, 725, 470, 960), 'legs': (350, 740, 960, 1990), 'feet': (340, 740, 1990, 2115)},
}
def frac(a, m, boxes):
    if isinstance(boxes[0], int): boxes = (boxes,)
    mm = np.zeros_like(m)
    for (x0, x1, y0, y1) in boxes: mm[y0:y1, x0:x1] = True
    sel = m & mm; n = sel.sum()
    if n == 0: return None, 0
    return float(((lum(a) < TH) & sel).sum() / n), int(n)
res = {}
for v, regs in REG.items():
    rp = os.path.join(BASE, 'input', f'{v}.png'); wp = os.path.join(D, f'{v}_white.png'); rawp = os.path.join(D, '_raw', f'{v}_mat_raw.png')
    if not (os.path.exists(wp) and os.path.exists(rawp)): continue
    ra = np.asarray(Image.open(rp).convert('RGB')).astype(float) / 255; rm = ref_mask(ra)
    wa = np.asarray(Image.open(wp).convert('RGB')).astype(float) / 255; wm = np.asarray(Image.open(rawp).convert('RGBA'))[..., 3] > 128
    res[v] = {}
    for r, b in regs.items():
        fr, nr = frac(ra, rm, b); fw, nw = frac(wa, wm, b)
        res[v][r] = {'ref_dark': fr, 'render_dark': fw, 'ratio': (fw / fr if fr else None), 'ref_px': nr, 'render_px': nw}
# パーツ別まとめ
summ = {}
for v, d in res.items():
    for r, x in d.items(): summ.setdefault(r, []).append(x['ratio'])
res['summary_ratio_mean'] = {r: float(np.mean([q for q in l if q is not None])) for r, l in summ.items()}
res['threshold'] = {'dark_lum': TH, 'need_ratio': 0.8, 'fail': [r for r, q in res['summary_ratio_mean'].items() if q < 0.8]}
os.makedirs(os.path.join(BASE, 'output'), exist_ok=True)
json.dump(res, open(os.path.join(BASE, 'output', f'density_round{RND}.json'), 'w'), indent=1, ensure_ascii=False)
for v, d in res.items():
    if v in REG: print(v, {r: (round(x['ref_dark'], 3), round(x['render_dark'], 3), round(x['ratio'], 2)) for r, x in d.items() if x['ratio']})
print(res['summary_ratio_mean'], res['threshold']['fail'])
