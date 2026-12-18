"""全体シルエットIoU(新マスク対レンダalpha)。python -I iou_whole.py <repo> <raw_dir> <suffix: clay|mat>"""
import sys, numpy as np, cv2
B, D, sfx = sys.argv[1:4]
for v in ['front', 'right', 'back', 'left']:
    m = cv2.imread(f"{B}/src/v2/masks/{v}.png", 0) > 0
    a = cv2.imread(f'{D}/{v}_{sfx}_raw.png', cv2.IMREAD_UNCHANGED)[..., 3] > 128
    if a.shape != m.shape: a = cv2.resize(a.astype(np.uint8), (m.shape[1], m.shape[0]), interpolation=cv2.INTER_NEAREST) > 0
    print(v, round(float((m & a).sum() / (m | a).sum()), 3))
