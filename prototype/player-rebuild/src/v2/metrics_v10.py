"""R6 と v2 の比較: (1)パーツ別輪郭IoU(原画マスクは床影除去版 src/v2/masks) (2)claly基準のエッジ比/局所std比。
python -I metrics_v2.py <repo> → output/iou_round10.json, output/clay_metrics_round10.json"""
import sys, json, numpy as np, cv2
B = sys.argv[1]
sys.path.insert(0, f'{B}/src')
RG = {
 'front': {'head': [(430, 690, 255, 480)], 'chest': [(350, 770, 480, 960)], 'shoulder_upperarm': [(20, 360, 480, 850), (760, 1100, 480, 850)], 'forearm': [(20, 360, 850, 1070), (760, 1100, 850, 1070)],
           'hand': [(20, 360, 1070, 1290), (760, 1100, 1070, 1290)], 'pelvis': [(340, 780, 960, 1100)], 'thigh': [(240, 880, 1100, 1480)], 'shin': [(240, 880, 1480, 1990)], 'foot': [(200, 920, 1990, 2115)]},
 'back': {'head': [(430, 690, 255, 480)], 'pack': [(350, 770, 400, 960)], 'shoulder_upperarm': [(20, 360, 480, 850), (760, 1100, 480, 850)], 'forearm': [(20, 360, 850, 1070), (760, 1100, 850, 1070)],
          'hand': [(20, 360, 1070, 1290), (760, 1100, 1070, 1290)], 'pelvis': [(340, 780, 960, 1100)], 'thigh': [(240, 880, 1100, 1480)], 'shin': [(240, 880, 1480, 1990)], 'foot': [(200, 920, 1990, 2115)]},
 'right': {'head': [(430, 730, 236, 480)], 'pack': [(235, 400, 370, 900)], 'torso': [(400, 810, 480, 960)], 'pelvis': [(380, 780, 960, 1190)], 'thigh': [(380, 780, 1190, 1500)], 'shin': [(380, 780, 1500, 1990)], 'foot': [(380, 800, 1990, 2115)]},
 'left': {'head': [(390, 690, 236, 480)], 'pack': [(720, 890, 370, 900)], 'torso': [(310, 720, 480, 960)], 'pelvis': [(340, 740, 960, 1190)], 'thigh': [(340, 740, 1190, 1500)], 'shin': [(340, 740, 1500, 1990)], 'foot': [(330, 750, 1990, 2115)]}}
lum = lambda a: a[..., 0] * .2126 + a[..., 1] * .7152 + a[..., 2] * .0722
def sobel(g):
    p = np.pad(g, 1, mode='edge')
    gx = (p[:-2, 2:] + 2 * p[1:-1, 2:] + p[2:, 2:]) - (p[:-2, :-2] + 2 * p[1:-1, :-2] + p[2:, :-2]); gy = (p[2:, :-2] + 2 * p[2:, 1:-1] + p[2:, 2:]) - (p[:-2, :-2] + 2 * p[:-2, 1:-1] + p[:-2, 2:]); return np.hypot(gx, gy) / 4
def blur(g): return cv2.GaussianBlur(g, (3, 3), 0)
def localstd(g, m, s=32):
    v = [g[y:y + s, x:x + s].std() for y in range(0, g.shape[0] - s, s) for x in range(0, g.shape[1] - s, s) if m[y:y + s, x:x + s].mean() > 0.95]
    return float(np.mean(v)) if v else None
def box(shape, boxes):
    m = np.zeros(shape, bool)
    for x0, x1, y0, y1 in boxes: m[y0:y1, x0:x1] = True
    return m
SETS = {'R6': (f'{B}/renders/_raw', f'{B}/renders/r6'), 'R9': (f'{B}/src/v2/r9_renders/_raw', f'{B}/src/v2/r9_renders'), 'v10': (f'{B}/renders/'+sys.argv[2]+'/_raw', f'{B}/renders/'+sys.argv[2])}
iou = {k: {} for k in SETS}; cm = {k: {} for k in SETS}
for v, regs in RG.items():
    ref = cv2.imread(f'{B}/input/{v}.png').astype(np.float32)[..., ::-1] / 255; rg = lum(ref); rm = cv2.imread(f'{B}/src/v2/masks/{v}.png', 0) > 0
    es = sobel(blur(rg))
    for k, (raw, rd) in SETS.items():
        rp = f'{raw}/{v}_clay_raw.png'
        a = cv2.imread(rp, cv2.IMREAD_UNCHANGED); wm = a[..., 3] > 128; clay = lum(cv2.imread(f'{rd}/{v}_clay.png').astype(np.float32)[..., ::-1] / 255); ec = sobel(blur(clay))
        iou[k][v] = {}; cm[k][v] = {}
        for r, bx in regs.items():
            bm = box(rm.shape, bx); A_ = rm & bm; C_ = wm & bm
            iou[k][v][r] = round(float((A_ & C_).sum() / max((A_ | C_).sum(), 1)), 3)
            ai = cv2.erode(A_.astype(np.uint8), np.ones((13, 13), np.uint8)) > 0; ci = cv2.erode(C_.astype(np.uint8), np.ones((13, 13), np.uint8)) > 0
            e0 = float((es[ai] > 0.05).mean()) if ai.any() else None; e1 = float((ec[ci] > 0.05).mean()) if ci.any() else None
            l0 = localstd(rg, ai); l1 = localstd(clay, ci)
            cm[k][v][r] = {'edge_ref': e0, 'edge_clay': e1, 'edge_ratio': (e1 / e0 if e0 and e1 is not None else None), 'lstd_ref': l0, 'lstd_clay': l1, 'lstd_ratio': (l1 / l0 if l0 and l1 else None)}
        iou[k][v]['_whole'] = round(float((rm & wm).sum() / (rm | wm).sum()), 3)
json.dump(iou, open(f'{B}/output/'+(sys.argv[3] if len(sys.argv)>3 else '')+'iou_round10.json', 'w'), indent=1, ensure_ascii=False); json.dump(cm, open(f'{B}/output/clay_metrics_round10.json', 'w'), indent=1)
for k in SETS:
    e = [x['edge_ratio'] for v in cm[k].values() for x in v.values() if x['edge_ratio']]; l = [x['lstd_ratio'] for v in cm[k].values() for x in v.values() if x['lstd_ratio']]
    print(k, 'edge_ratio mean', round(np.mean(e), 3), 'lstd_ratio mean', round(np.mean(l), 3), 'whole IoU', {v: iou[k][v]['_whole'] for v in iou[k]})
for v in RG:
    print(v, {r: (iou['R6'][v][r], iou['R9'][v][r], iou['v10'][v][r]) for r in RG[v]})
