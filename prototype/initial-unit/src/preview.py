import sys, json
import numpy as np
from PIL import Image
from geom import *; from raster import *
MODE = sys.argv[1] if len(sys.argv) > 1 else 'r14'
COL = {0: (226, 226, 222), 1: (96, 98, 104), 2: (34, 34, 38), 3: (176, 30, 38)}
def load(mode):
    z = np.load(f'{WORK}/pieces_{mode}.npz'); names = sorted({k.split('__')[0] for k in z.files}); P = {}
    for n in names: P[n] = (z[n + '__V'], z[n + '__F'], z[n + '__cls'])
    return P
def merged(P, skip=()):
    Vs = []; Fs = []; Cs = []; o = 0
    for n, (V, F, c) in P.items():
        if n in skip or len(F) == 0: continue
        Vs.append(V); Fs.append(F + o); Cs.append(c); o += len(V)
    return np.vstack(Vs), np.vstack(Fs), np.concatenate(Cs)
if __name__ == '__main__':
    P = load(MODE); V, F, C = merged(P)
    master = np.load(f'{WORK}/master_fg.npy'); mim = Image.open(f'{REF}/master_fullbody.jpg').convert('RGB')
    cols = np.array([COL[int(c)] for c in C]); ious = []
    top = []; bot = []
    for vi, (a, b) in enumerate(FR['P']):
        box = (a, 90, b, 1350)
        s = sil(V, F, vi, box); m = master[90:1350, a:b]; ious.append(round(iou(s, m), 3))
        top.append(mim.crop(box)); bot.append(shade(V, F, cols, vi, box))
    W = sum(t.size[0] for t in top); H = top[0].size[1]
    out = Image.new('RGB', (W, H * 2)); x = 0
    for t, bm in zip(top, bot): out.paste(t, (x, 0)); out.paste(bm, (x, H)); x += t.size[0]
    out.save(f'{WORK}/preview_{MODE}.png'); print('whole IoU', ious, 'tris', len(F))
