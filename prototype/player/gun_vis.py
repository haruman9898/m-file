"""gun_check.py の出力から、視点ごとの視認率(%)を計算する。 python3 -I gun_vis.py <prefix>"""
import sys, json, numpy as np
from PIL import Image
pre = sys.argv[1]; out = {}
for v in ('front', 'right', 'left', 'top'):
    m = np.array(Image.open(f'{pre}_mask_{v}.png'))[..., 3] > 127
    f = np.array(Image.open(f'{pre}_full_{v}.png').convert('RGBA')).astype(int)
    mag = (f[..., 0] > 200) & (f[..., 2] > 200) & (f[..., 1] < 80) & (f[..., 3] > 127)
    out[v] = round(100 * (mag & m).sum() / max(m.sum(), 1), 1)
inside = json.load(open(pre + '_inside.json')); out['inside_pct'] = inside['inside_pct']; print(pre, json.dumps(out))
