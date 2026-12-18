"""透過PNG(_raw)を white / dusk に合成。実行: python3 compose.py <dir> <view,...> <mat|clay>
出力: <dir>/<view>_<white|dusk|clay>.png（clay は白背景）"""
import sys, numpy as np
from PIL import Image
d, views, mode = sys.argv[1], sys.argv[2].split(','), sys.argv[3]
def dusk(W, H):
    h = np.clip(1 - np.linspace(0, 1, H), 0, 1)[:, None]; t = np.clip((h - .1) / .9, 0, 1)
    low, mid, top = np.array([.92, .58, .28]), np.array([.42, .33, .27]), np.array([.06, .08, .11])
    s1 = np.clip(t / .28, 0, 1); s1 = s1 * s1 * (3 - 2 * s1); s2 = np.clip((t - .22) / .68, 0, 1); s2 = s2 * s2 * (3 - 2 * s2)
    c = low[None, None, :] * (1 - s1[..., None]) + mid[None, None, :] * s1[..., None]; c = c * (1 - s2[..., None]) + top[None, None, :] * s2[..., None]
    c = np.repeat(c, W, axis=1); return Image.fromarray((np.clip(c, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8), 'RGB').convert('RGBA')
for v in views:
    im = Image.open(f'{d}/_raw/{v}_{mode}_raw.png').convert('RGBA'); W, H = im.size
    if mode == 'mat':
        import os
        w = Image.new('RGBA', (W, H), (255, 255, 255, 255))
        if os.path.exists(f'{d}/_raw/{v}_shadow_raw.png'):   # R10: 影キャッチャーの床の接地影(実レンダ)
            w.alpha_composite(Image.open(f'{d}/_raw/{v}_shadow_raw.png').convert('RGBA'))
        w.alpha_composite(im); w.convert('RGB').save(f'{d}/{v}_white.png')
        if os.path.exists(f'{d}/_raw/{v}_dusk_raw.png'):   # R10: 夕景の光で実際に照らしたレンダ
            Image.open(f'{d}/_raw/{v}_dusk_raw.png').convert('RGB').save(f'{d}/{v}_dusk.png')
        else:
            b = dusk(W, H); b.alpha_composite(im); b.convert('RGB').save(f'{d}/{v}_dusk.png')
    else:
        b = Image.new('RGBA', (W, H), (255, 255, 255, 255)); b.alpha_composite(im); b.convert('RGB').save(f'{d}/{v}_clay.png')
