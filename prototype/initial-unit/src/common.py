import numpy as np, os
from PIL import Image, ImageFilter
REF = '/home/user/m-file/prototype/initial-unit/ref'
WORK = '/home/user/m-file/prototype/initial-unit/work'
os.makedirs(WORK, exist_ok=True)
PARTS = ['head', 'torso', 'arm_right', 'legs']
def part_views(name, thr=128):
    """透明PNGのalpha>thrを4視点(正面,右,背面,左)に分割 -> [(mask(bool, 切り出し), x0, y0)]"""
    a = np.array(Image.open(f'{REF}/{name}.png'))[..., 3] > thr
    # 小片除去: 1回開く
    a = mf(mf(a, 3, ImageFilter.MinFilter), 3, ImageFilter.MaxFilter)
    xs = np.where(a.any(0))[0]; br = np.where(np.diff(xs) > 40)[0]
    segs = []; s = xs[0]
    for b in br: segs.append((s, xs[b])); s = xs[b + 1]
    segs.append((s, xs[-1]))
    assert len(segs) == 4, (name, segs)
    out = []
    for s, e in segs:
        sub = a[:, s:e + 1]; r = np.where(sub.any(1))[0]
        out.append((sub[r[0]:r[-1] + 1], s, int(r[0])))
    return out
def mf(m, k, mode):
    return np.array(Image.fromarray((m * 255).astype(np.uint8)).filter(mode(k))) > 127
def resize_mask(m, s):
    h, w = m.shape; im = Image.fromarray((m * 255).astype(np.uint8))
    return np.array(im.resize((max(1, round(w * s)), max(1, round(h * s))), Image.BILINEAR)) > 127

def fill_holes(m):
    bg = ~np.pad(m, 1); vis = np.zeros_like(bg); vis[0, :] = vis[-1, :] = vis[:, 0] = vis[:, -1] = True; vis &= bg
    while True:
        nv = vis.copy(); nv[:, 1:] |= vis[:, :-1]; nv[:, :-1] |= vis[:, 1:]; nv[1:] |= vis[:-1]; nv[:-1] |= vis[1:]; nv &= bg
        if (nv == vis).all(): break
        vis = nv
    return ~vis[1:-1, 1:-1]
