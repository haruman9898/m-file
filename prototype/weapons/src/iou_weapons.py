"""輪郭図(寸法表から作成)と clay レンダの輪郭の重なり。bbox中心で位置合わせ。python -I iou_weapons.py <rendersdir> <out.json>"""
import sys, json, cv2, numpy as np
D = sys.argv[1]; out = {}
for g in ('assault', 'sniper'):
    out[g] = {}
    for v, rv in (('side', 'right'), ('top', 'top'), ('front', 'front')):
        m = cv2.imread(f'input/{g}_{v}_mask.png', 0) > 0
        im = cv2.imread(f'{D}/{g}_{rv}_mask.png').astype(int); r = ~((im[..., 1] < 70) & (im[..., 0] > 140) & (im[..., 2] > 140))
        if v == 'side': r = r[:, ::-1]
        def crop(x):
            ys, xs = np.where(x); return x[ys.min():ys.max() + 1, xs.min():xs.max() + 1], (xs.max() - xs.min() + 1, ys.max() - ys.min() + 1)
        a, sa = crop(m); b, sb = crop(r); H = max(a.shape[0], b.shape[0]); Wd = max(a.shape[1], b.shape[1])
        A = np.zeros((H, Wd), bool); B = np.zeros((H, Wd), bool); A[:a.shape[0], :a.shape[1]] = a; B[:b.shape[0], :b.shape[1]] = b
        # 中心合わせ
        def put(x, hh, ww):
            C = np.zeros((H, Wd), bool); C[(H - hh) // 2:(H - hh) // 2 + hh, (Wd - ww) // 2:(Wd - ww) // 2 + ww] = x[:hh, :ww]; return C
        A = put(a, *a.shape); B = put(b, *b.shape)
        out[g][v] = {'iou': round(float((A & B).sum() / (A | B).sum()), 3), 'outline_px': list(map(int, sa)), 'model_px': list(map(int, sb)), 'area_ratio': round(float(B.sum() / A.sum()), 3)}
json.dump(out, open(sys.argv[2], 'w'), indent=1); print(json.dumps(out))
