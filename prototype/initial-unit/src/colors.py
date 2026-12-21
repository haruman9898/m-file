import numpy as np
from geom import *
ARMOR, JOINT, WIRE, RED = 0, 1, 2, 3
def classify_rgb(rgb):
    r, g, b = [float(x) for x in rgb]; lum = 0.3 * r + 0.59 * g + 0.11 * b
    if r - max(g, b) > 28 and r > 90 and r > 1.45 * g: return RED
    if lum >= 112: return ARMOR
    if lum >= 52: return JOINT
    return WIRE
def vote(view, tri_px):
    """tri_px: 3点のmaster px (col,row)。三角形のbbox内の不透明画素で分類し多数決 (赤は10%以上で優先)"""
    pts = np.array(tri_px); sc = view.sc
    j0 = (pts[:, 0].min() - view.tx) / sc; j1 = (pts[:, 0].max() - view.tx) / sc; i0 = (pts[:, 1].min() - view.ty) / sc; i1 = (pts[:, 1].max() - view.ty) / sc
    h, w = view.rgba.shape[:2]
    j0 = int(max(0, np.floor(j0))); j1 = int(min(w, np.ceil(j1) + 1)); i0 = int(max(0, np.floor(i0))); i1 = int(min(h, np.ceil(i1) + 1))
    if j1 - j0 < 1 or i1 - i0 < 1: return None
    st = max(1, int(max(j1 - j0, i1 - i0) / 24))
    p = view.rgba[i0:i1:st, j0:j1:st].reshape(-1, 4).astype(float); p = p[p[:, 3] > 128]
    if len(p) < 2: return None
    lum = 0.3 * p[:, 0] + 0.59 * p[:, 1] + 0.11 * p[:, 2]
    red = ((p[:, 0] - np.maximum(p[:, 1], p[:, 2])) > 28) & (p[:, 0] > 90) & (p[:, 0] > 1.45 * p[:, 1])
    if red.mean() >= 0.10: return RED
    cnt = [(lum >= 96).sum() * 1.25, ((lum >= 42) & (lum < 96)).sum(), (lum < 42).sum()]
    return [ARMOR, JOINT, WIRE][int(np.argmax(cnt))]
def face_classes(V, F, views, axis_fn=None):
    n = face_normals(V, F); out = np.zeros(len(F), np.int8)
    def proj(vi, P):
        x, y, z = P[:, 0], P[:, 1], P[:, 2]; row = GY - z / K
        col = {0: CXF + x / K, 2: CXB - x / K, 1: CYR - y / K, 3: CYL + y / K}[vi]
        v = views[vi]
        if v.axis is not None:
            c = np.array([v.axis_c(r) for r in row]); sg = 1 if vi in (0, 3) else -1; coord = x if vi in (0, 2) else y
            col = c + sg * coord / K
        return np.stack([col, row], 1)
    for k in range(len(F)):
        nx, ny, nz = n[k]
        if abs(nz) > max(abs(nx), abs(ny)): order = [0, 2, 1, 3]
        elif abs(ny) >= 0.7 * max(abs(nx), abs(nz)): order = [0, 2, 1, 3] if ny < 0 else [2, 0, 1, 3]
        else: order = [1, 3, 0, 2] if nx < 0 else [3, 1, 0, 2]
        res = None
        for vi in order:
            res = vote(views[vi], proj(vi, V[F[k]]))
            if res is not None: break
        out[k] = res if res is not None else JOINT
    return out

def smooth_classes(V, F, cls, iters=2):
    """頂点共有の近傍面で多数決(赤は保持)。細かい市松ノイズを減らす"""
    from collections import defaultdict
    vf = defaultdict(list)
    for k, f in enumerate(F):
        for i in f: vf[int(i)].append(k)
    cur = cls.copy()
    for _ in range(iters):
        new = cur.copy()
        for k, f in enumerate(F):
            if cur[k] == RED: continue
            nb = set()
            for i in f: nb.update(vf[int(i)])
            cnt = np.bincount(cur[list(nb)], minlength=4).astype(float); cnt[ARMOR] *= 1.15; cnt[RED] *= 0.6
            new[k] = int(np.argmax(cnt))
        cur = new
    return cur
