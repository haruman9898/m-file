# 見比べ係(review.md)と同じ指標: python3 -I metrics.py sample.webp ours.png [ours2.png ...]
import sys, numpy as np
from PIL import Image
def load(p, W=780):
    im = Image.open(p).convert('RGB'); H = round(im.height * W / im.width); return np.asarray(im.resize((W, H), Image.LANCZOS)).astype(np.float32) / 255
def stats(a):
    H = a.shape[0]; g = a @ np.array([.299, .587, .114], np.float32)
    mx = a.max(2); mn = a.min(2); sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    v = mx; idx = np.argsort(g.ravel()); n = len(idx); dark = a.reshape(-1, 3)[idx[:int(n * .15)]].mean(0) * 255; light = a.reshape(-1, 3)[idx[-int(n * .15):]].mean(0) * 255
    dm = a.reshape(-1, 3)[idx[:int(n * .15)]]; dv = dm.max(1).mean()
    y0, y1 = int(H * .45), int(H * .75); b = g[y0:y1]
    h8 = (b.shape[0] // 8) * 8; w8 = (b.shape[1] // 8) * 8; blk = b[:h8, :w8].reshape(h8 // 8, 8, w8 // 8, 8).transpose(0, 2, 1, 3).reshape(-1, 64)
    sd = np.median(blk.std(1))
    lap = np.abs(4 * b[1:-1, 1:-1] - b[:-2, 1:-1] - b[2:, 1:-1] - b[1:-1, :-2] - b[1:-1, 2:])
    # 行ごとの鮮鋭度(10分割)
    G = g; L = np.abs(4 * G[1:-1, 1:-1] - G[:-2, 1:-1] - G[2:, 1:-1] - G[1:-1, :-2] - G[1:-1, 2:]).mean(1); k = len(L) // 10
    bands = np.array([L[i * k:(i + 1) * k].mean() for i in range(10)]); bands = bands / bands[2:8].mean()
    return dict(meanRGB=(a.reshape(-1, 3).mean(0) * 255).round().tolist(), sat=round(float(sat.mean()), 3), dark15=dark.round().tolist(), darkV=round(float(dv), 3), light15=light.round().tolist(),
                std8_med=round(float(sd), 4), lap_mean=round(float(lap.mean()), 4), edge_rate=round(float((lap > .04).mean()), 3), bands=bands.round(2).tolist())
for p in sys.argv[1:]:
    print(p.split('/')[-1][:30], stats(load(p)))
