"""ハルのボクセル格子(5mm)と最近傍内側ボクセルの索引を保存。python -I hullgrid.py <repo>"""
import sys, json, numpy as np, cv2
from scipy import ndimage
B = sys.argv[1]
M = {v: cv2.imread(f'{B}/src/v2/masks/{v}.png', 0) > 0 for v in ['front', 'right', 'back', 'left']}
cals = json.load(open(f'{B}/src/v2/hull_cal.json')); H, W = M['front'].shape; step = 0.005
xs = np.arange(-0.65, 0.65, step); ys = np.arange(-0.5, 0.5, step); zs = np.arange(-0.02, 2.14, step)
X, Y, Z = np.meshgrid(xs, ys, zs, indexing='ij'); keep = np.ones(X.shape, bool)
for v, c in cals.items():
    col = {'front': c['xc'] + X * c['ppm'], 'back': c['xc'] - X * c['ppm'], 'right': c['xc'] - Y * c['ppm'], 'left': c['xc'] + Y * c['ppm']}[v]; row = c['base'] - Z * c['ppm']
    ci = np.round(col).astype(int); ri = np.round(row).astype(int); ok = (ci >= 0) & (ci < W) & (ri >= 0) & (ri < H)
    ins = np.zeros(X.shape, bool); ins[ok] = M[v][ri[ok], ci[ok]]; keep &= ins
dist, idx = ndimage.distance_transform_edt(~keep, return_indices=True)
np.savez_compressed(f'{B}/src/v2/hullgrid.npz', keep=keep, idx=idx.astype(np.int16), o=np.array([xs[0], ys[0], zs[0]]), step=step)
print('keep', int(keep.sum()), 'max outside dist(vox)', float(dist.max()))
