"""ガルムの脚を「ボクセルアート」として手組みする（色ブロック・平面・ハザード縞）。写真テクスチャは使わない。
出力: game/models/voxel-upper-leg-a.js / voxel-lower-leg-a.js（既存のローダーと同じ形式）。実行: python3 voxel_art_leg.py"""
import json, zlib, base64, os, numpy as np
ROOT = os.path.join(os.path.dirname(__file__), '..', '..', 'game', 'models'); V = 0.45   # 1ボクセル = 0.45ゲーム単位
PAL = dict(iron=(40, 44, 50), dark=(24, 26, 30), mid=(68, 75, 84), light=(112, 121, 132), steel=(168, 176, 186), yellow=(205, 152, 30), black=(16, 16, 18), red=(170, 60, 24), glow=(255, 120, 40))
METAL = {'iron', 'mid', 'light', 'steel'}
class G:
    def __init__(s, real, scale):   # real=(x,y,z)実寸, scale=ゲームでのメッシュ倍率
        s.dims = tuple(int(np.ceil(r / V)) + 4 for r in real); s.real = real; s.scale = scale
        nx, ny, nz = s.dims; ax = [(np.arange(n) + 0.5 - n / 2) * V for n in (nx, ny, nz)]
        s.Z, s.Y, s.X = np.meshgrid(ax[2], ax[1], ax[0], indexing='ij')   # [z,y,x]、中心原点の実寸座標
        s.col = np.zeros((nz, ny, nx, 3), np.uint8); s.occ = np.zeros((nz, ny, nx), bool); s.em = np.zeros_like(s.occ); s.mt = np.zeros_like(s.occ)
    def put(s, m, c, em=False):
        s.occ |= m; s.col[m] = PAL[c] if isinstance(c, str) else c; s.mt[m] = (c in METAL)
        if em: s.em |= m
    def box(s, cx, cy, cz, hx, hy, hz, c, em=False): s.put((abs(s.X - cx) <= hx) & (abs(s.Y - cy) <= hy) & (abs(s.Z - cz) <= hz), c, em)
    def cylx(s, cy, cz, r, hx, c, cx=0, em=False): s.put((abs(s.X - cx) <= hx) & ((s.Y - cy) ** 2 + (s.Z - cz) ** 2 <= r * r), c, em)
    def cyly(s, cx, cz, r, y0, y1, c): s.put((s.Y >= y0) & (s.Y <= y1) & ((s.X - cx) ** 2 + (s.Z - cz) ** 2 <= r * r), c)
    def hazard(s, m, w=1.5):
        st = (np.floor((s.X + s.Y) / w).astype(int) % 2 == 0); s.col[m & st] = PAL['yellow']; s.col[m & ~st] = PAL['black']; s.mt[m] = False
    def save(s, name, ox=0.0):
        nz, ny, nx = s.occ.shape; occ = s.occ
        def blur(a, r):
            for ax in range(3):
                c = np.cumsum(np.pad(a, [(r + 1, r) if i == ax else (0, 0) for i in range(3)]), axis=ax); n = a.shape[ax]
                a = (np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), axis=ax) - np.take(c, np.arange(0, n), axis=ax)) / (2 * r + 1)
            return a
        bl = blur(occ.astype(float), 1); gz, gy, gx = np.gradient(bl); nr = -np.stack([gx, gy, gz], -1); ln = np.linalg.norm(nr, axis=-1, keepdims=True); nr = np.where(ln > 1e-6, nr / np.maximum(ln, 1e-6), 0)
        ao = 1 - np.clip((blur(occ.astype(float), 2) - 0.35) * 1.6, 0, 0.6)
        alb = np.zeros((nz, ny, nx, 4), np.uint8); alb[..., :3] = s.col; alb[..., 3] = np.where(occ, np.where(s.em, 250, np.where(s.mt, 235, 255)), 0)
        nao = np.zeros_like(alb); nao[..., :3] = np.clip((nr * .5 + .5) * 255, 0, 255); nao[..., 3] = np.clip(ao * 255, 0, 255)
        sx, sy, sz = s.scale; half = np.array([nx, ny, nz]) * V / 2; sc = np.array(s.scale)
        meta = dict(name=name, dims=[nx, ny, nz], bmin=[float(-half[i] / sc[i]) for i in range(3)], bmax=[float(half[i] / sc[i]) for i in range(3)], voxels=int(occ.sum()))
        z = base64.b64encode(zlib.compress(alb.tobytes() + nao.tobytes(), 9)).decode()
        open(os.path.join(ROOT, f'voxel-{name}-a.js'), 'w').write('export const META=' + json.dumps(meta) + ';\nexport default "' + z + '";\n'); print(name, (nx, ny, nz), int(occ.sum()), len(z))


def joint(g, cy, r, hx=3.2):   # 関節：両側のクレビス板＋中のディスク＋ハブ＋六角ボルト
    for sx in (-1, 1):
        g.box(sx * (hx + 0.9), cy, 0, 0.9, r + 0.8, r * 0.95, 'iron'); g.box(sx * (hx + 1.9), cy, 0, 0.45, r * 0.55, r * 0.55, 'mid')
        g.cylx(cy, 0, r * 0.38, 0.5, 'steel', cx=sx * (hx + 2.5))
    g.cylx(cy, 0, r, hx, 'dark'); g.cylx(cy, 0, r - 1.2, hx - 0.3, 'iron'); g.cylx(cy, 0, r * 0.5, hx + 0.2, 'mid')
    for k in range(8):
        a = k * np.pi / 4; g.cylx(cy + np.sin(a) * r * .78, np.cos(a) * r * .78, 0.5, hx + 0.1, 'light')
def seg(g, ys, zc, hz, hx, c, edge='light'):    # 分割装甲：各セグメントの上縁にハイライト列
    for (y0, y1) in ys:
        g.box(0, (y0 + y1) / 2, zc, hx, (y1 - y0) / 2, hz, c); g.box(0, y1 - 0.25, zc + np.sign(zc) * hz * .5, hx, 0.3, hz * .6, edge)
def rod(g, cx, cz, y0, y1, ym):                  # 油圧：スリーブ＋ロッド＋端部クレビス
    g.cyly(cx, cz, 1.45, ym, y1, 'dark'); g.cyly(cx, cz, 1.55, ym, ym + 1.0, 'mid'); g.cyly(cx, cz, 0.8, y0, ym, 'steel'); g.box(cx, y0 - .3, cz, 1.2, .5, 1.2, 'iron')
def cable(g, x0, y0, y1, amp, ph):
    m = (g.Y >= y0) & (g.Y <= y1) & ((g.X - x0) ** 2 + (g.Z - amp * np.sin(g.Y * .55 + ph)) ** 2 <= 0.5); g.put(m, 'black')
# ---- 上腿：メッシュ中心から ヒップ +11.9 / ひざ -11.9、全長 35。 ----
u = G((10.4, 36, 16.0), (35, 35, 35))
u.box(0, 0, 0, 2.3, 12.8, 3.0, 'dark')                                          # 中央フレーム（スパイン）
seg(u, [(-12, -5.6), (-4.6, 2.4), (3.4, 10.6)], 4.4, 1.3, 3.5, 'mid')           # 前面装甲（3分割・隙間あり）
seg(u, [(-12, -4), (-3, 4.5), (5.5, 10.6)], -4.4, 1.3, 3.5, 'iron')             # 背面装甲
u.hazard((abs(u.X) <= 3.5) & (abs(u.Y + 1.2) <= 1.6) & (abs(u.Z - 4.4) <= 1.3))   # ハザード帯
for sx in (-1, 1):                                                                  # 側面プレート（分割）＋放熱スリット
    for (y0, y1) in [(-12, -6.2), (-5.2, 1.0), (2.0, 10.0)]: u.box(sx * 3.5, (y0 + y1) / 2, 0, 0.9, (y1 - y0) / 2, 3.4, 'iron'); u.box(sx * 4.0, y1 - .3, 0, .4, .3, 3.0, 'light')
    for yy in np.arange(-4.4, 0.6, 1.0): u.box(sx * 4.1, yy, 0, 0.3, 0.3, 2.4, 'black')
    rod(u, sx * 2.6, -3.4, -10.5, 9.0, -1.5); cable(u, sx * 3.0, -10, 10, 1.4, sx)
u.box(0, 12.0, 0, 2.6, 1.2, 4.5, 'dark'); u.box(0, 13.1, 3.2, 1.0, .5, 1.0, 'red', em=True)   # 上部アクチュエータとインジケータ
joint(u, 11.9, 6.0); joint(u, -11.9, 6.4)
u.save('upper-leg')
# ---- 下腿：ひざ +12.9 / 足先 -19、全長 38 ----
l = G((11.2, 38.4, 20.0), (38, 38, 38))
for y in np.arange(-14, 12.5, 0.45):
    t = (y + 14) / 26.5; l.box(0, y, 0, 2.0 + .5 * t, .25, 2.8 + .8 * t, 'dark')    # 先細りのスパイン
seg(l, [(-14, -6.5), (-5.5, 2.0), (3.0, 11.5)], 4.3, 1.2, 3.5, 'mid')            # 前面
l.hazard((abs(l.X) <= 3.5) & (abs(l.Y + 10.2) <= 1.9) & (abs(l.Z - 4.3) <= 1.2))
seg(l, [(-13, -5), (-4, 3.5), (4.5, 11.5)], -4.3, 1.2, 3.3, 'iron')               # 背面
for sx in (-1, 1):
    for (y0, y1) in [(-14, -7), (-6, 1.5), (2.5, 11)]: l.box(sx * 3.4, (y0 + y1) / 2, 0, 0.9, (y1 - y0) / 2, 3.2, 'iron'); l.box(sx * 3.9, y1 - .3, 0, .4, .3, 2.8, 'light')
    rod(l, sx * 2.2, 0.0, -12.0, 8.0, -3.0); cable(l, sx * 3.2, -12, 11, 1.2, 2 + sx)
    for yy in np.arange(-1.0, 4.0, 1.0): l.box(sx * 4.0, yy, 0, 0.3, 0.3, 2.2, 'black')
joint(l, 12.9, 6.2); joint(l, -13.6, 4.0, 3.2)
l.box(0, -15.8, 0.8, 4.6, 1.0, 5.5, 'iron'); l.box(0, -15.3, 1.2, 3.8, .5, 4.2, 'mid')   # 足首ブロック
l.box(0, -17.6, 1.0, 5.4, 1.1, 8.8, 'dark'); l.box(0, -16.6, 1.0, 5.0, .3, 8.2, 'mid')   # 足の甲
l.box(0, -18.6, 1.8, 5.6, .5, 9.2, 'black')                                              # ゴム底
rod(l, 0.0, 3.5, -16.2, -13.8, -15.0)
for x in (-3.2, 0, 3.2): l.box(x, -17.8, 9.6, 1.1, 1.0, 2.0, 'steel'); l.box(x, -17.2, 8.0, .8, .6, 1.4, 'light')   # つま先の爪と油圧
l.save('lower-leg')
