"""master 座標系の基準を決める。出力 work/frame.json。z=(GY-row)*K, 正面x=(col-CXF)*K (+X=キャラの左), 右側面 y=-(col-CYR)*K, 背面 x=-(col-CXB)*K, 左側面 y=+(col-CYL)*K"""
import numpy as np, json
from common import *
m = np.load(f'{WORK}/master_fg.npy')
P = [(80, 645), (645, 1290), (1290, 1932), (1932, 2495)]
TOP = 101; GY = 1347; K = 2.0 / (GY - TOP)
def ext(i, r0, r1):
    a, b = P[i]; xs = np.where(m[r0:r1, a:b].any(0))[0]; return a + xs[0], a + xs[-1]
fo = ext(0, 1300, 1340); bo = ext(2, 1300, 1340)
CXF = (fo[0] + fo[1]) / 2; CXB = (bo[0] + bo[1]) / 2
def flipshift(i, j):  # j パネルを反転して i パネルに重ねる最良シフト: col_i = C - col_j
    a, b = P[i]; c, d = P[j]; A = m[90:1349, a:b]; B = m[90:1349, c:d]
    best = (0, 0)
    for C in range(-100 + (a + d - 1), 100 + (a + d - 1) + 1):   # col_i = C - col_j
        Bf = np.zeros_like(A)
        cols = np.arange(c, d); ci = C - cols - a; ok = (ci >= 0) & (ci < A.shape[1])
        Bf[:, ci[ok]] = B[:, (cols - c)[ok]]
        iou = (A & Bf).sum() / (A | Bf).sum()
        if iou > best[0]: best = (iou, C)
    return best
# 正面 col_f <-> 背面 col_b: x = (col_f-CXF)K = -(col_b-CXB)K  -> col_f = CXF + CXB - col_b
iouFB, CFB = flipshift(0, 2); print('F/B flip IoU', iouFB, 'C', CFB, 'expected', CXF + CXB)
iouRL, CRL = flipshift(1, 3); print('R/L flip IoU', iouRL, 'C', CRL)
# 右側面: y=-(col-CYR)K, 左: y=+(col-CYL)K  -> col_R = CYR - y/K ; col_L = CYL + y/K -> col_R + col_L = CYR+CYL = CRL
# 膝ハブ基準: 右側面の膝円盤中心 col≈987 (目視) を y=0.0 とする -> 後でR14値に合わせて平行移動
CYR = 987.0; CYL = CRL - CYR
# 背面: CXB は CFB から (col_f + col_b = CXF + CXB) なので CXB = CFB - CXF
CXB = CFB - CXF
json.dump(dict(TOP=TOP, GY=GY, K=K, CXF=CXF, CXB=CXB, CYR=CYR, CYL=CYL, P=P), open(f'{WORK}/frame.json', 'w'))
print(dict(K=K, CXF=CXF, CXB=CXB, CYR=CYR, CYL=CYL))
