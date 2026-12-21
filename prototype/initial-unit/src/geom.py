"""輪郭ロフト(visual hullを断面スーパー楕円で置換)。master座標: x(+左), y(前=-), z(上), m。"""
import numpy as np, json, math
from PIL import Image, ImageDraw
from common import *
FR = json.load(open(f'{WORK}/frame.json')); K = FR['K']; GY = FR['GY']; CXF = FR['CXF']; CXB = FR['CXB']; CYR = FR['CYR']; CYL = FR['CYL']
SC_PNG = 1 / 1.0435
class View:
    """パーツの1視点。mask: 切り出し(bool, 元解像度), 配置: master px = (tx + s*j, ty + s*i)"""
    def __init__(s, part, vi, sc, tx, ty):
        pv = part_views(part)[vi]; s.vi = vi; s.sc = sc; s.tx = tx; s.ty = ty
        s.mask0 = pv[0]; s.px0 = pv[1]; s.py0 = pv[2]
        s.M = fill_holes(mf(mf(resize_mask(s.mask0, sc), 5, ImageFilter.MaxFilter), 5, ImageFilter.MinFilter))
        full = np.array(Image.open(f'{REF}/{part}.png').convert('RGBA'))
        s.rgba = full[s.py0:s.py0 + s.mask0.shape[0], s.px0:s.px0 + s.mask0.shape[1]]
        s.r0 = int(round(ty)); s.c0 = int(round(tx)); s.axis = None
    def set_axis(s, rows, cols):   # 腕: 行→軸の列(master px)
        s.axis = (np.array(rows, float), np.array(cols, float))
    def axis_c(s, r): return float(np.interp(r, s.axis[0], s.axis[1]))
    def axis_col(s, row, g_col, x, y, inverse=False):
        c = s.axis_c(row); sg = 1 if s.vi in (0, 3) else -1; coord = x if s.vi in (0, 2) else y
        return c + sg * coord / K
    def row_occ(s, r):
        i = r - s.r0
        if i < 0 or i >= s.M.shape[0]: return None
        return s.M[i]
    def to_g(s, cols):   # master列 -> 水平座標(px単位, 正面の+X/側面+Y方向) 符号込み
        if s.vi == 0: return cols - CXF
        if s.vi == 2: return -(cols - CXB)
        if s.vi == 1: return -(cols - CYR)
        return cols - CYL
    def occ_g(s, r, G=800):
        """行rの占有を g(=座標/K) 格子 [-G,G) の bool 配列で返す"""
        out = np.zeros(2 * G, bool); o = s.row_occ(r)
        if o is None: return out
        cols = s.c0 + np.arange(len(o))
        if s.axis is None: g = np.floor(s.to_g(cols) + 0.5).astype(int) + G
        else:
            c = s.axis_c(r); sg = 1 if s.vi in (0, 3) else -1
            g = np.floor(sg * (cols - c) + 0.5).astype(int) + G
        ok = (g >= 0) & (g < 2 * G) & o; out[g[ok]] = True; return out
def make_views(part, mode):
    """mode: dict(sc, tx[4], ty[4]) もしくは自動"""
    reg = json.load(open(f'{WORK}/reg_fixed.json'))
    out = []
    for vi in range(4):
        if part in ('legs', 'torso'):
            pv = part_views(part)[vi]; out.append(View(part, vi, SC_PNG, pv[1] * SC_PNG, pv[2] * SC_PNG))
        else:
            r = reg[part]; ty, tx = r['views'][vi][1], r['views'][vi][2]
            if part == 'head': ty = 105
            out.append(View(part, vi, r['s'], tx, ty))
    return out
def runs(a, minw=0):
    d = np.diff(np.concatenate(([0], a.astype(np.int8), [0]))); st = np.where(d == 1)[0]; en = np.where(d == -1)[0]
    return [(s0, e0) for s0, e0 in zip(st, en) if e0 - s0 >= minw]
def combine(v1, v2, r, how, G=800):
    a = v1.occ_g(r, G); b = v2.occ_g(r, G)
    return (a | b) if how == 'union' else (a & b) if how == 'inter' else (a | b)
def build_tracks(V, r0, r1, step=3, how_x='union', how_y='union', split0=None, minw=4, G=800, ymask=None, pads=None):
    """行 r0..r1 (master px行) を step 刻みで走査し、トラック(連続する区間)を作る。
    split0: (row_a,row_b) の行範囲では x=0 で区間を2分割。ymask: function(r)->bool配列(g格子) 側面占有から除外する領域"""
    tracks = []; active = []
    for r in range(r0, r1 + 1, step):
        X = combine(V[0], V[2], r, how_x, G); Y = combine(V[1], V[3], r, how_y, G)
        if ymask is not None: Y = Y & ~ymask(r)
        xr = runs(X, minw); yr = runs(Y, minw)
        if not yr or not xr: active = []; continue
        ya, yb = yr[0][0] - G, yr[-1][1] - G
        ivs = []
        for a, b in xr:
            a -= G; b -= G
            if split0 and split0[0] <= r <= split0[1] and a < 0 < b: ivs += [(a, 6), (-6, b)]
            elif pads and a < -pads - 4 and b > pads + 4:    # 肩の丸装甲を中央から分離(薄く)
                ym = (ya + yb) / 2; hy = (yb - ya) / 2
                ivs += [(a, -pads + 6, 'pad'), (-pads, pads, 'ctr'), (pads - 6, b, 'pad')]
            elif pads and a < -pads - 4 and b > -pads + 4: ivs += [(a, -pads + 6, 'pad'), (-pads, b, 'ctr')]
            elif pads and b > pads + 4 and a < pads - 4: ivs += [(a, pads, 'ctr'), (pads - 6, b, 'pad')]
            else: ivs.append((a, b))
        new_active = []; used = set()
        for iv in ivs:
            a, b = iv[0], iv[1]; kind = iv[2] if len(iv) > 2 else None
            best = None; bo = 0
            for ti, t in enumerate(active):
                if ti in used: continue
                pa, pb = t['sec'][-1][0], t['sec'][-1][1]; ov = min(b, pb) - max(a, pa)
                if ov > bo: bo = ov; best = ti
            if best is not None and bo > 0.3 * min(b - a, active[best]['sec'][-1][1] - active[best]['sec'][-1][0]):
                used.add(best); t = active[best]
            else:
                t = dict(rows=[], sec=[]); tracks.append(t)
            if kind == 'pad': ym = (ya + yb) / 2; hy = (yb - ya) / 2 * 0.62; yy = (ym - hy * 0.1 - hy, ym - hy * 0.1 + hy)   # 薄く
            else: yy = (ya, yb)
            t['rows'].append(r); t['sec'].append((a, b, yy[0], yy[1])); new_active.append(t)
        active = new_active
    tracks = [t for t in tracks if len(t['rows']) >= 2]
    EXT = int(__import__('os').environ.get('EXT', 4))    # 区間の途中で始まる/終わるトラックを前後へ延長して、隣のトラックと重ねる(継ぎ目の隙間=細い横線対策)
    for t in tracks:
        if EXT > 0 and t['rows'][0] > r0 + step + 1: t['rows'].insert(0, t['rows'][0] - EXT); t['sec'].insert(0, t['sec'][0])
        if EXT > 0 and t['rows'][-1] < r1 - step - 1: t['rows'].append(t['rows'][-1] + EXT); t['sec'].append(t['sec'][-1])
    return tracks
def rdp(rows, sec, tol):
    P = np.array(sec, float); n = len(rows); keep = {0, n - 1}
    def rec(i, j):
        if j <= i + 1: return
        t = np.array(rows[i + 1:j], float); u = (t - rows[i]) / (rows[j] - rows[i])
        interp = P[i] + (P[j] - P[i]) * u[:, None]; err = np.abs(P[i + 1:j] - interp).max(1); k = err.argmax()
        if err[k] > tol: keep.add(i + 1 + k); rec(i, i + 1 + k); rec(i + 1 + k, j)
    rec(0, n - 1); ks = sorted(keep); return [rows[i] for i in ks], [sec[i] for i in ks]
def ring(sec, N, p=3.0):
    a, b, ya, yb = sec; cx = (a + b) / 2; cy = (ya + yb) / 2; hx = (b - a) / 2; hy = (yb - ya) / 2
    pts = []
    for i in range(N):
        t = 2 * math.pi * i / N; c, s = math.cos(t), math.sin(t)
        pts.append((cx + hx * math.copysign(abs(c) ** (2 / p), c), cy + hy * math.copysign(abs(s) ** (2 / p), s)))
    return pts
def loft_tracks(tracks, tol=3.0, N=16, p=3.0, rowrange=None):
    """トラックから (V,F) を作る(master m)。面は三角形。外向き法線(CCW)。"""
    V = []; F = []; info = []
    for t in tracks:
        rows, sec = rdp(t['rows'], t['sec'], tol)
        if rowrange: pass
        n = N if (t['sec'][0][1] - t['sec'][0][0]) > 40 else max(8, N - 4)
        base = len(V)
        for r, s_ in zip(rows, sec):
            z = (GY - r) * K
            for (x, y) in ring(s_, n, p): V.append((x * K, y * K, z))
        for k in range(len(rows) - 1):
            for i in range(n):
                j = (i + 1) % n; a, b, c, d = base + k * n + i, base + k * n + j, base + (k + 1) * n + j, base + (k + 1) * n + i
                # 行kが上(zが大),k+1が下。外向きになるよう
                F += [(a, d, c), (a, c, b)]
        # キャップ
        for kk, up in ((0, True), (len(rows) - 1, False)):
            z = (GY - rows[kk]) * K; cxy = ((sec[kk][0] + sec[kk][1]) / 2 * K, (sec[kk][2] + sec[kk][3]) / 2 * K)
            ci = len(V); V.append((cxy[0], cxy[1], z))
            for i in range(n):
                j = (i + 1) % n; a = base + kk * n + i; b = base + kk * n + j
                F.append((ci, a, b) if up else (ci, b, a))
        info.append(dict(rows=rows, n=n, base=base))
    return np.array(V, float), np.array(F, int), info
def fix_winding(V, F):
    """各メッシュ片で符号付き体積が負なら反転 (トラック単位は外で扱う)"""
    return F

def clip_track(t, r_lo, r_hi):
    """トラックを行範囲[r_lo,r_hi]で切り、端に補間断面を追加。範囲外なら None"""
    rows = t['rows']; sec = np.array(t['sec'], float)
    if rows[-1] < r_lo or rows[0] > r_hi: return None
    lo = max(r_lo, rows[0]); hi = min(r_hi, rows[-1])
    if hi - lo < 2: return None
    def at(r): return tuple(np.array([np.interp(r, rows, sec[:, k]) for k in range(4)]))
    nr = [lo] + [r for r in rows if lo < r < hi] + [hi]
    ns = [at(r) for r in nr]
    return dict(rows=nr, sec=ns)
def piece(tracks, r_lo, r_hi, **kw):
    ts = [c for c in (clip_track(t, r_lo, r_hi) for t in tracks) if c]
    if not ts: return np.zeros((0, 3)), np.zeros((0, 3), int)
    V, F, _ = loft_tracks(ts, **kw); return V, F
def face_normals(V, F):
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); return n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)
