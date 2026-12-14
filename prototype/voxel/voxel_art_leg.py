"""ガルムの脚を「ボクセルアート」として手組みする（色ブロック・平面・ハザード縞）。写真テクスチャは使わない。
出力: game/models/voxel-upper-leg-a.js / voxel-lower-leg-a.js（既存のローダーと同じ形式）。実行: python3 voxel_art_leg.py"""
import json, zlib, base64, os, numpy as np
ROOT = os.path.join(os.path.dirname(__file__), '..', '..', 'game', 'models'); V = 0.45   # 1ボクセル = 0.45ゲーム単位
PAL = dict(iron=(58, 64, 72), dark=(30, 33, 38), mid=(92, 101, 112), light=(150, 160, 170), steel=(190, 198, 205), yellow=(226, 170, 40), black=(22, 22, 24), red=(190, 70, 30), glow=(255, 120, 40))
class G:
    def __init__(s, real, scale):   # real=(x,y,z)実寸, scale=ゲームでのメッシュ倍率
        s.dims = tuple(int(np.ceil(r / V)) + 4 for r in real); s.real = real; s.scale = scale
        nx, ny, nz = s.dims; ax = [(np.arange(n) + 0.5 - n / 2) * V for n in (nx, ny, nz)]
        s.Z, s.Y, s.X = np.meshgrid(ax[2], ax[1], ax[0], indexing='ij')   # [z,y,x]、中心原点の実寸座標
        s.col = np.zeros((nz, ny, nx, 3), np.uint8); s.occ = np.zeros((nz, ny, nx), bool); s.em = np.zeros_like(s.occ)
    def put(s, m, c, em=False):
        s.occ |= m; s.col[m] = PAL[c] if isinstance(c, str) else c
        if em: s.em |= m
    def box(s, cx, cy, cz, hx, hy, hz, c, em=False): s.put((abs(s.X - cx) <= hx) & (abs(s.Y - cy) <= hy) & (abs(s.Z - cz) <= hz), c, em)
    def cylx(s, cy, cz, r, hx, c, cx=0, em=False): s.put((abs(s.X - cx) <= hx) & ((s.Y - cy) ** 2 + (s.Z - cz) ** 2 <= r * r), c, em)
    def cyly(s, cx, cz, r, y0, y1, c): s.put((s.Y >= y0) & (s.Y <= y1) & ((s.X - cx) ** 2 + (s.Z - cz) ** 2 <= r * r), c)
    def hazard(s, m, w=1.5):
        st = (np.floor((s.X + s.Y) / w).astype(int) % 2 == 0); s.col[m & st] = PAL['yellow']; s.col[m & ~st] = PAL['black']
    def save(s, name, ox=0.0):
        nz, ny, nx = s.occ.shape; occ = s.occ
        def blur(a, r):
            for ax in range(3):
                c = np.cumsum(np.pad(a, [(r + 1, r) if i == ax else (0, 0) for i in range(3)]), axis=ax); n = a.shape[ax]
                a = (np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), axis=ax) - np.take(c, np.arange(0, n), axis=ax)) / (2 * r + 1)
            return a
        bl = blur(occ.astype(float), 1); gz, gy, gx = np.gradient(bl); nr = -np.stack([gx, gy, gz], -1); ln = np.linalg.norm(nr, axis=-1, keepdims=True); nr = np.where(ln > 1e-6, nr / np.maximum(ln, 1e-6), 0)
        ao = 1 - np.clip((blur(occ.astype(float), 2) - 0.35) * 1.6, 0, 0.6)
        alb = np.zeros((nz, ny, nx, 4), np.uint8); alb[..., :3] = s.col; alb[..., 3] = np.where(occ, np.where(s.em, 250, 255), 0)
        nao = np.zeros_like(alb); nao[..., :3] = np.clip((nr * .5 + .5) * 255, 0, 255); nao[..., 3] = np.clip(ao * 255, 0, 255)
        sx, sy, sz = s.scale; half = np.array([nx, ny, nz]) * V / 2; sc = np.array(s.scale)
        meta = dict(name=name, dims=[nx, ny, nz], bmin=[float(-half[i] / sc[i]) for i in range(3)], bmax=[float(half[i] / sc[i]) for i in range(3)], voxels=int(occ.sum()))
        z = base64.b64encode(zlib.compress(alb.tobytes() + nao.tobytes(), 9)).decode()
        open(os.path.join(ROOT, f'voxel-{name}-a.js'), 'w').write('export const META=' + json.dumps(meta) + ';\nexport default "' + z + '";\n'); print(name, (nx, ny, nz), int(occ.sum()), len(z))
def joint(g, cy, r, hx=4.6):     # 関節ディスク：暗い縁・中間リング・明るいハブ・ボルト
    g.cylx(cy, 0, r, hx, 'dark'); g.cylx(cy, 0, r - 1.0, hx + .3, 'mid'); g.cylx(cy, 0, r * 0.45, hx + .6, 'light')
    for k in range(6):
        a = k * np.pi / 3; g.cylx(cy + np.sin(a) * r * .72, np.cos(a) * r * .72, 0.55, hx + .8, 'steel')
# ---- 上腿：メッシュ中心から ヒップ +11.9 / ひざ -11.9、全長 35。 ----
u = G((9.6, 36, 15.0), (35, 35, 35))
u.box(0, 0, 0, 3.7, 12.5, 4.6, 'iron')                                             # 本体
u.box(0, 1.5, 5.5, 3.9, 9.5, 1.4, 'mid'); u.box(0, 1.5, 6.9, 3.5, 8.8, .5, 'light')  # 前面装甲
m = (abs(u.X) <= 3.9) & (abs(u.Y + 4.2) <= 2.2) & (abs(u.Z - 5.5) <= 1.5); u.hazard(m)   # ハザード帯
u.box(0, 1, -5.6, 3.8, 9, 1.2, 'mid'); u.box(0, 1, -6.8, 3.4, 8, .45, 'iron')    # 背面装甲
u.cyly(4.4, 1.8, 1.1, -9.5, 8.5, 'steel'); u.cyly(4.4, 1.8, 1.7, 0.5, 8.5, 'dark')   # ピストンとスリーブ
u.box(0, 12.6, 0, 3.2, 1.0, 3.0, 'red', em=False)                                  # 上部の差し色
joint(u, 11.9, 6.2); joint(u, -11.9, 6.6)
u.save('upper-leg')
# ---- 下腿：ひざ +12.9 / 足先 -19、全長 38 ----
l = G((10.8, 38.4, 19.0), (38, 38, 38))
for y in np.arange(-14, 12.5, 0.45):                                                # 先細りのすね
    t = (y + 14) / 26.5; hx = 3.0 + 1.2 * t; hz = 3.4 + 1.3 * t; l.box(0, y, 0, hx, .25, hz, 'iron')
l.box(0, 0, 5.0, 3.6, 9.5, 1.3, 'mid'); l.box(0, 0, 6.2, 3.2, 8.8, .5, 'light')   # 前面装甲
m = (abs(l.X) <= 3.7) & (abs(l.Y + 9) <= 2.0) & (abs(l.Z - 5.0) <= 1.4); l.hazard(m)
l.box(0, 0, -5.0, 3.5, 9, 1.2, 'mid')
joint(l, 12.9, 6.3); joint(l, -13.6, 4.2, 4.2)
l.box(0, -17.2, 0.5, 5.4, 1.6, 8.5, 'dark'); l.box(0, -15.6, 0.5, 4.8, .9, 7.0, 'mid')   # 足
l.box(0, -18.3, 1.8, 5.6, .7, 9.0, 'black')                                          # ゴム底
for x in (-3.0, 0, 3.0): l.box(x, -17.6, 8.6, 1.0, 1.2, 2.2, 'steel')                 # つま先の爪
l.save('lower-leg')
