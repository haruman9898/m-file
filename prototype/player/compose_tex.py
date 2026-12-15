"""ベイクしたAO/エッジ/ダストと元アトラスから、シミを除いた再ペイントの albedo と metallicRoughness を作る。
実行: python3 -I compose_tex.py <prefix> <robot|gun>   # <prefix>_orig/_ao/_edge/_dust.png → <prefix>_albedo.png, <prefix>_mr.png"""
import sys, numpy as np
from PIL import Image, ImageFilter
PRE, MODE = sys.argv[1], sys.argv[2]
ld = lambda n, mode='RGB': Image.open(f'{PRE}_{n}.png').convert(mode)
orig = ld('orig'); R = ld('ao', 'L').size[0]
flat = orig.filter(ImageFilter.MedianFilter(9)).filter(ImageFilter.GaussianBlur(1.2)).resize((R, R), Image.BICUBIC)   # 汚れのシミ(中域のむら)を均す
orig_hi = orig.resize((R, R), Image.BICUBIC)
f = np.asarray(flat, np.float32) / 255; o = np.asarray(orig_hi, np.float32) / 255
ao = np.asarray(ld('ao', 'L').filter(ImageFilter.GaussianBlur(2.2)), np.float32) / 255   # ベイクのサンプルノイズを除去
edge = np.asarray(ld('edge', 'L').filter(ImageFilter.GaussianBlur(.8)), np.float32) / 255
dust = np.asarray(ld('dust', 'L').filter(ImageFilter.GaussianBlur(1.0)), np.float32) / 255
yel = np.clip((o[..., 0] - o[..., 2] * 1.6 - .08) * 6, 0, 1) * np.clip((o[..., 0] - .3) * 6, 0, 1)    # 黄色の警告マーキングは残す
lum = (f * [.299, .587, .114]).sum(-1, keepdims=True)
gm = np.array([.34, .355, .29]) if MODE == 'robot' else np.array([.24, .25, .22])        # ガンメタ基調
base = np.clip(f * 1.05 + .03, 0, .5)   # 白く飛ぶ明るい塗り面を抑える; base = np.maximum(base, gm * .55)
base = base * .6 + gm * .4 * (lum * 2.2 + .35)                                          # 彩度とムラを抑えて塗装色に寄せる
base = base * (1 - yel[..., None]) + np.clip(o * 1.05, 0, 1) * yel[..., None]
rng = np.random.default_rng(3); nz = Image.fromarray((rng.random((256, 256)) * 255).astype(np.uint8)).resize((R, R), Image.BICUBIC).filter(ImageFilter.GaussianBlur(1.5))
nz = np.asarray(nz, np.float32) / 255; nz = np.clip((nz - .35) * 2.6, 0, 1)
aoS = np.clip(ao, .05, 1) ** 1.7                                                          # 関節・隙間のAOを強く
base = base * (.18 + .82 * aoS[..., None])
scuff = np.clip((edge - .2) * 2.2, 0, 1) * (.3 + .7 * nz)                                       # 角の擦れ（ムラのある擦り剥がれ）
metal = np.array([.46, .47, .44])
base = base * (1 - scuff[..., None]) + metal * scuff[..., None]
dd = np.clip(dust * (.5 + .5 * nz) * 1.1, 0, 1) * (1 - scuff)                              # 下部の埃（角の擦れ部分には乗せない）
dustc = np.array([.43, .38, .30])
base = base * (1 - .6 * dd[..., None]) + dustc * .6 * dd[..., None]
rough = np.clip(.42 + .08 * (1 - aoS) + .04 * dd - .06 * scuff, .35, .5)
metallic = np.clip(.6 + .2 * scuff, .6, .8)
Image.fromarray((np.clip(base, 0, 1) * 255).astype(np.uint8)).save(f'{PRE}_albedo.png')
mr = np.stack([np.full_like(rough, 1.0), rough, metallic], -1); Image.fromarray((mr * 255).astype(np.uint8)).save(f'{PRE}_mr.png')
print('composed', PRE)
