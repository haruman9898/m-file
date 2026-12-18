"""4面マスクのビジュアルハル。位置合わせ(back/right/left の xc)を体積最大で最適化。
実行: python -I hull.py <repo_dir>  → src/v2/hull.obj, src/v2/hull_cal.json"""
import sys, json, numpy as np, cv2
from skimage import measure
import trimesh
B = sys.argv[1]
M = {v: cv2.imread(f'{B}/src/v2/masks/{v}.png', 0) > 0 for v in ['front', 'right', 'back', 'left']}
cal = json.load(open(f'{B}/src/cal.json'))
H, W = M['front'].shape
def project(v, X, Y, Z, c):
    # 画素座標 (col,row)
    if v == 'front': col = c['xc'] + X * c['ppm']
    elif v == 'back': col = c['xc'] - X * c['ppm']
    elif v == 'right': col = c['xc'] - Y * c['ppm']
    else: col = c['xc'] + Y * c['ppm']
    row = c['base'] - Z * c['ppm']
    return col, row
def carve(step, cals, bounds=((-0.62, 0.62), (-0.5, 0.5), (0.0, 2.12))):
    xs = np.arange(bounds[0][0], bounds[0][1], step); ys = np.arange(bounds[1][0], bounds[1][1], step); zs = np.arange(bounds[2][0], bounds[2][1], step)
    X, Y, Z = np.meshgrid(xs, ys, zs, indexing='ij'); keep = np.ones(X.shape, bool)
    for v in M:
        col, row = project(v, X, Y, Z, cals[v]); ci = np.round(col).astype(int); ri = np.round(row).astype(int)
        ok = (ci >= 0) & (ci < W) & (ri >= 0) & (ri < H); inside = np.zeros(X.shape, bool); inside[ok] = M[v][ri[ok], ci[ok]]
        keep &= inside
    return keep, (xs, ys, zs)
cals = {k: dict(v) for k, v in cal.items() if k in M}
best = carve(0.012, cals)[0].sum()
for it in range(3):
    for v in ('back', 'right', 'left'):
        for d in (-40, -25, -12, -6, 6, 12, 25, 40):
            t = {k: dict(x) for k, x in cals.items()}; t[v]['xc'] += d
            n = carve(0.012, t)[0].sum()
            if n > best: best = n; cals = t
    print('iter', it, 'vol', best, {k: cals[k]['xc'] for k in cals})
keep, (xs, ys, zs) = carve(0.007, cals)
print('final voxels', int(keep.sum()))
verts, faces, _, _ = measure.marching_cubes(keep.astype(np.float32), 0.5, spacing=(0.007,) * 3)
verts += np.array([xs[0], ys[0], zs[0]])
mesh = trimesh.Trimesh(verts, faces); trimesh.smoothing.filter_taubin(mesh, iterations=8)
mesh.export(f'{B}/src/v2/hull.obj'); print('hull faces', len(mesh.faces), mesh.bounds.tolist())
json.dump(cals, open(f'{B}/src/v2/hull_cal.json', 'w'), indent=1)
