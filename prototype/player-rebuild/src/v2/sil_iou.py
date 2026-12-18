"""dump npz(world verts+tri)の正射影シルエットを作り、領域IoUを測る(レンダ不要の高速版)。python -I sil_iou.py <repo> <full.npz> [regions: hand|all]"""
import sys, json, numpy as np, cv2
B, fn = sys.argv[1:3]; D = np.load(fn); cal = json.load(open(f'{B}/src/v2/hull_cal.json'))
exec(open(f'{B}/src/v2/metrics_v8.py').read().split('lum =')[0].split("B = sys.argv[1]")[1].split("sys.path.insert(0, f'{B}/src')")[1])  # RG
def proj(v, P):
    c = cal[v]; X, Y, Z = P[:, 0], P[:, 1], P[:, 2]
    col = {'front': c['xc'] + X * c['ppm'], 'back': c['xc'] - X * c['ppm'], 'right': c['xc'] - Y * c['ppm'], 'left': c['xc'] + Y * c['ppm']}[v]
    return np.c_[col, c['base'] - Z * c['ppm']]
def sil(v, parts=None):
    m = np.zeros((2240, 1120), np.uint8)
    for n in D.files:
        if '__' in n: continue
        if parts and not any(n.startswith(p) for p in parts): continue
        p = proj(v, D[n]); t = D[n + '__tri']; pts = np.round(p[t]).astype(np.int32)
        for tr in pts: cv2.fillConvexPoly(m, tr, 1)
    return m > 0
if __name__ == '__main__':
    only = sys.argv[3] if len(sys.argv) > 3 else 'all'; out = {}
    for v, regs in RG.items():
        rm = cv2.imread(f'{B}/src/v2/masks/{v}.png', 0) > 0; wm = sil(v)
        out[v] = {'_whole': round(float((rm & wm).sum() / (rm | wm).sum()), 3)}
        for r, bx in regs.items():
            if only == 'hand' and r != 'hand': continue
            bm = np.zeros_like(rm)
            for x0, x1, y0, y1 in bx: bm[y0:y1, x0:x1] = True
            A = rm & bm; C = wm & bm; out[v][r] = round(float((A & C).sum() / max((A | C).sum(), 1)), 3)
    print(json.dumps(out))
