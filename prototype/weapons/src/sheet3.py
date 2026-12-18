"""python -I sheet.py : compare_weapons_round3.png と outline_sheet.png"""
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
cv2.imwrite(f'{R}/compare_weapons_round3.png', np.vstack(rows))
