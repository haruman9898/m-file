"""小屋（実物比率版）。graphic-test 用。
実行: bpyenv/bin/python -I hut2.py -- <outdir>
比率: 外寸 6.0 x 4.4 m、軒高 約3.0 m（壁2.55 m）、ドア 0.9 x 2.0 m、屋根勾配 30°、屋根板の厚み 0.09 m（薄い）。
角の処理: 壁板は鋭いまま／窓枠・破風板は小さな面取り／基礎の石は大きく丸める（マテリアルごとにベベル幅を変える）。
中間スケール: 窓枠の厚み・窓台・ドアの段差と框・屋根の縁の二重板・垂木の先端・破風板・基礎の石積み。
UV は実寸(m)の平面投影。テクスチャは Three.js 側でマテリアル名から割り当てる。"""
import sys, os, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh
from mathutils import Vector, Matrix, Euler, noise
import village as V

OUT = V.OUT; sc = V.sc
R = random.Random(23)
for k, base, rough in (('wall', (0.9, 0.9, 0.9), 0.85), ('trim', (0.55, 0.55, 0.55), 0.8), ('roof', (0.9, 0.9, 0.9), 0.9),
                       ('stone', (0.85, 0.85, 0.85), 0.95), ('door', (0.8, 0.8, 0.8), 0.85), ('chim', (0.8, 0.8, 0.8), 0.95)):
    V.MATS[k] = V.mat(k, base, rough)
for k in ('log', 'board', 'brick'):
    V.MATS.pop(k, None)
V.MATS['iron'] = V.mat('iron', (0.1, 0.1, 0.11), 0.5, 0.8)
KEYS = ['wall', 'trim', 'roof', 'stone', 'door', 'chim', 'snow', 'iron', 'glass', 'glow']
V.MATS = {k: V.MATS[k] for k in KEYS}

class B(V.Builder):
    def __init__(self): self.bm = {k: bmesh.new() for k in KEYS}
    def snowgrid(self, p0, ex, ey, nx, ny, amp, seed, base=0.012, melt=0.0, lip=0.0):
        """屋根面に沿った不均一な雪。p0 を原点に ex(軒→棟方向) ey(棟線方向)。厚みはノイズで 0〜amp、溶け残し（地肌）あり"""
        bm = self.bm['snow']; lay = bm.loops.layers.color.get('Color') or bm.loops.layers.color.new('Color')
        n = ex.cross(ey).normalized()
        if n.z < 0: n = -n
        grid = [[None] * (nx + 1) for _ in range(ny + 1)]
        for j in range(ny + 1):
            for i in range(nx + 1):
                u, v = i / nx, j / ny
                nn = noise.noise(Vector((u * 3.2 + seed, v * 7.5, seed * 0.3))) * 0.5 + 0.5
                n2 = noise.noise(Vector((u * 9.0 + seed, v * 19.0, 2.1))) * 0.5 + 0.5
                th = base + amp * (0.15 + 0.85 * nn) * (0.55 + 0.45 * n2)
                edge = min(u, 1 - u, v, 1 - v)
                th *= min(1.0, edge / 0.08 + 0.15)                       # 縁は薄く
                th *= 0.25 + 0.75 * min(1.0, v * 1.6)                    # 軒側(v=0)は薄くなりがち、棟側に厚く
                if melt and noise.noise(Vector((u * 5.5 + seed * 2, v * 11.0, 7.7))) > 0.28: th = base * 0.6   # 地肌が出る
                if lip and v < 0.07: th += lip * (0.5 + 0.5 * math.sin(u * 17 + seed)) * (1 - v / 0.07)     # 軒先の垂れ
                grid[j][i] = bm.verts.new(p0 + ex * (u * ex.length) / ex.length * 1.0 * 0 + ex * u + ey * v + n * th)
        for j in range(ny):
            for i in range(nx):
                f = bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
                f.normal_update()
                if f.normal.dot(n) < 0: f.normal_flip()
                for l in f.loops: l[lay] = (1, 1, 1, 1)
        # 側面（縁の立ち上がり）で下面を塞ぐ必要は無い：屋根板が下にある
    def rock(self, c, s, rot=0.0, seed=0, key='stone'):
        """丸めた石（UV球を歪ませる）"""
        bm = self.bm[key]; lay = bm.loops.layers.color.get('Color') or bm.loops.layers.color.new('Color')
        tmp = bmesh.new(); bmesh.ops.create_uvsphere(tmp, u_segments=8, v_segments=5, radius=1.0)
        for v in tmp.verts:
            nn = noise.noise(Vector((v.co.x * 1.7 + seed, v.co.y * 1.7, v.co.z * 1.7))) * 0.22
            v.co *= (1 + nn)
            # 角張らせる：軸方向にスーパー楕円寄り
            v.co.x = math.copysign(abs(v.co.x) ** 0.8, v.co.x); v.co.y = math.copysign(abs(v.co.y) ** 0.8, v.co.y); v.co.z = math.copysign(abs(v.co.z) ** 0.8, v.co.z)
        M = Matrix.Translation(c) @ Euler((0, 0, rot), 'XYZ').to_matrix().to_4x4() @ Matrix.Diagonal((*s, 1))
        bmesh.ops.transform(tmp, matrix=M, verts=tmp.verts)
        vm = {v: bm.verts.new(v.co) for v in tmp.verts}
        col = 0.75 + R.random() * 0.3
        for f in tmp.faces:
            nf = bm.faces.new([vm[v] for v in f.verts])
            for l in nf.loops: l[lay] = (col, col, col, 1)
        tmp.free()

def tint(a=0.1): k = 1 + R.uniform(-a, a); return (min(1, k), min(1, k), min(1, k))

# ---- 寸法（m） ----
W, D = 6.0, 4.4              # 外寸
T = 0.2                      # 壁厚
Z0, ZE = 0.42, 2.95          # 壁の下端・上端（基礎の上〜軒）
PITCH = math.radians(30)
OVH = 0.4                    # 軒の出
RIDGE = ZE + (D / 2) * math.tan(PITCH)

def wall_boxes(b, axis, fixed, length, openings, face):
    """横張り板壁。axis='x': x方向に延びる壁(y=fixed)、'y': y方向(x=fixed)。openings=[(a0,a1,z0,z1)] は壁座標(-length/2..)。1枚ずつの板(幅0.18)として積む"""
    n = int((ZE - Z0) / 0.18)
    for i in range(n):
        z0 = Z0 + i * 0.18; z1 = z0 + 0.18; zc = (z0 + z1) / 2
        cuts = [(-length / 2, length / 2)]
        for (a0, a1, oz0, oz1) in openings:
            if z1 > oz0 and z0 < oz1:
                nc = []
                for (a, bb) in cuts:
                    if a1 <= a or a0 >= bb: nc.append((a, bb)); continue
                    if a0 > a: nc.append((a, a0))
                    if a1 < bb: nc.append((a1, bb))
                cuts = nc
        for (a, bb) in cuts:
            if bb - a < 0.03: continue
            c = (fixed, (a + bb) / 2) if axis == 'y' else ((a + bb) / 2, fixed)
            sz = (T, bb - a, 0.176) if axis == 'y' else (bb - a, T, 0.176)
            b.box('wall', (c[0], c[1], zc), sz, col=tint(0.08), jit=0.1)
        # 板の重なり（下の板を少し突き出す：さね継ぎの影）
        # （板ごとの厚みを僅かにずらして段差をつくる）

def window(b, cx, y, face, zb, w, h, axis='x', lit=False):
    """窓：枠(厚み0.07)・窓台(張り出し)・格子・ガラス。axis='x'は壁がx方向に延びる(窓はy面に付く)"""
    d = face * (T / 2)
    def P(da, dz, depth):    # da: 壁方向オフセット, depth: 壁面から外向き
        return (cx + da, y + face * (T / 2 + depth), zb + h / 2 + dz) if axis == 'x' else (y + face * (T / 2 + depth), cx + da, zb + h / 2 + dz)
    def S(sa, sd, sz): return (sa, sd, sz) if axis == 'x' else (sd, sa, sz)
    b.box('glow' if lit else 'glass', P(0, 0, -0.04), S(w - 0.06, 0.03, h - 0.06))
    fw = 0.075
    for (da, dz, sa, sz) in ((0, h / 2 - fw / 2, w, fw), (0, -h / 2 + fw / 2, w, fw), (-w / 2 + fw / 2, 0, fw, h), (w / 2 - fw / 2, 0, fw, h)):
        b.box('trim', P(da, dz, 0.015), S(sa, 0.09, sz), col=tint(0.08))
    b.box('trim', P(0, 0, -0.01), S(0.04, 0.05, h - 0.1)); b.box('trim', P(0, 0, -0.01), S(w - 0.1, 0.05, 0.04))     # 格子
    b.box('trim', P(0, h / 2 + 0.07, 0.04), S(w + 0.3, 0.1, 0.1), col=tint(0.08))                          # 上のまぐさ板
    b.box('trim', P(0, -h / 2 - 0.05, 0.1), S(w + 0.22, 0.2, 0.06), col=tint(0.08))                         # 窓台（張り出し）
    b.box('trim', P(0, -h / 2 - 0.1, 0.02), S(w + 0.08, 0.04, 0.06))                                        # 窓台の受け

def build_hut():
    b = B()
    # --- 基礎：石積み（一個ずつ丸みのある石＋目地の暗い帯） ---
    b.box('stone', (0, 0, 0.12), (W + 0.32, D + 0.32, 0.24), col=(0.45, 0.45, 0.45), jit=0.05)
    for (x0, y0, ex, ey, ln) in ((-W / 2 - 0.1, -D / 2 - 0.1, 1, 0, W + 0.2), (-W / 2 - 0.1, D / 2 + 0.1, 1, 0, W + 0.2), (-W / 2 - 0.1, -D / 2 - 0.1, 0, 1, D + 0.2), (W / 2 + 0.1, -D / 2 - 0.1, 0, 1, D + 0.2)):
        for row in range(2):
            t = 0.0 if row == 0 else 0.3
            while t < ln:
                L = R.uniform(0.35, 0.7)
                if t + L > ln: L = ln - t
                if L < 0.15: break
                cxx = x0 + ex * (t + L / 2); cyy = y0 + ey * (t + L / 2)
                b.rock((cxx, cyy, 0.14 + row * 0.2), (L / 2 * 1.05 if ex else 0.2, 0.2 if ex else L / 2 * 1.05, 0.12 + R.uniform(0, 0.04)), seed=R.random() * 30)
                t += L * 0.92
    # --- 壁 ---
    FY = -(D / 2 - T / 2)     # 正面(前)壁の中心y（前は -Y）
    BY = (D / 2 - T / 2)
    LX = -(W / 2 - T / 2); RX = (W / 2 - T / 2)
    door_x0, door_x1 = 0.75, 1.65
    wf = [(-1.95, -0.75, 0.95, 2.1), (door_x0, door_x1, Z0 + 0.13, Z0 + 0.13 + 2.0)]
    wall_boxes(b, 'x', FY, W, wf, -1)
    wall_boxes(b, 'x', BY, W, [(-2.2, -1.0, 0.95, 2.1), (0.8, 2.0, 0.95, 2.1)], 1)
    wall_boxes(b, 'y', LX, D - 2 * T, [(-0.6, 0.6, 1.0, 2.05)], -1)
    wall_boxes(b, 'y', RX, D - 2 * T, [], 1)
    # 妻壁（三角形・縦板）
    for sx in (-1, 1):
        x = sx * (W / 2 - T / 2)
        n = int(D / 0.2)
        for i in range(n):
            y = -D / 2 + 0.1 + i * 0.2
            h = (D / 2 - abs(y)) * math.tan(PITCH) + 0.02
            if h > 0.05: b.box('wall', (x, y, ZE + h / 2 - 0.02), (T, 0.19, h), col=tint(0.08), jit=0.1)
    # 角の見切り板（コーナーボード）
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.box('trim', (sx * (W / 2 + 0.005), sy * (D / 2 + 0.005), (Z0 + ZE) / 2), (0.1, 0.1, ZE - Z0), col=tint(0.08))
    # 腰壁の帯（板の継ぎ目隠し）
    for z in (Z0 + 0.02, ZE - 0.05):
        b.box('trim', (0, FY - T / 2 - 0.01, z), (W + 0.04, 0.03, 0.08)); b.box('trim', (0, BY + T / 2 + 0.01, z), (W + 0.04, 0.03, 0.08))
    # --- 窓 ---
    window(b, -1.35, FY, -1, 0.95, 1.2, 1.15, 'x', lit=True)
    window(b, -1.6, BY, 1, 0.95, 1.2, 1.15, 'x', lit=False); window(b, 1.4, BY, 1, 0.95, 1.2, 1.15, 'x', lit=True)
    window(b, 0.0, LX, -1, 1.0, 1.2, 1.05, 'y', lit=False)
    # --- ドア（段差・框・ハンドル）---
    dzb = Z0 + 0.13; dh = 2.0; dcx = (door_x0 + door_x1) / 2; dw = door_x1 - door_x0
    b.box('door', (dcx, FY - 0.02, dzb + dh / 2), (dw - 0.04, 0.06, dh - 0.03), col=tint(0.1))
    for i in range(4): b.box('door', (dcx - dw / 2 + (i + 0.5) * dw / 4, FY - 0.06, dzb + dh / 2), (0.012, 0.015, dh - 0.1), col=(0.25, 0.25, 0.25))
    for z in (0.35, dh - 0.35): b.box('iron', (dcx, FY - 0.07, dzb + z), (dw * 0.85, 0.015, 0.045))
    b.box('iron', (dcx + dw * 0.35, FY - 0.09, dzb + dh * 0.48), (0.035, 0.035, 0.14))
    for (da, dz, sa, sz) in ((0, dh / 2 + 0.07, dw + 0.28, 0.14), (-dw / 2 - 0.07, 0, 0.14, dh + 0.1), (dw / 2 + 0.07, 0, 0.14, dh + 0.1)):
        b.box('trim', (dcx + da, FY - T / 2 - 0.02, dzb + dh / 2 + dz), (sa, 0.1, sz), col=tint(0.08))
    b.box('stone', (dcx, FY - T / 2 - 0.42, 0.14), (dw + 0.6, 0.7, 0.28), col=(0.6, 0.6, 0.6), jit=0.08)         # 玄関の石段
    b.box('stone', (dcx, FY - T / 2 - 0.9, 0.07), (dw + 0.9, 0.5, 0.14), col=(0.55, 0.55, 0.55), jit=0.08)
    b.box('glow', (dcx - dw / 2 - 0.3, FY - T / 2 - 0.12, dzb + dh - 0.1), (0.12, 0.12, 0.2)); b.box('iron', (dcx - dw / 2 - 0.3, FY - T / 2 - 0.05, dzb + dh + 0.03), (0.16, 0.1, 0.03))   # 玄関灯
    # --- 屋根（薄い板＋縁の二重板＋破風板＋垂木の先＋棟板） ---
    rl = W + 2 * OVH
    L = (D / 2 + OVH) / math.cos(PITCH)
    for sgn in (-1, 1):
        d = Vector((0, sgn * math.cos(PITCH), math.sin(PITCH)))            # 軒→棟 ではなく 棟→軒 の逆: ここでは棟へ向かう向き*-sgn
        up = Vector((0, -sgn * math.cos(PITCH), math.sin(PITCH)))          # 軒(−sgn側)から棟へ
        eave = Vector((0, sgn * (D / 2 + OVH), ZE - OVH * math.tan(PITCH)))
        c = eave + up * (L / 2)
        nrm = Vector((0, sgn * math.sin(PITCH), math.cos(PITCH)))          # 屋根面の法線（上向き）
        rot = (sgn * PITCH if False else (-sgn) * (-PITCH) * 1, 0, 0)
        # 傾き: 面は y 方向に延びる板。X軸回りに回す。sgn=-1(前, y<0): 棟は +y → +z 上がり = Rx(+PITCH)
        ang = PITCH if sgn < 0 else -PITCH
        b.box('roof', c + nrm * 0.045, (rl, L, 0.09), (ang, 0, 0), col=tint(0.08), jit=0.1)
        # 軒先の二重板（先端の厚み＋水切り）
        b.box('roof', eave + up * 0.08 + nrm * 0.1, (rl + 0.04, 0.2, 0.04), (ang, 0, 0), col=(0.7, 0.7, 0.7), jit=0.1)
        # 垂木の先端
        for i in range(int(rl / 0.55) + 1):
            x = -rl / 2 + 0.15 + i * 0.55
            if x > rl / 2 - 0.1: break
            b.box('trim', (x, sgn * (D / 2 + OVH * 0.55), ZE - 0.06 - OVH * 0.55 * math.tan(PITCH) * 0.5), (0.07, OVH * 1.0, 0.1), (ang, 0, 0), col=tint(0.08))
        # 破風板（妻側の斜め板）
        for sx in (-1, 1):
            b.box('trim', c + nrm * 0.0 + Vector((sx * (rl / 2 + 0.01), 0, 0)) - nrm * 0.01, (0.05, L + 0.02, 0.2), (ang, 0, 0), col=tint(0.06))
        # 雪（不均一）
        e0 = eave + up * 0.14 + nrm * 0.095 + Vector((-rl / 2 * 0.99, 0, 0))
        b.snowgrid(e0, Vector((rl * 0.99, 0, 0)), up * (L - 0.14), 26, 12, amp=0.26 if sgn > 0 else 0.18, seed=3.3 if sgn > 0 else 9.1,
                   melt=0.0 if sgn > 0 else 1.0, lip=0.1 if sgn > 0 else 0.0)
    b.box('roof', (0, 0, RIDGE + 0.09), (rl + 0.06, 0.34, 0.07), (0, 0, 0), col=(0.7, 0.7, 0.7))              # 棟板
    # --- 煙突 ---
    cx_, cy_ = 1.5, 0.35
    ch0 = RIDGE - 0.9
    b.box('chim', (cx_, cy_, ch0 + (RIDGE + 1.15 - ch0) / 2), (0.5, 0.5, RIDGE + 1.15 - ch0), col=tint(0.15), jit=0.15)
    b.box('chim', (cx_, cy_, RIDGE + 1.15 + 0.04), (0.62, 0.62, 0.08), col=(0.6, 0.6, 0.6))
    b.box('iron', (cx_, cy_, RIDGE + 1.27), (0.36, 0.36, 0.06))
    b.snow((cx_, cy_, RIDGE + 1.22), (0.66, 0.66, 0.08), amp=0.05, cuts=4, seed=5.5, round_=0.2) if False else None
    # --- 地面の雪溜まり（基礎の周り、北側に厚く）＋ 薪 ---
    for (x, y, sx, sy, h, s) in ((-3.3, 0.5, 0.7, 1.4, 0.3, 1), (3.35, -0.8, 0.6, 1.1, 0.22, 2), (0.0, 2.55, 3.2, 0.5, 0.35, 3), (-2.2, -2.5, 1.2, 0.4, 0.18, 4), (2.9, 2.4, 0.9, 0.6, 0.28, 5)):
        b.blob((x, y, -0.02), (sx, sy, h), R.random() * 3, 0.2, s * 3.0)
    for row in range(3):
        for i in range(7 - row):
            b.cyl('wall', (W / 2 + 0.28 + row * 0.0, -1.0 + i * 0.24 + row * 0.12, 0.62 + row * 0.18 - 0.4 + 0.18), 0.1, 0.55, 'X', seg=8, col=tint(0.22), jit=0.2)
    # --- 仕上げ ---
    return b

def finish(b, name='hut'):
    objs = []
    BEV = {'wall': 0.0, 'trim': 0.012, 'roof': 0.01, 'stone': 0.0, 'door': 0.008, 'chim': 0.01, 'iron': 0.006, 'glass': 0.0, 'glow': 0.0, 'snow': 0.0}
    SIZE = {'wall': 1.0, 'trim': 1.0, 'roof': 0.6, 'stone': 1.2, 'door': 1.0, 'chim': 0.8, 'iron': 1.0, 'glass': 1.0, 'glow': 1.0, 'snow': 2.0}
    for k, bm in b.bm.items():
        if not bm.verts: bm.free(); continue
        if k != 'snow': bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        uv = bm.loops.layers.uv.new('UVMap'); s = 1.0 / SIZE[k]
        for f in bm.faces:
            n = f.normal; ax = max(range(3), key=lambda i: abs(n[i]))
            for l in f.loops:
                p = l.vert.co
                l[uv].uv = ((p.y, p.z) if ax == 0 else ((p.x, p.z) if ax == 1 else (p.x, p.y)))
                l[uv].uv = (l[uv].uv[0] * s, l[uv].uv[1] * s)
        me = bpy.data.meshes.new(name + '_' + k); bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new(name + '_' + k, me); o.data.materials.append(V.MATS[k]); sc.collection.objects.link(o)
        for p in me.polygons: p.use_smooth = k in ('snow', 'stone')
        if BEV[k] > 0:
            m = o.modifiers.new('b', 'BEVEL'); m.width = BEV[k]; m.segments = 2; m.limit_method = 'ANGLE'; m.angle_limit = math.radians(35)
            bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier='b')
        if k in ('trim', 'roof', 'door', 'chim', 'iron', 'wall'):
            bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
            bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35))
        objs.append(o)
    return objs

if __name__ == '__main__':
    objs = finish(build_hut())
    tris = 0
    for o in objs:
        me = o.data; me.calc_loop_triangles(); tris += len(me.loop_triangles)
    print('HUT tris', tris, {o.name: len(o.data.polygons) for o in objs})
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, 'hut.glb'), export_format='GLB', use_selection=True, export_apply=True, export_yup=True)
    # 確認用レンダ（Cycles低サンプル）
    co, so = V.setup_preview()
    for name, az, el in (('a', 28, 18), ('b', 210, 20)):
        V.shoot(co, (0, 0, 2.2), 17, az, el, 'hut_' + name, 30)
