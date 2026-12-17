"""原画マスク vs レンダ(alpha)の輪郭オーバーレイと領域別IoU。実行: python3 overlay.py [round]
領域箱は参照px。出力: renders/overlay_<view>.png (赤=レンダのみ, 青=原画のみ, 灰=一致), output/iou_round<N>.json"""
import sys, json, os, numpy as np
from PIL import Image
RND = sys.argv[1] if len(sys.argv) > 1 else '4'
B = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
def lum(a): return 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]
def dil(m, n):
    for _ in range(n):
        p = np.pad(m, 1); m = p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:] | m
    return m
def ero(m, n): return ~dil(~m, n)
def refmask(a): return ero(dil(lum(a) < 0.58, 3), 3)
RG = {
 'front': {'head': [(430, 690, 255, 480)], 'chest': [(350, 770, 480, 960)], 'shoulder_upperarm': [(20, 360, 480, 850), (760, 1100, 480, 850)], 'forearm': [(20, 360, 850, 1070), (760, 1100, 850, 1070)],
           'hand': [(20, 360, 1070, 1290), (760, 1100, 1070, 1290)], 'pelvis': [(340, 780, 960, 1100)], 'thigh': [(240, 880, 1100, 1480)], 'shin': [(240, 880, 1480, 1990)], 'foot': [(200, 920, 1990, 2115)]},
 'back': {'head': [(430, 690, 255, 480)], 'pack': [(350, 770, 400, 960)], 'shoulder_upperarm': [(20, 360, 480, 850), (760, 1100, 480, 850)], 'forearm': [(20, 360, 850, 1070), (760, 1100, 850, 1070)],
          'hand': [(20, 360, 1070, 1290), (760, 1100, 1070, 1290)], 'pelvis': [(340, 780, 960, 1100)], 'thigh': [(240, 880, 1100, 1480)], 'shin': [(240, 880, 1480, 1990)], 'foot': [(200, 920, 1990, 2115)]},
 'right': {'head': [(430, 730, 236, 480)], 'pack': [(235, 400, 370, 900)], 'torso': [(400, 810, 480, 960)], 'pelvis': [(380, 780, 960, 1190)], 'thigh': [(380, 780, 1190, 1500)], 'shin': [(380, 780, 1500, 1990)], 'foot': [(380, 800, 1990, 2115)]},
 'left': {'head': [(390, 690, 236, 480)], 'pack': [(720, 890, 370, 900)], 'torso': [(310, 720, 480, 960)], 'pelvis': [(340, 740, 960, 1190)], 'thigh': [(340, 740, 1190, 1500)], 'shin': [(340, 740, 1500, 1990)], 'foot': [(330, 750, 1990, 2115)]},
}
res = {}
for v, regs in RG.items():
    ra = np.asarray(Image.open(f'{B}/input/{v}.png').convert('RGB')).astype(float) / 255; rm = refmask(ra)
    rp = f'{B}/renders/_raw/{v}_mat_raw.png'
    if not os.path.exists(rp): continue
    wm = np.asarray(Image.open(rp).convert('RGBA'))[..., 3] > 128
    both = rm & wm; ov = np.zeros(ra.shape, float); g = (ra.mean(2) * 0.5 + 0.35)
    ov[:] = g[..., None]; ov[wm & ~rm] = (0.95, 0.15, 0.1); ov[rm & ~wm] = (0.1, 0.35, 0.95)
    Image.fromarray((ov * 255).astype(np.uint8)).save(f'{B}/renders/overlay_{v}.png')
    res[v] = {}
    for r, boxes in regs.items():
        bm = np.zeros_like(rm)
        for x0, x1, y0, y1 in boxes: bm[y0:y1, x0:x1] = True
        a = rm & bm; b = wm & bm; res[v][r] = {'iou': round(float((a & b).sum() / max((a | b).sum(), 1)), 3), 'ref_px': int(a.sum()), 'render_px': int(b.sum()), 'size_ratio': round(float(b.sum() / max(a.sum(), 1)), 2)}
    print(v, {k: (x['iou'], x['size_ratio']) for k, x in res[v].items()})
json.dump(res, open(f'{B}/output/iou_round{RND}.json', 'w'), indent=1)
