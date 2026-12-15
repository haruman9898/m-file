"""透過PNGを背景(white / dusk)に合成する。dusk はゲームの空シェーダ(低=橙 .92/.58/.28 → 中=褐色 → 上=濃紺)の縦グラデーション。
実行: python3 -I compose_bg.py <in.png> <out.png> <white|dusk>"""
import sys, numpy as np
from PIL import Image
im = Image.open(sys.argv[1]).convert('RGBA'); W, H = im.size
if sys.argv[3] == 'dusk':
    h = np.clip(1 - np.linspace(0, 1, H), 0, 1)[:, None]; h = np.clip((h - .0) * 1.0, 0, 1)   # 下=0 → 上=1 のうち地平線を画面下1/3に置く
    t = np.clip((h - .1) / .9, 0, 1)
    low, mid, top = np.array([.92, .58, .28]), np.array([.42, .33, .27]), np.array([.06, .08, .11])
    s1 = np.clip(t / .28, 0, 1); s1 = s1 * s1 * (3 - 2 * s1); s2 = np.clip((t - .22) / .68, 0, 1); s2 = s2 * s2 * (3 - 2 * s2)
    c = low[None, None, :] * (1 - s1[..., None]) + mid[None, None, :] * s1[..., None]; c = c * (1 - s2[..., None]) + top[None, None, :] * s2[..., None]
    bgc = np.repeat(c, W, axis=1); bgc = (np.clip(bgc, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8); bg = Image.fromarray(bgc, 'RGB').convert('RGBA')
else: bg = Image.new('RGBA', (W, H), (205, 207, 212, 255))
bg.alpha_composite(im); bg.convert('RGB').save(sys.argv[2])
