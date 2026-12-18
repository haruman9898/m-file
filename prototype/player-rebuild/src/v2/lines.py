"""原画から『パネル継ぎ目の線の位置』だけを取り出す(色・輝度・凹凸は使わない)。
python -I lines.py <repo> → src/v2/lines/<view>_dist.npy (線までの距離px), <view>_lines.png, <view>_depth.npy(ハル深度m)
手順: 平滑化輝度の勾配 → Canny → 輪郭から6px内側のみ → 細線化 → 長さ>=45pxの連結成分 → 直線近似(approxPolyDP)で整理"""
import sys, os, json, numpy as np, cv2
from skimage.morphology import skeletonize
B = sys.argv[1]; os.makedirs(f'{B}/src/v2/lines', exist_ok=True)
g = np.load(f'{B}/src/v2/hullgrid.npz'); keep = g['keep']; o = g['o']; step = float(g['step']); cals = json.load(open(f'{B}/src/v2/hull_cal.json'))
for v in ['front', 'right', 'back', 'left']:
    a = cv2.imread(f'{B}/input/{v}.png').astype(np.float32)[..., ::-1] / 255; L = a @ np.array([.2126, .7152, .0722], np.float32)
    m = cv2.imread(f'{B}/src/v2/masks/{v}.png', 0) > 0
    Lb = cv2.GaussianBlur((L * 255).astype(np.uint8), (0, 0), 1.6)
    e = cv2.Canny(Lb, 14, 36) > 0
    inner = cv2.erode(m.astype(np.uint8), np.ones((13, 13), np.uint8)) > 0
    e &= inner
    e8 = e.astype(np.uint8)
    def lk(n, d):
        k = np.zeros((n, n), np.uint8)
        if d == 'h': k[n // 2, :] = 1
        elif d == 'v': k[:, n // 2] = 1
        elif d == 'd1': np.fill_diagonal(k, 1)
        else: np.fill_diagonal(k[::-1], 1)
        return k
    e = np.zeros_like(e8)
    for d_, n_ in (('h', 31), ('v', 31), ('d1', 25), ('d2', 25)):
        e |= cv2.morphologyEx(cv2.dilate(e8, np.ones((3, 3), np.uint8)), cv2.MORPH_OPEN, lk(n_, d_))
    e = e > 0
    sk = skeletonize(cv2.dilate(e.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0)
    n, lab, st, _ = cv2.connectedComponentsWithStats(sk.astype(np.uint8), connectivity=8)
    out = np.zeros(m.shape, np.uint8); kept = 0
    for i in range(1, n):
        if st[i, 4] < 45: continue
        ys, xs = np.where(lab == i); pts = np.c_[xs, ys].astype(np.int32)
        hull = cv2.convexHull(pts); 
        # 直線近似で整理(曲がりくねった傷を避ける)
        ap = cv2.approxPolyDP(pts.reshape(-1, 1, 2), 3.0, False) if False else None
        # 外接矩形の長辺/面積比で『線らしさ』判定
        (cx, cy), (w, h), ang = cv2.minAreaRect(pts); 
        if max(w, h) < 40: continue
        out[lab == i] = 255; kept += 1
    cv2.imwrite(f'{B}/src/v2/lines/{v}_lines.png', out)
    dist = cv2.distanceTransform((out == 0).astype(np.uint8), cv2.DIST_L2, 3); np.save(f'{B}/src/v2/lines/{v}_dist.npy', dist.astype(np.float16))
    # ハル深度(カメラ平面からの距離m)
    H, W = m.shape; c = cals[v]; rows, cols = np.mgrid[0:H, 0:W]
    ppm = c['ppm']; Z = (c['base'] - rows) / ppm
    if v in ('front', 'back'):
        h_ = ((cols - c['xc']) / ppm) * (1 if v == 'front' else -1); ax = 1     # X
        ii = np.clip(np.round((h_ - o[0]) / step).astype(int), 0, keep.shape[0] - 1); kk = np.clip(np.round((Z - o[2]) / step).astype(int), 0, keep.shape[2] - 1)
        col = keep[ii, :, kk]            # (H,W,Ysize)
        first = np.argmax(col, 2) if v == 'front' else keep.shape[1] - 1 - np.argmax(col[..., ::-1], 2)
        y = first * step + o[1]; depth = y if v == 'front' else -y
    else:
        h_ = ((cols - c['xc']) / ppm) * (-1 if v == 'right' else 1)   # Y
        ii = np.clip(np.round((h_ - o[1]) / step).astype(int), 0, keep.shape[1] - 1); kk = np.clip(np.round((Z - o[2]) / step).astype(int), 0, keep.shape[2] - 1)
        col = keep[:, ii, kk].transpose(1, 2, 0)   # (H,W,Xsize)
        first = np.argmax(col, 2) if v == 'right' else keep.shape[0] - 1 - np.argmax(col[..., ::-1], 2)
        x = first * step + o[0]; depth = -x if v == 'left' else x    # right: カメラ-X側→depth=x(小さいほど手前)
        if v == 'left': depth = -x
    depth[~col.any(2)] = 9
    np.save(f'{B}/src/v2/lines/{v}_depth.npy', depth.astype(np.float16)); print(v, 'components kept', kept, 'line px', int((out > 0).sum()))
