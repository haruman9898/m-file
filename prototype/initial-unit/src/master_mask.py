"""master_fullbody.jpg から前景マスク(numpy+PIL)。メディアンで格子線を消し、隣接画素差が小さい経路で外側から塗り、塗れなかった所を前景にする。"""
import numpy as np, os, sys
from PIL import Image, ImageFilter
os.makedirs('work', exist_ok=True)
T = float(sys.argv[1]) if len(sys.argv) > 1 else 5
im = Image.open('ref/master_fullbody.jpg').convert('RGB')
med = im.filter(ImageFilter.MedianFilter(7))
a = np.array(med).astype(np.float32); H, W, _ = a.shape
def close(p, q): return np.abs(p - q).max(-1) <= T
# 4近傍の接続可否
cR = np.zeros((H, W), bool); cR[:, :-1] = close(a[:, :-1], a[:, 1:])   # (y,x)->(y,x+1)
cD = np.zeros((H, W), bool); cD[:-1] = close(a[:-1], a[1:])            # (y,x)->(y+1,x)
vis = np.zeros((H, W), bool); vis[0, :] = vis[-1, :] = True; vis[:, 0] = vis[:, -1] = True
vis[1360:, :] = True   # ラベル行は背景扱い
while True:
    nv = vis.copy()
    nv[:, 1:] |= vis[:, :-1] & cR[:, :-1]; nv[:, :-1] |= vis[:, 1:] & cR[:, :-1]
    nv[1:] |= vis[:-1] & cD[:-1]; nv[:-1] |= vis[1:] & cD[:-1]
    if (nv == vis).all(): break
    vis = nv
fg = ~vis
def mf(m,k,mode):
    return np.array(Image.fromarray((m*255).astype(np.uint8)).filter(mode(k)))>127
fg = mf(mf(fg,5,ImageFilter.MinFilter),5,ImageFilter.MaxFilter)          # 開く: 細線除去
fg = mf(mf(fg,9,ImageFilter.MaxFilter),9,ImageFilter.MinFilter)          # 閉じる: 小さな切れ込み
# 穴埋め
bgm=~fg; vis=np.zeros_like(fg); vis[0,:]=vis[-1,:]=vis[:,0]=vis[:,-1]=True; vis&=bgm
while True:
    nv=vis.copy(); nv[:,1:]|=vis[:,:-1]; nv[:,:-1]|=vis[:,1:]; nv[1:]|=vis[:-1]; nv[:-1]|=vis[1:]; nv&=bgm
    if (nv==vis).all(): break
    vis=nv
fg=~vis
def runlen(m, axis):
    # 各画素が属する軸方向ランの長さ
    a = m if axis == 1 else m.T
    out = np.zeros(a.shape, np.int32)
    for i in range(a.shape[0]):
        row = a[i]; d = np.diff(np.concatenate(([0], row.astype(np.int8), [0])))
        st = np.where(d == 1)[0]; en = np.where(d == -1)[0]
        for s0, e0 in zip(st, en): out[i, s0:e0] = e0 - s0
    return out if axis == 1 else out.T
hr = runlen(fg, 1); vr = runlen(fg, 0)
lines = ((vr <= 9) & (hr >= 40)) | ((hr <= 9) & (vr >= 40))
fg = fg & ~lines
fg = mf(mf(fg,5,ImageFilter.MinFilter),5,ImageFilter.MaxFilter)
fg[:90] = False; fg[1349:] = False
for xb in (80, 645, 1290, 1932, 2495): fg[:, xb - 6:xb + 7] = False
np.save('work/master_fg.npy', fg)
ov = np.array(im).copy(); e = fg & ~np.pad(fg, 1)[:-2, 1:-1] | fg & ~np.pad(fg, 1)[2:, 1:-1] | fg & ~np.pad(fg, 1)[1:-1, :-2] | fg & ~np.pad(fg, 1)[1:-1, 2:]
ov[e] = (255, 0, 0)
Image.fromarray(ov).save('work/master_overlay.png'); print(fg.mean())
