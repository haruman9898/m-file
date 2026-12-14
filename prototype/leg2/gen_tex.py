"""脚用の継ぎ目なしPBRテクスチャ生成（numpy+PIL）。出力: tex/<mat>_{albedo,orm,normal}.png (512px, 1タイル=24単位)
使い方: python3 gen_tex.py"""
import numpy as np, os
from PIL import Image, ImageDraw
N = 512; OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tex'); os.makedirs(OUT, exist_ok=True)

def fbm(seed, lo=2, hi=7, sx=1.0, sy=1.0):
    """周波数帯域の乱数（FFT）。継ぎ目なし。sx/syで縦横の異方性"""
    r = np.random.default_rng(seed); f = np.fft.fft2(r.standard_normal((N, N)))
    ky = np.fft.fftfreq(N)[:, None] * N; kx = np.fft.fftfreq(N)[None, :] * N
    k = np.sqrt((kx * sx) ** 2 + (ky * sy) ** 2) + 1e-6
    amp = np.where((k >= lo) & (k <= N / 2), k ** -1.2, 0) * (k <= N / hi * 8 if hi else 1)
    out = np.real(np.fft.ifft2(f * amp)); out -= out.mean(); return out / (out.std() + 1e-9)

def scratches(seed, n, length, width=1, vertical_bias=0.5):
    r = np.random.default_rng(seed); im = Image.new('L', (N, N), 0); d = ImageDraw.Draw(im)
    for _ in range(n):
        x, y = r.uniform(0, N, 2); a = (np.pi / 2 if r.random() < vertical_bias else r.uniform(0, np.pi)) + r.normal(0, .12)
        L = r.uniform(.3, 1) * length; v = int(r.uniform(90, 255))
        for ox in (-N, 0, N):
            for oy in (-N, 0, N):
                d.line((x + ox, y + oy, x + ox + np.cos(a) * L, y + oy + np.sin(a) * L), fill=v, width=width)
    return np.asarray(im, np.float32) / 255

def blur(a, s):
    f = np.fft.fft2(a); ky = np.fft.fftfreq(N)[:, None]; kx = np.fft.fftfreq(N)[None, :]
    return np.real(np.fft.ifft2(f * np.exp(-2 * (np.pi * s) ** 2 * (kx ** 2 + ky ** 2))))

def normal_from_h(h, k):
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k; gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k
    n = np.stack([-gx, gy, np.ones_like(h)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True); return (n * .5 + .5)

def save(name, arr):
    Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8)).save(os.path.join(OUT, name))

# 材質定義: base(線形sRGBではなくsRGB値), 塗装か金属か, 粗さ, 金属度, 傷の量, 汚れの量
MATS = {
    'armor':  dict(base=(.085, .09, .10), paint=1, rough=.55, metal=.15, scr=140, dirt=1.0, chip=1.0),
    'dark':   dict(base=(.035, .037, .042), paint=1, rough=.6, metal=.2, scr=90, dirt=1.0, chip=.8),
    'steel':  dict(base=(.2, .205, .22), paint=0, rough=.38, metal=1, scr=260, dirt=.6, chip=0),
    'rubber': dict(base=(.016, .016, .018), paint=0, rough=.85, metal=0, scr=40, dirt=.5, chip=0),
    'yellow': dict(base=(.5, .34, .035), paint=1, rough=.55, metal=.1, scr=160, dirt=1.2, chip=1.4),
    'red':    dict(base=(.45, .045, .03), paint=1, rough=.55, metal=.1, scr=120, dirt=1.1, chip=1.2),
    'white':  dict(base=(.55, .55, .5), paint=1, rough=.55, metal=.1, scr=100, dirt=1.3, chip=1.2),
}
STEEL_BASE = np.array((.2, .21, .23))
for i, (name, m) in enumerate(MATS.items()):
    s = 100 * (i + 1)
    low = fbm(s, 1, 0); mid = fbm(s + 1, 4, 0); hi = fbm(s + 2, 20, 0)
    scr = np.maximum(scratches(s + 3, m['scr'], 90, 1), scratches(s + 4, m['scr'] // 2, 40, 1, .2) * .7)
    scr = blur(scr, .6) * 1.6
    # 縦の汚れ筋（流れ落ちた油・水垢）
    streak = fbm(s + 5, 2, 0, sx=.15, sy=1.6); streak = np.clip(streak * .5 + .2, 0, 1) ** 1.5
    # 塗装剥げ（チップ）：高周波の閾値 × 低周波マスク
    chipmask = np.clip((hi * .6 + mid * .5 + low * .3) - (1.95 - .2 * m['chip']), 0, 1) * 5 if m['paint'] else np.zeros((N, N))
    chipmask = np.clip(chipmask, 0, 1); scr_chip = np.clip(scr * 1.3 - .45, 0, 1) * (1 if m['paint'] else 0)
    bare = np.clip(chipmask + scr_chip * .9, 0, 1)   # 地金が出ている部分
    base = np.array(m['base'])
    alb = np.ones((N, N, 3)) * base
    alb = alb * (1 + .13 * low[..., None] + .06 * mid[..., None] + .035 * hi[..., None])     # まだら＋粒状感
    dirt = np.clip(.5 + .75 * low + .3 * mid, 0, 1) * .6 + streak * .75
    alb = alb * (1 - .45 * np.clip(dirt * m['dirt'], 0, 1)[..., None] * .8)
    alb = alb + np.array((.03, .022, .012)) * np.clip(dirt - .55, 0, 1)[..., None] * 3 * (1 if m['paint'] else 0)  # 薄い錆・油の色味
    if m['paint']: alb = alb * (1 - bare[..., None]) + (STEEL_BASE * (.8 + .3 * hi[..., None])) * bare[..., None]
    else: alb = alb * (1 - .25 * scr[..., None]) + .1 * scr[..., None] * (1 if m['metal'] else 0)
    if m['metal']:   # 金属はヘアライン
        hl = fbm(s + 6, 6, 0, sx=.08, sy=1.0); alb = alb * (1 + .09 * hl[..., None])
    rough = m['rough'] + .1 * mid + .06 * hi + .28 * np.clip(dirt * m['dirt'], 0, 1)
    rough = rough * (1 - bare) + (.42 + .1 * hi) * bare
    oil = np.clip(fbm(s + 7, 2, 0) - 1.4, 0, 1) * 2.5   # 油染み：暗く光沢
    alb *= (1 - .35 * oil[..., None]); rough = rough * (1 - oil * .6) + .22 * oil * .6
    metal = np.clip(m['metal'] + bare * 1.0 * (1 if m['paint'] else 0) + .1 * hi, 0, 1)
    metal = np.clip(metal - .15 * dirt * (m['paint'] and 1 or 0), 0, 1)
    ao = np.clip(1 - .35 * np.clip(dirt, 0, 1) - .15 * scr, 0, 1)
    # 高さ: 傷は凹み、チップの縁は段差、粒状の凹凸
    h = -scr * 1.2 - bare * .8 + hi * .12 + mid * .06 + (fbm(s + 8, 6, 0, sx=.08, sy=1.0) * .08 if m['metal'] else 0)
    save(f'{name}_albedo.png', np.power(np.clip(alb, 0, 1), 1 / 2.2))
    save(f'{name}_orm.png', np.stack([ao, np.clip(rough, .15, 1), metal], -1))
    save(f'{name}_normal.png', normal_from_h(blur(h, .5), 1.6))
    print(name, 'ok')
