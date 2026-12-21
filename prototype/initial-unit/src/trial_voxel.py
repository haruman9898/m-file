"""方式A(visual hull)の簡易試験: 頭と脚。2px(≈3.2mm)ボクセルで4輪郭の共通部分を作り、投影IoUと露出面数(=三角形換算)を数える"""
import json
from geom import *
G = 400
def hull(part, r0, r1, how='inter'):
    V = make_views(part, None); rows = list(range(r0, r1, 2)); NX = 2 * G // 2; 
    occ = np.zeros((len(rows), G, G), bool)     # [row, x(2px), y(2px)]
    for k, r in enumerate(rows):
        X = combine(V[0], V[2], r, how, G)[::2][:G] | combine(V[0], V[2], r, how, G)[1::2][:G]
        Y = combine(V[1], V[3], r, how, G)[::2][:G] | combine(V[1], V[3], r, how, G)[1::2][:G]
        occ[k] = X[:, None] & Y[None, :]
    return occ, rows, V
def stats(part, r0, r1):
    occ, rows, V = hull(part, r0, r1)
    # 露出面数
    p = np.pad(occ, 1); ex = 0
    for ax in range(3):
        for sh in (1, -1): ex += int((occ & ~np.roll(p, sh, ax)[1:-1, 1:-1, 1:-1]).sum())
    # 投影IoU: 正面(x)/側面(y) を元マスク(inter結合)と比較
    fx = occ.any(2); sy = occ.any(1)
    tf = np.array([combine(V[0], V[2], r, 'inter', G)[::2][:G] | combine(V[0], V[2], r, 'inter', G)[1::2][:G] for r in rows])
    ts = np.array([combine(V[1], V[3], r, 'inter', G)[::2][:G] | combine(V[1], V[3], r, 'inter', G)[1::2][:G] for r in rows])
    iou_ = lambda a, b: float((a & b).sum() / (a | b).sum())
    return dict(voxels=int(occ.sum()), exposed_quads=ex, raw_tris=ex * 2, proj_iou_front=round(iou_(fx, tf), 3), proj_iou_side=round(iou_(sy, ts), 3))
out = {'head': stats('head', 105, 340), 'legs': stats('legs', 555, 1347)}
json.dump(out, open(f'{WORK}/trial_voxel.json', 'w'), indent=1); print(out)
