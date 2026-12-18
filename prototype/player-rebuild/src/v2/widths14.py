"""見比べ係方式の幅比(原画の明度<0.58 を膨張3→収縮3 で閉じ、穴埋め)。python -I widths14.py <repo> <full.npz | dir_of_*_mat_raw.png> [out.json]
箱はreview_width13.py と同じ。面積比=機体マスク/原画マスク(箱内)。"""
import sys, json, os, numpy as np, cv2
B = sys.argv[1]; src = sys.argv[2]; sys.argv = ['x', B, src]
def dil(m, n):
    for _ in range(n):
        p = np.pad(m, 1); m = p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:] | m
    return m
def ero(m, n): return ~dil(~m, n)
def fill(m):
    ff = m.astype(np.uint8).copy(); h, w = ff.shape; mm = np.zeros((h + 2, w + 2), np.uint8); cv2.floodFill(ff, mm, (0, 0), 2); return ff != 2
def refmask(v, th=0.58):
    a = cv2.imread(f'{B}/input/{v}.png').astype(np.float32)[..., ::-1] / 255; L = a @ np.array([.2126, .7152, .0722], np.float32)
    return fill(ero(dil(L < th, 3), 3))
FB = lambda: {'head': (440, 680, 259, 470), 'shoulder': (20, 1100, 520, 640), 'chest': (350, 770, 640, 960), 'waist': (240, 880, 960, 1100),
 'upperarm': [(20, 350, 640, 850), (770, 1100, 640, 850)], 'forearm': [(20, 350, 850, 1065), (770, 1100, 850, 1065)], 'hand': [(20, 350, 1065, 1280), (770, 1100, 1065, 1280)],
 'thigh': (240, 880, 1100, 1480), 'shin': (240, 880, 1480, 1990), 'foot': (200, 920, 1990, 2115)}
P = {'front': FB(), 'back': FB(),
 'right': {'head': (440, 720, 236, 470), 'torso': (395, 800, 470, 960), 'thigh': (380, 770, 960, 1480), 'shin': (380, 770, 1480, 1990), 'foot': (380, 780, 1990, 2115)},
 'left': {'head': (400, 680, 236, 470), 'torso': (320, 725, 470, 960), 'thigh': (350, 740, 960, 1480), 'shin': (350, 740, 1480, 1990), 'foot': (340, 740, 1990, 2115)}}
def bmask(shape, b):
    b = b if isinstance(b, list) else [b]; m = np.zeros(shape, bool)
    for x0, x1, y0, y1 in b: m[y0:y1, x0:x1] = True
    return m
if os.path.isdir(src):
    mdl = lambda v: cv2.imread(f'{src}/{v}_mat_raw.png', cv2.IMREAD_UNCHANGED)[..., 3] > 128
else:
    sys.argv = ['x', B, src]; exec(open(B + '/src/v2/sil_iou.py').read().split("if __name__")[0]); mdl = lambda v: sil(v)
out = {}
for v in P:
    ref = refmask(v); w = mdl(v); o = {'area': float(w.sum() / ref.sum()), 'iou': float((ref & w).sum() / (ref | w).sum())}
    for n, b in P[v].items():
        bm = bmask(w.shape, b); a = ref & bm; c = w & bm; o[n] = float(c.sum() / max(a.sum(), 1)); o[n + '_iou'] = float((a & c).sum() / max((a | c).sum(), 1))
    out[v] = o
names = ['area', 'iou', 'head', 'shoulder', 'chest', 'waist', 'upperarm', 'forearm', 'hand', 'thigh', 'shin', 'foot', 'torso']
print('%-6s' % 'view', *['%8s' % n for n in names])
for v, o in out.items(): print('%-6s' % v, *['%8s' % ('%.3f' % o[n] if n in o else '-') for n in names])
print('IoU parts', {v: {n[:-4]: round(o[n], 3) for n in o if n.endswith('_iou') and n[:-4] in ('head', 'foot')} for v, o in out.items()})
if len(sys.argv) > 3 or os.environ.get('OUT'): json.dump(out, open(os.environ.get('OUT') or sys.argv[3], 'w'), indent=1)
