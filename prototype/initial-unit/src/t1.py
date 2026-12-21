import sys; sys.path.insert(0,'.')
from geom import *; from raster import *
import time
def test(part, r0, r1, how=('union','union'), **kw):
    V = make_views(part, None)
    tr = build_tracks(V, r0, r1, 3, how[0], how[1], **kw)
    Vv, F, info = loft_tracks(tr)
    res = []
    for vi in range(4):
        v = V[vi]; box = (v.c0 - 10, v.r0 - 10, v.c0 + v.M.shape[1] + 10, v.r0 + v.M.shape[0] + 10)
        tgt = np.zeros((box[3] - box[1], box[2] - box[0]), bool); tgt[10:10 + v.M.shape[0], 10:10 + v.M.shape[1]] = v.M
        # r1以降は評価から除外
        rowlim = r1 - box[1]; tgt[rowlim:] = False
        s = sil(Vv, F, vi, box); s[rowlim:] = False
        res.append(round(iou(s, tgt), 3))
    return len(F), res
for how in (('union','union'),('inter','inter')):
    print('head', how, test('head', 105, 330, how))
    print('legs', how, test('legs', 555, 1346, how, split0=(670, 800)))
    print('torso', how, test('torso', 232, 640, how))
