"""隙間・重なり確認: (1) 継ぎ目ごとのZ/形状の重なり量 (2) 組み立てシルエットの行ごとの連続・連結成分数"""
import sys, json
from preview import *
MODE = sys.argv[1]; P = load(MODE); R = {}
zr = lambda n: (float(P[n][0][:, 2].min()), float(P[n][0][:, 2].max()))
pairs = [('head', 'torso', 'head下端 vs 胴体上端'), ('torso', 'pelvis', '胴体下端 vs 骨盤上端'), ('upperarm_L', 'forearm_L', '上腕下端 vs 前腕上端'), ('forearm_L', 'hand_L', '前腕下端 vs 手上端'),
         ('pelvis', 'thigh_L', '骨盤下端 vs 大腿上端'), ('thigh_L', 'shin_L', '大腿下端 vs 脛上端'), ('shin_L', 'foot_L', '脛下端 vs 足上端')]
ov = {}
for a, b, lab in pairs:
    za = zr(a); zb = zr(b)
    # 上側パーツの下端 - 下側パーツの上端 = 重なり量(正=重なる)
    up, lo = (a, b) if za[1] >= zb[1] else (b, a)
    ov[lab] = round(zr(lo)[1] - zr(up)[0], 4)
# 腕上端が胴体内か: 腕上端頂点のx,y,z が胴体のバウンディング内かつ胴体断面内(シルエット上)
V, F, C = merged(P)
R['overlap_m'] = ov
tv = P['torso'][0]; ua = P['upperarm_L'][0]; top = ua[ua[:, 2] > ua[:, 2].max() - 0.01]
R['arm_top_center'] = [round(float(x), 3) for x in top.mean(0)]; R['torso_bbox'] = [list(map(lambda x: round(float(x), 3), tv.min(0))), list(map(lambda x: round(float(x), 3), tv.max(0)))]
# シルエット連続性
def comps(m):
    lab = np.zeros(m.shape, int); n = 0
    for y, x in zip(*np.where(m)):
        if lab[y, x]: continue
        n += 1; st = [(y, x)]; lab[y, x] = n
        while st:
            cy, cx = st.pop()
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ny, nx = cy + dy, cx + dx
                if 0 <= ny < m.shape[0] and 0 <= nx < m.shape[1] and m[ny, nx] and not lab[ny, nx]: lab[ny, nx] = n; st.append((ny, nx))
    return n
sil_r = {}
for vi, (a, b) in enumerate(FR['P']):
    box = (a, 90, b, 1350); s = sil(V, F, vi, box); rows = np.where(s.any(1))[0]
    empty = [int(r) for r in range(rows[0], rows[-1] + 1) if not s[r].any()]
    sil_r[['front', 'right', 'back', 'left'][vi]] = dict(empty_rows_between_top_and_sole=len(empty), components=comps(s[::2, ::2]))
R['silhouette'] = sil_r
json.dump(R, open(f'{WORK}/gaps_{MODE}.json', 'w'), ensure_ascii=False, indent=1); print(json.dumps(R, ensure_ascii=False))
