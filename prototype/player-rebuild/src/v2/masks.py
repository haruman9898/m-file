"""床の影を除いた原画マスクを作る。実行: python -I masks.py <repo_dir>  → src/v2/masks/<view>.png (0/255)
方法: 輝度<0.45(影を除外) → 閉処理 → 穴埋め → 最大連結成分。原画の画素は「領域」だけに使う。"""
import sys, os, numpy as np, cv2
B = sys.argv[1]; os.makedirs(f'{B}/src/v2/masks', exist_ok=True)
for v in ['front', 'right', 'back', 'left']:
    a = cv2.imread(f'{B}/input/{v}.png').astype(np.float32)[..., ::-1] / 255
    L = a @ np.array([.2126, .7152, .0722], np.float32)
    m = (L < 0.45).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    # 穴埋め
    ff = m.copy(); h, w = m.shape; mm = np.zeros((h + 2, w + 2), np.uint8); cv2.floodFill(ff, mm, (0, 0), 2)
    m = ((ff != 2)).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    k = 1 + int(np.argmax(st[1:, 4])); m = (lab == k).astype(np.uint8)
    # 床の影が残る可能性のある足元: 足裏ライン(最下行)を超える行は切る
    ys = np.where(m.any(1))[0]; print(v, 'bbox rows', ys.min(), ys.max(), 'cols', np.where(m.any(0))[0].min(), np.where(m.any(0))[0].max(), 'area', int(m.sum()))
    cv2.imwrite(f'{B}/src/v2/masks/{v}.png', m * 255)
