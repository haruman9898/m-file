"""パーツ各視点を master の同じ視点パネルに位置合わせ(スケール+平行移動)。窓付きIoUをFFT相関で最大化。"""
import numpy as np, json, sys
from PIL import Image
from common import *
master = np.load(f'{WORK}/master_fg.npy')
PANEL = [(80, 645), (645, 1290), (1290, 1932), (1932, 2495)]   # master 内の視点パネル(x範囲)
SR = {'head': (0.2, 0.4), 'torso': (0.9565, 0.9575), 'arm_right': (0.38, 0.6), 'legs': (0.9565, 0.9575)}
YR = {'head': (60, 400), 'torso': (150, 760), 'arm_right': (150, 1000), 'legs': (550, 1400)}
def corr(A, B):  # A(master) 2D, B(part) -> 相関 (valid shifts)
    H = A.shape[0] + B.shape[0]; W = A.shape[1] + B.shape[1]
    fa = np.fft.rfft2(A, (H, W)); fb = np.fft.rfft2(B[::-1, ::-1], (H, W))
    c = np.fft.irfft2(fa * fb, (H, W))
    return c[B.shape[0] - 1:A.shape[0], B.shape[1] - 1:A.shape[1]]   # shift (dy,dx) of B's top-left in A
def search(P, Mc, scales, f):
    best = (0, None)
    Mf = Mc.astype(np.float32)
    for s in scales:
        Ps = resize_mask(P, s * f).astype(np.float32)
        if Ps.shape[0] >= Mf.shape[0] or Ps.shape[1] >= Mf.shape[1]: continue
        inter = corr(Mf, Ps); win = corr(Mf, np.ones_like(Ps))
        iou = inter / (Ps.sum() + win - inter + 1e-6)
        k = np.unravel_index(iou.argmax(), iou.shape)
        if iou[k] > best[0]: best = (float(iou[k]), (s, k[0], k[1]))
    return best
def run(name, f=0.25):
    res = []
    y0, y1 = YR[name]
    views = part_views(name)
    sa, sb = SR[name]; scales = np.geomspace(sa, sb, 40 if sb/sa>1.01 else 2)
    for vi, (P, px0, py0) in enumerate(views):
        x0, x1 = PANEL[vi]
        Mc = resize_mask(master[y0:y1, x0:x1], f)
        sc, = [scales]
        b = search(P, Mc, sc, f)
        s, ty, tx = b[1]
        # 精密化: f=1 で s±3%, ±8px
        res.append(dict(view=vi, iou_coarse=b[0], s=s, ty=y0 + ty / f, tx=x0 + tx / f, px0=int(px0)))
        print(name, vi, res[-1], flush=True)
    return res
if __name__ == '__main__':
    out = {}
    for n in (sys.argv[1:] or PARTS): out[n] = run(n)
    json.dump(out, open(f'{WORK}/reg_{"_".join(sys.argv[1:]) or "all"}.json', 'w'), indent=1)

def joint(name, scales, f=0.25, views_use=(0, 1, 2, 3)):
    y0, y1 = YR[name]; views = part_views(name); tab = []
    for s in scales:
        tot = 0; r = []
        for vi in views_use:
            P = views[vi][0]; x0, x1 = PANEL[vi]
            Mc = resize_mask(master[y0:y1, x0:x1], f)
            b = search(P, Mc, [s], f)
            if b[1] is None: tot -= 1; r.append(None); continue
            tot += b[0]; r.append((round(b[0], 3), y0 + b[1][1] / f, x0 + b[1][2] / f))
        tab.append((tot / len(views_use), s, r))
    return tab
