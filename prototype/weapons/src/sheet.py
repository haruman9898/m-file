"""python -I sheet.py : compare_weapons_round2.png と outline_sheet.png"""
import cv2, numpy as np, os
R = 'renders'
def load(p, w):
    im = cv2.imread(p); H = 450; s = min(w / im.shape[1], H / im.shape[0]); im = cv2.resize(im, (int(im.shape[1] * s), int(im.shape[0] * s)), interpolation=cv2.INTER_AREA)
    c = np.zeros((H, w, 3), np.uint8); c[:] = im[2, 2]; y0 = (H - im.shape[0]) // 2; x0 = (w - im.shape[1]) // 2; c[y0:y0 + im.shape[0], x0:x0 + im.shape[1]] = im; return c
def lab(im, t):
    im = im.copy(); cv2.rectangle(im, (0, 0), (im.shape[1], 22), (30, 30, 30), -1); cv2.putText(im, t, (6, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA); return im
rows = []
for g in ('assault', 'sniper'):
    W = 600
    a = lab(load(f'{R}/{g}_right_mat.png', W), f'{g} side(right) mat'); b = lab(load(f'{R}/{g}_q34f_mat.png', W), f'{g} oblique front'); c = lab(load(f'{R}/{g}_top_mat.png', W), f'{g} top')
    d = lab(load(f'{R}/{g}_right_clay.png', W), 'clay side'); e = lab(load(f'{R}/{g}_q34b_dusk.png', W), 'dusk oblique back'); f = lab(load(f'{R}/{g}_front_mat.png', W), 'front (muzzle)')
    h = min(x.shape[0] for x in (a, b, c, d, e, f)); rows.append(np.vstack([np.hstack([x[:h] for x in (a, b, c)]), np.hstack([x[:h] for x in (d, e, f)])]))
cv2.imwrite(f'{R}/compare_weapons_round2.png', np.vstack(rows))
# 輪郭(寸法表)と重ね
ov = []
for g in ('assault', 'sniper'):
    row = []
    for v, rv in (('side', 'right'), ('top', 'top'), ('front', 'front')):
        m = cv2.imread(f'input/{g}_{v}_mask.png', 0) > 0; im = cv2.imread(f'{R}/{g}_{rv}_mask.png').astype(int); r = ~((im[..., 1] < 70) & (im[..., 0] > 140) & (im[..., 2] > 140))
        if v == 'side': r = r[:, ::-1]
        def crop(x):
            ys, xs = np.where(x); return x[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        a, b = crop(m), crop(r); H = max(a.shape[0], b.shape[0]) + 10; Wd = max(a.shape[1], b.shape[1]) + 10
        canvas = np.full((H, Wd, 3), 255, np.uint8)
        def put(x, col):
            y0 = (H - x.shape[0]) // 2; x0 = (Wd - x.shape[1]) // 2; sub = canvas[y0:y0 + x.shape[0], x0:x0 + x.shape[1]]; sub[x & (sub.sum(2) == 765)] = col; return sub
        put(a, (255, 160, 80)); sub = put(b, (60, 60, 230))   # 青=寸法表輪郭, 赤=モデル。重なりは後色
        both = np.zeros((H, Wd), bool)
        A = np.zeros((H, Wd), bool); B = np.zeros((H, Wd), bool)
        y0 = (H - a.shape[0]) // 2; x0 = (Wd - a.shape[1]) // 2; A[y0:y0 + a.shape[0], x0:x0 + a.shape[1]] = a
        y0 = (H - b.shape[0]) // 2; x0 = (Wd - b.shape[1]) // 2; B[y0:y0 + b.shape[0], x0:x0 + b.shape[1]] = b
        canvas[A & B] = (150, 150, 150); canvas[A & ~B] = (255, 160, 80); canvas[~A & B] = (60, 60, 230)
        s = 0.32 if v != 'front' else 0.9; canvas = cv2.resize(canvas, (max(1, int(canvas.shape[1] * s)), max(1, int(canvas.shape[0] * s))), interpolation=cv2.INTER_NEAREST)
        row.append(lab(canvas, f'{g} {v}'))
    hh = max(x.shape[0] for x in row); row = [cv2.copyMakeBorder(x, 0, hh - x.shape[0], 0, 0, cv2.BORDER_CONSTANT, value=(255, 255, 255)) for x in row]; ov.append(np.hstack(row))
wmax = max(x.shape[1] for x in ov); ov = [cv2.copyMakeBorder(x, 0, 0, 0, wmax - x.shape[1], cv2.BORDER_CONSTANT, value=(255, 255, 255)) for x in ov]
out = np.vstack(ov); cv2.putText(out, 'blue=spec outline only, red=model only, gray=overlap', (10, out.shape[0]-8), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0,0,0), 1, cv2.LINE_AA); cv2.imwrite(f'{R}/outline_overlay_round2.png', out)
