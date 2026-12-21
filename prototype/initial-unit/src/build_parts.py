"""パーツ構築(numpyのみ)。出力: work/pieces_<mode>.npz, work/meta_<mode>.json
mode: r14 = ピボットをR14座標に合わせる(関節位置へ区分線形ワープ) / master = masterの関節位置のまま
"""
import sys, json, math, os
from geom import *; from colors import *
MODE = sys.argv[1] if len(sys.argv) > 1 else 'master'
ROW = lambda z: GY - z / K
Z = lambda r: (GY - r) * K
OV = 8                      # 重なり(px) ≒1.3cm
NM = float(__import__('os').environ.get('NM', 1.0)); TOL = float(__import__('os').environ.get('TOL', 2.5)); STEP = int(__import__('os').environ.get('STEP', 3))
PIECES = {}                 # name -> dict(V,F,cls, node, side, mirror)
META = dict(mode=MODE, k=K)
# ---------------- 関節座標(ワールド m, 左=+X) ----------------
R14 = dict(hip=(0.19, -0.03, 1.11), knee=(0.218, 0.02, 0.69), ankle=(0.27, -0.01, 0.11), shoulder=(0.29, 0.09, 1.69), elbow=(0.40, 0.11, 1.39), wrist=(0.50, 0.04, 1.15),
           torso=(0, 0, 1.28), head=(0, -0.02, 1.76), pelvis=(0, 0, 1.11))
MJ = dict(R14)   # master mode: 目視値で上書き (z: master 行から)
MJ.update(knee=(0.19, 0.02, 0.573), ankle=(0.25, -0.01, 0.075), hip=(0.19, -0.03, 1.083), shoulder=(0.285, 0.07, 1.58), elbow=(0.336, 0.11, 1.29), wrist=(0.413, 0.04, 1.005))
J = dict(R14 if MODE == 'r14' else MJ)
# 腕のx,y は両モードともmaster目視値(肩・肘・手首のxは0.285/0.336/0.413, yは0.07/0.0/-0.05)。zのみモードで違う
if MODE == 'master': J['shoulder'] = (0.285, 0.07, J['shoulder'][2]); J['elbow'] = (0.336, 0.0, J['elbow'][2]); J['wrist'] = (0.413, -0.05, J['wrist'][2])
META['pivots'] = {k: list(map(float, v)) for k, v in J.items()}
def warp_fn(kps):
    """kps: [(z_src, z_dst, dx, dy)] z_src昇順。範囲外は端の dx,dy を保持し、zは傾き1で外挿"""
    zs = np.array([k[0] for k in kps]); zd = np.array([k[1] for k in kps]); dx = np.array([k[2] for k in kps]); dy = np.array([k[3] for k in kps])
    def f(V):
        V = V.copy(); z = V[:, 2]
        zn = np.interp(z, zs, zd); zn = np.where(z < zs[0], zd[0] + (z - zs[0]), zn); zn = np.where(z > zs[-1], zd[-1] + (z - zs[-1]), zn)
        V[:, 0] += np.interp(z, zs, dx); V[:, 1] += np.interp(z, zs, dy); V[:, 2] = zn; return V
    return f
def center_at(tracks, r):
    """行rでの断面中心(px*K -> m)  (x,y)"""
    for t in tracks:
        if t['rows'][0] <= r <= t['rows'][-1]:
            s = [np.interp(r, t['rows'], [q[k] for q in t['sec']]) for k in range(4)]
            return ((s[0] + s[1]) / 2 * K, (s[2] + s[3]) / 2 * K)
    return None
def add(name, V, F, views, node, warp=None, mirror=False, cls_from=None, tag=''):
    cls = (smooth_classes(V, F, face_classes(V, F, views))) if cls_from is None else cls_from
    S = V.copy()
    if warp is not None: V = warp(V)
    PIECES[name] = dict(V=V, F=F, cls=cls, node=node, mirror=mirror, S=S)
def mirror_piece(src, dst, node, flipS=False):
    p = PIECES[src]; V = p['V'].copy(); V[:, 0] *= -1; F = p['F'][:, ::-1].copy()
    S = p['S'].copy() if 'S' in p else V.copy()
    if flipS: S[:, 0] *= -1       # 脚: 反対側の脚の実画像に投影する
    PIECES[dst] = dict(V=V, F=F, cls=p['cls'].copy(), node=node, mirror=True, S=S, mirror_of=src, S_shared=not flipS)
# ================= head =================
Vh = make_views('head', None)
tr = build_tracks(Vh, 105, 340, STEP, 'inter', 'inter'); tr = [t for t in tr if len(t['rows']) >= 8]
V, F = piece(tr, 105, 340, tol=TOL, N=int(16*NM)); add('head', V, F, Vh, 'head')
# ================= torso =================
Vt = make_views('torso', None); TOR_BOT = int(round(ROW(1.24)))
tr = build_tracks(Vt, 232, TOR_BOT, STEP, 'inter', 'inter', pads=0.19 / K); tr = [t for t in tr if len(t['rows']) >= 8]
V, F = piece(tr, 232, TOR_BOT, tol=TOL, N=int(20*NM)); 
# 背中ノズル4つ(大2/小2): 位置は背面図(元px)から: 大(1608,335),(1768,335) 半径50元px / 小(1620,520),(1760,520) 半径35元px; 胴体中心x=1687
def cyl_y(cx, cz, r, y0, y1, seg=10):
    Vc = []; Fc = []
    for yy in (y0, y1):
        for i in range(seg):
            t = 2 * math.pi * i / seg; Vc.append((cx + r * math.cos(t), yy, cz + r * math.sin(t)))
    for i in range(seg):
        j = (i + 1) % seg; a, b, c, d = i, j, seg + j, seg + i
        Fc += [(a, b, c), (a, c, d)]
    c0 = len(Vc); Vc.append((cx, y0, cz)); c1 = len(Vc); Vc.append((cx, y1, cz))
    for i in range(seg):
        j = (i + 1) % seg; Fc += [(c0, j, i), (c1, seg + i, seg + j)]
    return np.array(Vc), np.array(Fc)
noz = []
for (ux, uz, ur, big) in ((1608, 335, 50, 1), (1768, 335, 50, 1), (1620, 520, 36, 0), (1760, 520, 36, 0)):
    x = (ux - 1687) * SC_PNG * K; z = Z(uz * SC_PNG); r = ur * SC_PNG * K
    row = int(round(uz * SC_PNG)); Y = combine(Vt[1], Vt[3], row, 'inter'); gy = np.where(Y)[0]; yb = (gy.max() - 800) * K   # 背面側(+y)の端
    noz.append((x, z, r, yb))
META['nozzles'] = [dict(x=a, z=b, r=c, yb=d) for a, b, c, d in noz]
add('torso', V, F, Vt, 'torso')
def orient(V, F, ref):
    """各面を ref(面重心->向きベクトル) に合わせて表向きにする"""
    F = F.copy()
    for i, f in enumerate(F):
        n = np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]]); c = V[f].mean(0)
        if n @ ref(c) < 0: F[i] = f[::-1]
    return F
def nozzle(cx, cz, r, y_in, y_out, depth, seg=16):
    """背面ノズル: 外壁(円筒)+縁(リング)+内壁+底の中空筒。軸=+Y。戻り V,F,cls,tex(外壁と縁だけ貼る)"""
    ri = r * 0.78; yb_ = y_out - depth
    def ring(rr, yy): return [(cx + rr * math.cos(2 * math.pi * i / seg), yy, cz + rr * math.sin(2 * math.pi * i / seg)) for i in range(seg)]
    V = ring(r, y_in) + ring(r, y_out) + ring(ri, y_out) + ring(ri, yb_); V = np.array(V); F = []; cl = []; tx = []
    def strip(r0, r1, c, t, ref):
        for i in range(seg):
            j = (i + 1) % seg; a_, b_, c_, d_ = r0 * seg + i, r0 * seg + j, r1 * seg + j, r1 * seg + i
            for tri in ((a_, b_, c_), (a_, c_, d_)): F.append(tri); cl.append(c); tx.append(t)
    strip(0, 1, JOINT, True, None)      # 外壁
    strip(1, 2, ARMOR, True, None)      # 縁
    strip(2, 3, WIRE, False, None)      # 内壁
    ci = len(V); V = np.vstack([V, [(cx, yb_, cz)]])
    for i in range(seg): F.append((ci, 3 * seg + i, 3 * seg + (i + 1) % seg)); cl.append(WIRE); tx.append(False)   # 底
    F = np.array(F); cl = np.array(cl, np.int8); tx = np.array(tx)
    role = np.array([0] * (2 * seg) + [1] * (2 * seg) + [2] * (2 * seg) + [1] * seg)    # 0外向き 1=+y 2=軸向き(内向き)
    for i, f in enumerate(F):
        n = np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]]); c = V[f].mean(0); rad = np.array([c[0] - cx, 0, c[2] - cz])
        want = rad if role[i] == 0 else np.array([0, 1.0, 0]) if role[i] == 1 else -rad
        if n @ want < 0: F[i] = f[::-1]
    return V, F, cl, tx
nV = []; nF = []; ncls = []; ntx = []
for (x, z, r, yb) in noz:
    Vc, Fc, cc, tc = nozzle(x, z, r, yb - 0.05, yb + 0.014, 0.035 if r > 0.06 else 0.028); nF.append(Fc + sum(len(q) for q in nV)); nV.append(Vc); ncls += list(cc); ntx += list(tc)
V2 = np.vstack(nV); F2 = np.vstack(nF)
PIECES['backpack'] = dict(V=V2, F=F2, cls=np.array(ncls, np.int8), node='backpack', mirror=False, S=V2.copy())
NOZ_TEX = np.array(ntx)
# ================= legs =================
Vl = make_views('legs', None); HIP, KNEE, ANK = 672, 990, 1300
tr = build_tracks(Vl, 555, 1346, STEP, 'inter', 'inter', split0=(655, 810)); tr = [t for t in tr if len(t['rows']) >= 8]
Lt = [t for t in tr if np.mean([(s[0] + s[1]) / 2 for s in t['sec']]) > 0 and t['rows'][0] >= 640]   # 左脚(+x)
cL = {k: center_at(Lt, r) for k, r in (('hip', HIP + 130), ('knee', KNEE), ('ankle', ANK))}
print('leg src centers (m) L', cL)
if MODE == 'r14':
    d = {k: (J[k][0] - cL[k][0], J[k][1] - cL[k][1]) for k in ('hip', 'knee', 'ankle')}
    kps = [(0.0, 0.0, d['ankle'][0], d['ankle'][1]), (Z(ANK), J['ankle'][2], d['ankle'][0], d['ankle'][1]), (Z(KNEE), J['knee'][2], d['knee'][0], d['knee'][1]), (Z(HIP), J['hip'][2], d['hip'][0], d['hip'][1])]
    LEGPIV = dict(hip=tuple(J['hip']), knee=tuple(J['knee']), ankle=tuple(J['ankle']))
else:
    kps = [(0.0, 0.0, 0, 0), (Z(ANK), J['ankle'][2], 0, 0), (Z(KNEE), J['knee'][2], 0, 0), (Z(HIP), J['hip'][2], 0, 0)]
    LEGPIV = dict(hip=(float(cL['hip'][0]), float(cL['hip'][1]), J['hip'][2]), knee=(float(cL['knee'][0]), float(cL['knee'][1]), J['knee'][2]), ankle=(float(cL['ankle'][0]), float(cL['ankle'][1]), J['ankle'][2]))
META['leg_pivots_used'] = LEGPIV
wl = warp_fn(kps); META['leg_kps'] = [list(map(float, k)) for k in kps]
allt = tr
V, F = piece(allt, 555, HIP + OV, tol=TOL, N=int(16*NM)); add('pelvis', V, F, Vl, 'pelvis', warp=None)
# 骨盤はワープなし(z=1.11側へ平行移動のみ): hip の src→dst のzずれ分だけ上へ
dz = J['hip'][2] - Z(HIP); PIECES['pelvis']['V'][:, 2] += dz
for nm, (r0, r1) in (('thigh_L', (HIP - 0, KNEE + OV)), ('shin_L', (KNEE, ANK + OV)), ('foot_L', (ANK, 1347))):
    V, F = piece(Lt, r0, r1, tol=TOL, N=int(14*NM)); add(nm, V, F, Vl, nm, warp=wl)
dzf = PIECES['foot_L']['V'][:, 2].min(); PIECES['foot_L']['V'][:, 2] -= dzf   # 足裏をZ=0に
for nm in ('thigh', 'shin', 'foot'): mirror_piece(nm + '_L', nm + '_R', nm + '_R', True)
# ================= arm =================
AS = 0.44; PR = dict(top=290, elbow=630, wrist=1045, tip=1413); R0 = 258 - 289 * AS
va = []
reg = json.load(open(f'{WORK}/reg_fixed.json'))['arm_right']
for vi in range(4):
    pv = part_views('arm_right')[vi]; tx = reg['views'][vi][2]
    v = View('arm_right', vi, AS, tx, R0 + AS * pv[2]); va.append(v)
rows_k = [R0 + AS * PR[k] for k in ('top', 'elbow', 'wrist')]
for v in va:
    cs = []
    for rk in rows_k:
        o = v.row_occ(int(round(rk)) if k else rk) if False else v.row_occ(int(round(rk)))
        xs = np.where(o)[0]; cs.append(v.c0 + (xs.min() + xs.max()) / 2 if len(xs) else v.c0 + len(o) / 2)
    v.set_axis(rows_k, cs)
tr = build_tracks(va, int(rows_k[0]) + 1, int(rows_k[2]) + OV + 4, STEP, 'inter', 'inter'); tr = [t for t in tr if len(t['rows']) >= 8]
print('arm tracks', [(len(t['rows']), t['rows'][0], t['rows'][-1]) for t in tr])
zt = [Z(rk) for rk in rows_k]
ctr = lambda k: (-J[k][0], J[k][1]); sh = np.array(J['shoulder']); el = np.array(J['elbow']); dirv = el - sh
topT = sh - dirv * (0.06 / 0.30)
kpa = [(zt[2], J['wrist'][2], -J['wrist'][0], J['wrist'][1]), (zt[1], J['elbow'][2], -J['elbow'][0], J['elbow'][1]), (zt[0], topT[2], -topT[0], topT[1])]
kpa.sort(); wa = warp_fn(kpa); META['arm_kps'] = [list(map(float, k)) for k in kpa]
for nm, (r0, r1) in (('upperarm_R', (int(rows_k[0]), int(rows_k[1]) + OV)), ('forearm_R', (int(rows_k[1]), int(rows_k[2]) + OV))):
    V, F = piece(tr, r0, r1, tol=TOL, N=int(14*NM))
    add(nm, V, F, va, nm, warp=wa)
for nm in ('upperarm', 'forearm'): mirror_piece(nm + '_R', nm + '_L', nm + '_L')
# ================= hand (parametric) =================
def box_mesh(c, size, R=np.eye(3)):
    sx, sy, sz = [s / 2 for s in size]; Vb = np.array([[x, y, z] for x in (-sx, sx) for y in (-sy, sy) for z in (-sz, sz)])
    Vb = (Vb @ R.T) + np.array(c)
    Fb = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]
    return Vb, np.array(Fb)
def box_dir(c, size, d, cls_up=(1.0, 0.0, 0.0)):
    """長手(局所z)が -d(=上向き)に沿う箱。dは指の伸びる向き(下向き)"""
    z = -np.asarray(d, float); z /= np.linalg.norm(z); x = np.array(cls_up) - z * (np.array(cls_up) @ z)
    if np.linalg.norm(x) < 1e-6: x = np.array((0, 1.0, 0)) - z * z[1]
    x /= np.linalg.norm(x); y = np.cross(z, x); return box_mesh(c, size, np.stack([x, y, z], 1))
def frustum(p0, p1, w0, t0, w1, t1, seg=8):
    """p0->p1 の先細り筒(楕円断面: 幅w(Y寄り)/厚さt(X寄り))。V,F(外向き), 端面付き"""
    p0 = np.asarray(p0, float); p1 = np.asarray(p1, float); d = p1 - p0; d /= np.linalg.norm(d)
    x = np.array((1.0, 0, 0)) - d * d[0]
    if np.linalg.norm(x) < 1e-6: x = np.array((0, 1.0, 0)) - d * d[1]
    x /= np.linalg.norm(x); y = np.cross(d, x); V = []
    for p, w, t in ((p0, w0, t0), (p1, w1, t1)):
        for i in range(seg):
            a_ = 2 * math.pi * i / seg; V.append(p + x * (t / 2) * math.cos(a_) + y * (w / 2) * math.sin(a_))
    V.append(p0); V.append(p1); V = np.array(V); F = []
    for i in range(seg):
        j = (i + 1) % seg; F += [(i, j, seg + j), (i, seg + j, seg + i), (2 * seg, j, i), (2 * seg + 1, seg + i, seg + j)]
    F = np.array(F); c0 = V.mean(0)
    for k, f in enumerate(F):
        n = np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]]); c = V[f].mean(0)
        if n @ (c - c0) < 0: F[k] = f[::-1]
    return V, F
def hand_mesh():
    """左手ローカル(手首原点, 掌は-X向き, 指先=-Z, 親指は前(-Y)側)。単位m。
    手首カフ・掌板(箱)、手の甲の装甲板(ARMOR)、4指x3節の先細り8角筒(JOINT)+各関節の太い短筒(WIRE=黒)、親指3節。軽く握った形"""
    Vs = []; Fs = []; cl = []
    def add_(Vb, Fb, cls):
        Fs.append(Fb + sum(len(q) for q in Vs)); Vs.append(Vb); cl.extend([cls] * len(Fb))
    add_(*box_mesh((-0.008, 0.0, -0.014), (0.034, 0.046, 0.030), np.eye(3)), WIRE)       # 手首カフ
    add_(*box_mesh((-0.012, 0.0, -0.064), (0.026, 0.078, 0.070), np.eye(3)), JOINT)      # 掌板
    add_(*box_mesh((0.005, 0.0, -0.060), (0.009, 0.070, 0.062), np.eye(3)), ARMOR)       # 手の甲の装甲板
    ys = [-0.0295, -0.0098, 0.0098, 0.0295]; lens = [(0.040, 0.027, 0.020), (0.046, 0.030, 0.021), (0.042, 0.028, 0.020), (0.034, 0.022, 0.017)]
    splay = [-0.06, -0.02, 0.02, 0.06]
    def finger(p, ls, curls, sp, w0, th0):
        ang = 0.0; add_(*frustum(p + np.array([0, -0.0095, 0]), p + np.array([0, 0.0095, 0]), 0.012, 0.016, 0.012, 0.016, 8), WIRE)   # 付け根の関節(横向き筒)
        for li, (L, curl) in enumerate(zip(ls, curls)):
            ang += curl; w = w0 - li * 0.0015; th = th0 - li * 0.0015
            d = np.array([-math.sin(ang), sp * (1 if li == 0 else 0.5), -math.cos(ang)]); d /= np.linalg.norm(d)
            add_(*frustum(p + d * 0.003, p + d * (L - 0.003), w, th, w * 0.86, th * 0.86, 8), JOINT); p = p + d * L
            if li < 2: add_(*frustum(p - d * 0.004, p + d * 0.004, w * 0.95, th * 1.1, w * 0.95, th * 1.1, 8), WIRE)   # 指節間の関節
        return p
    for y0, ls, sp in zip(ys, lens, splay): finger(np.array([-0.014, y0, -0.098]), ls, (0.12, 0.32, 0.42), sp, 0.0175, 0.016)
    p = np.array([-0.014, -0.046, -0.050])     # 親指(前・掌側へ回り込む): 3節
    for li, (L, d) in enumerate(((0.032, (-0.25, -0.45, -0.85)), (0.026, (-0.45, -0.30, -0.85)), (0.022, (-0.60, -0.10, -0.80)))):
        d = np.array(d, float); d /= np.linalg.norm(d)
        add_(*frustum(p + d * 0.003, p + d * (L - 0.003), 0.019, 0.018, 0.016, 0.015, 8), JOINT); p = p + d * L
        if li < 2: add_(*frustum(p - d * 0.004, p + d * 0.004, 0.019, 0.02, 0.019, 0.02, 8), WIRE)
    V = np.vstack(Vs); F = np.vstack(Fs); return V, F, np.array(cl, np.int8)
Vh_, Fh_, ch_ = hand_mesh()
Rh = np.array([[0.9773, 0.0, -0.2117], [0.0642, 0.9529, 0.2963], [0.2017, -0.3032, 0.9313]])   # R14のhand_Lワールド回転(握りEmptyの向きと一致させる。前腕の向きともほぼ同じ)   # R14のhand_Lワールド回転
wr = np.array(J['wrist']); Vl_ = (Vh_ @ Rh.T) + wr
PIECES['hand_L'] = dict(V=Vl_, F=Fh_, cls=ch_, node='hand_L', mirror=False)
mirror_piece('hand_L', 'hand_R', 'hand_R')
# ================= 投影テクスチャ =================
import bake_tex
UVS = {}; SELS = {}; TEXF = {}; ATL = {}
REF_ = {} if os.environ.get('NOREFINE') else None
NSUB = int(os.environ.get('NSUB', 1)); AMP = float(os.environ.get('AMP', 1.0))
def bake(group, part, views, names, force=None, refine=True, skip_refine=()):
    ref = {n: (NSUB, AMP) for n in names if refine and n != 'backpack' and n not in skip_refine and NSUB > 0}
    uv, sel, info = bake_tex.bake_group(group, part, views, {n: PIECES[n] for n in names}, force_view=force, refine=ref)
    for n in names: UVS[n] = uv[n]; SELS[n] = sel[n]; TEXF[n] = np.ones(len(uv[n]), bool); PIECES[n]['atlas'] = group
    if 'backpack' in names: TEXF['backpack'] = NOZ_TEX
    ATL[group] = info
bake('head', 'head', Vh, ['head'])
bake('torso', 'torso', Vt, ['torso', 'backpack'])
bake('legs', 'legs', Vl, ['pelvis', 'thigh_L', 'shin_L', 'foot_L', 'thigh_R', 'shin_R', 'foot_R'])
bake('arm', 'arm_right', va, ['upperarm_R', 'forearm_R'])
for nm in ('upperarm', 'forearm'):
    mirror_piece(nm + '_R', nm + '_L', nm + '_L')
    UVS[nm + '_L'] = UVS[nm + '_R'][:, ::-1].copy(); SELS[nm + '_L'] = SELS[nm + '_R'].copy(); TEXF[nm + '_L'] = np.ones(len(UVS[nm + '_L']), bool); PIECES[nm + '_L']['atlas'] = 'arm'
# ================= 保存 =================
np.savez(f'{WORK}/pieces_{MODE}.npz', **{f'{n}__{k}': v for n, p in PIECES.items() for k, v in p.items() if k in ('V', 'F', 'cls', 'S')}, **{f'{n}__uv': v for n, v in UVS.items()}, **{f'{n}__sel': v for n, v in SELS.items()}, **{f'{n}__texf': v for n, v in TEXF.items()})
META['arm_axis'] = [dict(rows=list(map(float, v.axis[0])), cols=list(map(float, v.axis[1]))) for v in va]; META['arm_AS'] = AS; META['arm_R0'] = R0; META['arm_tx'] = [v.c0 for v in va]
META['pieces'] = {n: dict(node=p['node'], tris=int(len(p['F'])), atlas=p.get('atlas')) for n, p in PIECES.items()}; META['atlas'] = ATL
META['total_tris'] = int(sum(len(p['F']) for p in PIECES.values()))
json.dump(META, open(f'{WORK}/meta_{MODE}.json', 'w'), indent=1)
print({n: len(p['F']) for n, p in PIECES.items()}, 'TOTAL', META['total_tris'])
