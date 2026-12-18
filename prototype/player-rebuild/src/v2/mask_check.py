import sys, numpy as np, cv2, json
B = sys.argv[1]; out = {}
for v in ['front','right','back','left']:
    a = cv2.imread(f'{B}/input/{v}.png').astype(np.float32)[..., ::-1] / 255
    L = a @ np.array([.2126,.7152,.0722], np.float32)
    sat = a.max(2) - a.min(2)
    for th in (0.45, 0.58):
        m = (L < th).astype(np.uint8)
        n, lab, st, _ = cv2.connectedComponentsWithStats(m)
        big = [(int(st[i,0]),int(st[i,1]),int(st[i,2]),int(st[i,3]),int(st[i,4])) for i in range(1,n) if st[i,4] > 3000]
        out[f'{v}_{th}'] = big
    # 背景輝度の列/行プロファイル: 足元の影
    m = L < 0.58
    rows = np.where(m.any(1))[0]; cols = np.where(m.any(0))[0]
    out[v+'_bbox'] = [int(cols.min()), int(cols.max()), int(rows.min()), int(rows.max())]
    # 床影: 下部領域(y>1990)で輝度0.45-0.75の帯
    sh = ((L > 0.45) & (L < 0.72))[2000:2150]
    out[v+'_shadowish_px_below_y2000'] = int(sh.sum())
for k, x in out.items(): print(k, x)
