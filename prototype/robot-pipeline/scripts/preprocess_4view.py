#!/usr/bin/env python3
"""4面図1枚 -> front/right/back/left の正方形画像（中間グレー背景・同一縮尺・足底揃え）。要 numpy, Pillow。"""
import argparse, os, numpy as np
from PIL import Image, ImageDraw, ImageFilter

def remove_grid(a, bg_min, k=3):
    """上下(左右)の k 画素が両方とも背景の細い線だけを消す。機体の内側は変えない。"""
    out = a.astype(np.int16)
    for axis in (0, 1, 0, 1):
        up, dn = np.roll(out, k, axis), np.roll(out, -k, axis)
        lum = out.mean(2)
        bg = lambda x: (x.mean(2) >= bg_min) & (x.max(2) - x.min(2) <= 20)
        light_line = (lum > 140) | (out[..., 0] - out[..., 1] > 30)
        hit = bg(up) & bg(dn) & ~bg(out) & light_line
        out[hit] = (up[hit] + dn[hit]) // 2
    return out.astype(np.uint8)

def foreground(a, tol, hole_area):
    """推定背景より tol 以上暗くないの画素を、外周からの塗りつぶしと大きな閉領域で除く。"""
    lum = a.astype(np.float32).mean(2); H, W = lum.shape
    y, x = np.mgrid[0:H, 0:W]; x = x / W - 0.5; y = y / H - 0.5
    B = np.stack([x**i * y**j for i in range(5) for j in range(5 - i)], -1)   # 背景の明暗むら(4次曲面)
    use = lum > 215
    for _ in range(8):
        c = np.linalg.lstsq(B[use][::7], lum[use][::7], rcond=None)[0]
        res = lum - B @ c
        use = (res > -tol) & (res < 12)
    near = res > -tol
    m = Image.fromarray(np.pad(np.where(near, 255, 0), 1, constant_values=255).astype(np.uint8)).copy()
    ImageDraw.floodfill(m, (0, 0), 128)
    while True:                                   # 脚の間などの閉じた背景
        arr = np.array(m); left = np.argwhere(arr == 255)
        if len(left) == 0: break
        y, x = left[0]
        ImageDraw.floodfill(m, (int(x), int(y)), 60)
        region = (np.array(m) == 60)
        keep = 100 if region.sum() >= hole_area else 200
        m = Image.fromarray(np.where(region, keep, np.array(m)).astype(np.uint8)).copy()
    arr = np.array(m)[1:-1, 1:-1]
    fg = Image.fromarray(np.where((arr == 128) | (arr == 100), 0, 255).astype(np.uint8))
    return fg.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(5))     # 残った細線を除去

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--input", required=True); p.add_argument("--outdir", required=True)
    p.add_argument("--splits", default="0.031,0.292,0.505,0.756,0.969", help="4面の境界（幅の割合）")
    p.add_argument("--crop-y", default="0.059,0.935", help="上下の使用範囲（文字を除く）")
    p.add_argument("--bg-min", type=float, default=226); p.add_argument("--tol", type=float, default=7)
    p.add_argument("--hole-area", type=int, default=250)
    p.add_argument("--gray", type=int, default=128); p.add_argument("--size", type=int, default=1536)
    p.add_argument("--margin", type=float, default=0.05)
    o = p.parse_args(); os.makedirs(o.outdir, exist_ok=True)
    src = np.array(Image.open(o.input).convert("RGB"))
    a = remove_grid(src, o.bg_min)
    H, W, _ = a.shape
    xs = [int(float(v) * W) for v in o.splits.split(",")]
    y0, y1 = [int(float(v) * H) for v in o.crop_y.split(",")]
    views = []
    for i, name in enumerate(["front", "right", "back", "left"]):
        cell = a[y0:y1, xs[i] + 4:xs[i + 1] - 4]
        fg = foreground(cell, o.tol, o.hole_area)
        box = fg.getbbox()
        views.append((name, Image.fromarray(cell).crop(box), fg.crop(box)))
    big = max(max(v[1].size) for v in views)
    s = o.size * (1 - 2 * o.margin) / big
    base = o.size - int(o.size * o.margin)
    for name, im, fg in views:
        wh = (round(im.width * s), round(im.height * s))
        canvas = Image.new("RGB", (o.size, o.size), (o.gray,) * 3)
        canvas.paste(im.resize(wh, Image.LANCZOS), ((o.size - wh[0]) // 2, base - wh[1]),
                     fg.resize(wh, Image.LANCZOS))
        canvas.save(os.path.join(o.outdir, name + ".png"))
        print(name, im.size, "->", wh)
    sheet = Image.new("RGB", (o.size * 4, o.size))
    for i, (name, *_) in enumerate(views):
        sheet.paste(Image.open(os.path.join(o.outdir, name + ".png")), (i * o.size, 0))
    sheet.resize((2400, 600)).save(os.path.join(o.outdir, "check_sheet.png"))

if __name__ == "__main__":
    main()
