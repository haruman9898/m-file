"""雪の村の建物生成（Blender bpy）。丸太小屋・納屋・見張り小屋・井戸・薪・柵を作り GLB と確認用PNGを出す。
実行: bpyenv/bin/python -I village.py -- <outdir>
ジオメトリ主体（丸太1本ずつ/板1枚ずつ/雪の塊）＋頂点カラーのばらつき。テクスチャ無し＝軽量。"""
import bpy, bmesh, math, sys, os, random
from mathutils import Vector, Matrix, Euler, noise

OUT = sys.argv[sys.argv.index('--') + 1] if '--' in sys.argv else '/tmp/vout'
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
R = random.Random(11)

# ---------- materials (Color Attribute × base) ----------
def mat(name, base, rough=0.8, metal=0.0, emit=None, vc=True):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if vc:
        ca = nt.nodes.new('ShaderNodeVertexColor'); ca.layer_name = 'Color'
        mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'
        mx.inputs[0].default_value = 1.0
        mx.inputs[6].default_value = (*base, 1); nt.links.new(ca.outputs['Color'], mx.inputs[7])
        nt.links.new(mx.outputs[2], b.inputs['Base Color'])
    else:
        b.inputs['Base Color'].default_value = (*base, 1)
    if emit:
        b.inputs['Emission Color'].default_value = (*emit, 1); b.inputs['Emission Strength'].default_value = 4.0
    return m
MATS = {
    'log':   mat('log',   (0.55, 0.36, 0.2), 0.85),
    'board': mat('board', (0.5, 0.33, 0.2), 0.85),
    'roof':  mat('roof',  (0.3, 0.22, 0.16), 0.9),
    'trim':  mat('trim',  (0.2, 0.3, 0.38), 0.7),       # 窓枠・鎧戸（青）
    'snow':  mat('snow',  (0.93, 0.96, 1.0), 0.95),
    'brick': mat('brick', (0.55, 0.25, 0.18), 0.9),
    'stone': mat('stone', (0.45, 0.45, 0.46), 0.95),
    'iron':  mat('iron',  (0.12, 0.12, 0.13), 0.5, 0.8),
    'glass': mat('glass', (0.06, 0.08, 0.1), 0.1, 0.0, vc=False),
    'glow':  mat('glow',  (1, 0.7, 0.35), 0.4, 0.0, emit=(1.0, 0.62, 0.25), vc=False),
    'hay':   mat('hay',   (0.75, 0.6, 0.25), 1.0),
}

# ---------- geometry accumulation ----------
class Builder:
    def __init__(self): self.bm = {k: bmesh.new() for k in MATS}
    def _col(self, k, geom, col, jit):
        bm = self.bm[k]; lay = bm.loops.layers.color.get('Color') or bm.loops.layers.color.new('Color')
        faces = {f for v in geom['verts'] for f in v.link_faces}
        j = 1 + R.uniform(-jit, jit)
        for f in faces:
            fj = j * (1 + R.uniform(-jit * 0.2, jit * 0.2))
            for l in f.loops: l[lay] = (min(1, col[0] * fj), min(1, col[1] * fj), min(1, col[2] * fj), 1)
    def box(self, k, c, s, rot=(0, 0, 0), col=(1, 1, 1), jit=0.12):
        M = Matrix.Translation(c) @ Euler(rot, 'XYZ').to_matrix().to_4x4() @ Matrix.Diagonal((*s, 1))
        g = bmesh.ops.create_cube(self.bm[k], size=1.0, matrix=M); self._col(k, g, col, jit)
    def cyl(self, k, c, r, h, axis='Z', seg=8, col=(1, 1, 1), jit=0.12, r2=None, rz=0.0):
        rot = {'Z': (0, 0, rz), 'X': (0, math.pi / 2, 0), 'Y': (math.pi / 2, 0, 0)}[axis]
        M = Matrix.Translation(c) @ Euler(rot, 'XYZ').to_matrix().to_4x4()
        g = bmesh.ops.create_cone(self.bm[k], cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=h, matrix=M)
        self._col(k, g, col, jit)
    def snow(self, c, s, rot=(0, 0, 0), amp=0.08, cuts=5, seed=0, col=(1, 1, 1), round_=0.25):
        """雪の塊：細分した箱の上面をノイズで盛り、縁を丸める"""
        bm = self.bm['snow']
        tmp = bmesh.new(); bmesh.ops.create_cube(tmp, size=1.0)
        bmesh.ops.subdivide_edges(tmp, edges=tmp.edges[:], cuts=cuts, use_grid_fill=True)
        for v in tmp.verts:
            p = v.co.copy(); x, y, z = p
            e = max(abs(x), abs(y)) * 2  # 0..1 縁に近いほど1
            if z > 0:
                n = noise.noise(Vector((x * s[0] * 1.6 + seed, y * s[1] * 1.6, 3.1)))
                v.co.z = z + (n * 0.5 + 0.5) * amp / max(s[2], 1e-3) * (1 - 0.6 * e)
                v.co.z -= round_ * e ** 3 * 0.5          # 縁を垂らして丸く
            else:
                v.co.z = z + round_ * e ** 3 * 0.4
        M = Matrix.Translation(c) @ Euler(rot, 'XYZ').to_matrix().to_4x4() @ Matrix.Diagonal((*s, 1))
        bmesh.ops.transform(tmp, matrix=M, verts=tmp.verts)
        lay = bm.loops.layers.color.get('Color') or bm.loops.layers.color.new('Color')
        vm = {}
        for v in tmp.verts: vm[v] = bm.verts.new(v.co)
        for f in tmp.faces:
            nf = bm.faces.new([vm[v] for v in f.verts])
            for l in nf.loops: l[lay] = (*col, 1)
        tmp.free()
    def blob(self, c, s, rot=0.0, amp=0.15, seed=0):
        """雪だまり：半球状の塊（下半分は地面の下）"""
        bm = self.bm['snow']; lay = bm.loops.layers.color.get('Color') or bm.loops.layers.color.new('Color')
        tmp = bmesh.new(); bmesh.ops.create_uvsphere(tmp, u_segments=20, v_segments=12, radius=1.0)
        for v in tmp.verts:
            n = noise.noise(Vector((v.co.x * 1.3 + seed, v.co.y * 1.3, v.co.z * 1.3))) * amp
            v.co *= (1 + n)
            if v.co.z < 0: v.co.z *= 0.2
        M = Matrix.Translation(c) @ Euler((0, 0, rot), 'XYZ').to_matrix().to_4x4() @ Matrix.Diagonal((*s, 1))
        bmesh.ops.transform(tmp, matrix=M, verts=tmp.verts)
        vm = {v: bm.verts.new(v.co) for v in tmp.verts}
        for f in tmp.faces:
            nf = bm.faces.new([vm[v] for v in f.verts])
            for l in nf.loops: l[lay] = (1, 1, 1, 1)
        tmp.free()
    def finish(self, name):
        objs = []
        for k, bm in self.bm.items():
            if not bm.verts: bm.free(); continue
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
            me = bpy.data.meshes.new(name + '_' + k); bm.to_mesh(me); bm.free()
            for p in me.polygons: p.use_smooth = (k == 'snow')
            o = bpy.data.objects.new(name + '_' + k, me); o.data.materials.append(MATS[k])
            sc.collection.objects.link(o); objs.append(o)
        return objs

def jitter_col(base, a=0.08):
    k = 1 + R.uniform(-a, a)
    return tuple(max(0, min(1, c * k)) for c in base)

# ---------- parts ----------
def log_wall(b, w, d, h, r=0.16, notch=0.12, door=None, windows=()):
    """丸太壁：角で交差する横積み丸太。door/windows は (中心x, 幅, 下端z, 高さ) で壁Y=-d/2側(正面)に開口"""
    rows = int(h / (r * 1.75))
    for i in range(rows):
        z = r + i * r * 1.75
        for (axis, L, c, flip) in (('X', w + 2 * notch, (0, -d / 2, z), 1), ('X', w + 2 * notch, (0, d / 2, z), 1),
                                   ('Y', d + 2 * notch, (-w / 2, 0, z + r * 0.87), 1), ('Y', d + 2 * notch, (w / 2, 0, z + r * 0.87), 1)):
            if axis == 'X' and c[1] < 0:        # 正面：開口で分割
                holes = []
                if door: holes.append((door[0] - door[1] / 2, door[0] + door[1] / 2, door[2], door[3]))
                for wi in windows: holes.append((wi[0] - wi[1] / 2, wi[0] + wi[1] / 2, wi[2], wi[3]))
                cuts = [(-L / 2, L / 2)]
                for (x0, x1, z0, hh) in holes:
                    if z + r > z0 and z - r < z0 + hh:
                        nc = []
                        for (a, bb) in cuts:
                            if x1 <= a or x0 >= bb: nc.append((a, bb)); continue
                            if x0 > a: nc.append((a, x0))
                            if x1 < bb: nc.append((x1, bb))
                        cuts = nc
                for (a, bb) in cuts:
                    if bb - a > 0.05: b.cyl('log', (c[0] + (a + bb) / 2, c[1], c[2]), r * R.uniform(0.96, 1.04), bb - a, 'X', col=jitter_col((1, 1, 1), 0.18))
            else:
                b.cyl('log', c if axis == 'X' else c, r * R.uniform(0.96, 1.04), L, axis, col=jitter_col((1, 1, 1), 0.18))
    return rows

def gable(b, w, d, h0, rise, r=0.16, overhang=0.45, thick=0.1, snow_amp=0.12, ridge_axis='X', snow=True):
    """切妻屋根：屋根板2枚＋棟木＋妻壁の三角（板）＋雪"""
    ang = math.atan2(rise, d / 2 + overhang)
    L = w + 2 * overhang
    slope = math.hypot(rise, d / 2 + overhang)
    for sgn in (-1, 1):
        cy = sgn * ((d / 2 + overhang) / 2)
        cz = h0 + rise - rise / 2 + thick / 2
        b.box('roof', (0, cy, cz), (L, slope + 0.05, thick), (-sgn * ang * -1 if False else sgn * -ang, 0, 0), col=jitter_col((1, 1, 1), 0.1))
        # 屋根板の段（小さな縦目地）
        for i in range(int(L / 0.28)):
            x = -L / 2 + 0.14 + i * 0.28
            b.box('roof', (x, cy, cz + thick / 2 + 0.01), (0.03, slope, 0.02), (sgn * -ang, 0, 0), col=(0.3, 0.3, 0.3), jit=0.2)
        if snow:
            sz = cz + thick / 2 + snow_amp * 0.3
            b.snow((0, cy * 1.02, sz + 0.02), (L * 1.01, slope * 0.99, 0.14), (sgn * -ang, 0, 0), amp=snow_amp, cuts=9, seed=R.random() * 50)
    b.cyl('log', (0, 0, h0 + rise + 0.02), 0.11, L + 0.1, 'X', col=(0.8, 0.8, 0.8))
    if snow: b.snow((0, 0, h0 + rise + 0.2), (L * 0.98, 0.5, 0.14), (0, 0, 0), amp=0.1, cuts=9, seed=3)
    # 妻壁（三角を横板で埋める）
    n = int(rise / 0.17)
    for sx in (-1, 1):
        for i in range(n):
            z = h0 + 0.09 + i * 0.17
            wd = (d + 0.2) * (1 - (i * 0.17) / rise)
            if wd > 0.15: b.box('board', (sx * (w / 2), 0, z), (0.1, wd, 0.16), col=jitter_col((1, 1, 1), 0.15))
    # つらら
    for sgn in (-1, 1):
        ey = sgn * (d / 2 + overhang - 0.03); ez = h0 + thick * 0.2
        for i in range(int(L / 0.45)):
            if R.random() < 0.55:
                x = -L / 2 + 0.25 + i * 0.45 + R.uniform(-0.1, 0.1); ln = R.uniform(0.12, 0.45)
                b.cyl('snow', (x, ey, ez - ln / 2), 0.025, ln, 'Z', seg=5, r2=0.002, col=(0.8, 0.9, 1), jit=0.05)

def window(b, cx, y, zb, w=0.7, h=0.9, face=-1, lit=True, shutters=True):
    t = 0.1; f = face
    b.box('glow' if lit else 'glass', (cx, y + f * 0.02, zb + h / 2), (w - 0.1, 0.04, h - 0.1))
    for (dx, dz, sx, sz) in ((0, h / 2 + 0.04, w + 0.16, 0.08), (0, -h / 2 - 0.04, w + 0.16, 0.08), (-w / 2 - 0.04, 0, 0.08, h + 0.16), (w / 2 + 0.04, 0, 0.08, h + 0.16), (0, 0, 0.05, h), (0, 0, w, 0.05)):
        b.box('trim', (cx + dx, y + f * t / 2, zb + h / 2 + dz), (sx, t, sz), col=jitter_col((1, 1, 1), 0.1))
    if shutters:
        for sg in (-1, 1):
            b.box('trim', (cx + sg * (w / 2 + 0.3), y + f * t, zb + h / 2), (0.34, 0.05, h + 0.12), col=jitter_col((1, 1, 1), 0.12))
    b.snow((cx, y + f * 0.13, zb - 0.1), (w + 0.35, 0.22, 0.07), amp=0.05, cuts=4, seed=R.random() * 20, round_=0.1)   # 窓台の雪

def door(b, cx, y, w=1.0, h=1.9, face=-1):
    b.box('board', (cx, y + face * 0.04, h / 2), (w, 0.08, h), col=(0.75, 0.6, 0.5))
    for i in range(5): b.box('board', (cx - w / 2 + (i + 0.5) * w / 5, y + face * 0.09, h / 2), (0.015, 0.02, h), col=(0.3, 0.3, 0.3))
    for z in (0.35, h - 0.35): b.box('iron', (cx, y + face * 0.1, z), (w * 0.9, 0.02, 0.05))
    b.box('iron', (cx + w * 0.35, y + face * 0.11, h * 0.5), (0.04, 0.04, 0.12))
    for (dx, dz, sx, sz) in ((0, h / 2 + 0.07, w + 0.3, 0.14), (-w / 2 - 0.07, 0, 0.14, h + 0.1), (w / 2 + 0.07, 0, 0.14, h + 0.1)):
        b.box('trim', (cx + dx, y + face * 0.07, h / 2 + dz), (sx, 0.12, sz), col=jitter_col((1, 1, 1), 0.1))
    # ポーチ：階段＋雪
    b.box('board', (cx, y + face * 0.55, 0.12), (w + 0.5, 0.9, 0.24), col=(0.7, 0.55, 0.45))
    b.snow((cx, y + face * 0.55, 0.26), (w + 0.7, 1.05, 0.1), amp=0.1, cuts=5, seed=R.random() * 20)
    # ひさし
    for sg in (-1, 1): b.box('board', (cx + sg * (w / 2 + 0.3), y + face * 0.7, 1.0), (0.1, 0.1, 2.0))
    b.box('roof', (cx, y + face * 0.7, 2.05), (w + 1.0, 1.2, 0.08), (face * 0.12, 0, 0))
    b.snow((cx, y + face * 0.7, 2.15), (w + 1.05, 1.2, 0.1), (face * 0.12, 0, 0), amp=0.08, cuts=5, seed=R.random() * 20)

def chimney(b, x, y, z0, h=1.7, w=0.55):
    b.box('brick', (x, y, z0 + h / 2), (w, w, h), col=jitter_col((1, 1, 1), 0.25), jit=0.25)
    for i in range(int(h / 0.12)):
        b.box('brick', (x, y, z0 + 0.08 + i * 0.12), (w + 0.03, w + 0.03, 0.02), col=(0.8, 0.8, 0.8))
    b.box('stone', (x, y, z0 + h + 0.05), (w + 0.22, w + 0.22, 0.1))
    b.snow((x, y, z0 + h + 0.12), (w + 0.28, w + 0.28, 0.14), amp=0.1, cuts=4, seed=R.random() * 20)

def foundation(b, w, d, hgt=0.3):
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.box('stone', (sx * w / 2, sy * d / 2, hgt / 2 - 0.05), (0.7, 0.7, hgt + 0.1), (0, 0, R.uniform(-0.3, 0.3)), col=jitter_col((1, 1, 1), 0.2), jit=0.2)
    b.box('stone', (0, 0, -0.1), (w + 0.5, d + 0.5, 0.25), col=(0.7, 0.7, 0.7))

def snowdrift(b, w, d, side=-1):
    for i in range(7):
        x = R.uniform(-w / 2 - 0.5, w / 2 + 0.5)
        y = (d / 2 + 0.2) * (side if R.random() < 0.7 else -side) + R.uniform(-0.4, 0.4)
        b.blob((x, y, 0.0), (R.uniform(0.8, 1.6), R.uniform(0.5, 1.0), R.uniform(0.3, 0.6)), R.uniform(0, 3), seed=R.random() * 50)

def woodpile(b, c, w=1.6, rows=4, cols=8, rot=0):
    for i in range(rows):
        for j in range(cols):
            if i == rows - 1 and R.random() < 0.3: continue
            x = -w / 2 + j * (w / cols) + (0.5 * w / cols if i % 2 else 0)
            b.cyl('log', (c[0] + x * math.cos(rot), c[1] + x * math.sin(rot), 0.1 + i * 0.17), 0.09 * R.uniform(0.85, 1.1), 0.7, 'Y' if rot == 0 else 'X', seg=7, col=jitter_col((1, 1, 1), 0.25), jit=0.25)
    b.snow((c[0], c[1], 0.15 + rows * 0.17), (w * 1.05, 0.85, 0.1), (0, 0, rot), amp=0.1, cuts=6, seed=R.random() * 20)
    for sx in (-1, 1): b.box('board', (c[0] + sx * (w / 2 + 0.08) * math.cos(rot), c[1] + sx * (w / 2 + 0.08) * math.sin(rot), 0.45), (0.06, 0.06, 0.9))

# ---------- buildings ----------
def build_house():
    b = Builder(); w, d, h = 6.4, 5.0, 2.6
    foundation(b, w, d)
    rows = log_wall(b, w, d, h, door=(-1.5, 1.0, 0.0, 1.9), windows=[(0.7, 0.8, 1.0, 1.0), (2.3, 0.8, 1.0, 1.0)])
    top = rows * 0.16 * 1.75 + 0.1
    gable(b, w, d, top, 1.9)
    door(b, -1.5, -d / 2 - 0.05)
    window(b, 0.7, -d / 2 - 0.08, 1.0); window(b, 2.3, -d / 2 - 0.08, 1.0)
    window(b, -1.2, d / 2 + 0.2, 1.0, lit=True, face=1)
    chimney(b, 1.6, 0.8, top + 0.8, 2.0)
    snowdrift(b, w, d); woodpile(b, (w / 2 + 0.2, 0.2), rot=math.pi / 2, w=1.6)
    return b.finish('house')

def build_barn():
    b = Builder(); w, d, h = 9.0, 6.4, 3.4
    foundation(b, w, d, 0.4)
    # 縦板＋目地板の壁
    for (c, size, face) in (((0, -d / 2, h / 2 + 0.2), (w, 0.14, h), -1), ((0, d / 2, h / 2 + 0.2), (w, 0.14, h), 1)):
        n = int(w / 0.3)
        for i in range(n):
            x = -w / 2 + 0.15 + i * 0.3
            b.box('board', (x, c[1], c[2] + R.uniform(-0.03, 0.03)), (0.28, 0.14, h), col=jitter_col((0.85, 0.5, 0.4), 0.2), jit=0.2)
        for z in (0.5, h * 0.5 + 0.2, h):
            b.box('board', (0, c[1] + face * 0.09, z), (w, 0.04, 0.12), col=(0.4, 0.3, 0.25))
    for sx in (-1, 1):
        n = int(d / 0.3)
        for i in range(n):
            b.box('board', (sx * w / 2, -d / 2 + 0.15 + i * 0.3, h / 2 + 0.2), (0.14, 0.28, h), col=jitter_col((0.85, 0.5, 0.4), 0.2), jit=0.2)
    gable(b, w, d, h + 0.2, 2.2, overhang=0.6, snow_amp=0.18)
    # 大扉（正面 -Y）
    dw = 3.0; dh = 2.8
    for sg in (-1, 1):
        b.box('board', (sg * dw / 4, -d / 2 - 0.12, dh / 2 + 0.2), (dw / 2 - 0.04, 0.08, dh), col=(0.78, 0.55, 0.45))
        for t in (-1, 1):   # X ブレース
            b.box('trim', (sg * dw / 4, -d / 2 - 0.18, dh / 2 + 0.2), (math.hypot(dw / 2, dh) * 0.98, 0.04, 0.12), (0, t * math.atan2(dh, dw / 2), 0), col=(0.2, 0.3, 0.38))
        for z in (0.7, dh - 0.3): b.box('iron', (sg * dw / 4, -d / 2 - 0.2, z), (dw / 2, 0.03, 0.08))
    b.box('trim', (0, -d / 2 - 0.13, dh + 0.3), (dw + 0.3, 0.12, 0.14), col=(0.2, 0.3, 0.38))
    b.box('stone', (0, -d / 2 - 0.9, 0.0), (dw + 1.2, 2.2, 0.2))
    b.snow((0, -d / 2 - 0.9, 0.12), (dw + 1.6, 2.3, 0.16), amp=0.14, cuts=6, seed=7)
    # 干し草ロフト（妻側 +X）
    b.box('trim', (w / 2 + 0.1, 0, h + 1.0), (0.08, 1.3, 1.3), col=(0.2, 0.3, 0.38), jit=0.05)
    b.box('hay', (w / 2 + 0.15, 0, h + 1.0), (0.06, 1.1, 1.1), col=(1, 1, 1), jit=0.0)
    b.box('board', (w / 2 + 0.7, 0, h + 2.0), (1.4, 0.1, 0.1)); b.cyl('iron', (w / 2 + 1.3, 0, h + 1.85), 0.1, 0.06, 'Y')
    # 小窓（側面）
    for y in (-1.6, 1.6): window(b, 0, 0, 0, 0, 0) if False else None
    for y in (-1.6, 1.6):
        b.box('glow', (w / 2 + 0.09, y, 2.4), (0.04, 0.5, 0.6)); b.box('trim', (w / 2 + 0.12, y, 2.4), (0.05, 0.7, 0.8), col=(0.2, 0.3, 0.38))
    snowdrift(b, w, d); snowdrift(b, w, d, 1)
    return b.finish('barn')

def build_tower():
    b = Builder(); s = 2.2; hh = 5.2
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.box('log', (sx * s / 2, sy * s / 2, hh / 2), (0.28, 0.28, hh), (sy * 0.05 * -sx * 0, 0, 0), col=jitter_col((1, 1, 1), 0.2))
            b.box('stone', (sx * s / 2, sy * s / 2, 0.1), (0.5, 0.5, 0.3), col=(0.8, 0.8, 0.8))
    for z in (0.9, 2.4, 3.9):
        for (c, sz) in (((0, -s / 2, z), (s, 0.14, 0.14)), ((0, s / 2, z), (s, 0.14, 0.14)), ((-s / 2, 0, z), (0.14, s, 0.14)), ((s / 2, 0, z), (0.14, s, 0.14))):
            b.box('board', c, sz)
    for (sg, ang) in ((-1, 0.9), (1, -0.9)):   # 筋交い
        b.box('board', (0, -s / 2 - 0.1, 1.65), (0.1, 0.1, math.hypot(s, 1.5)), (0, 0, 0)) if False else None
    for sg in (-1, 1):
        b.box('board', (0, sg * s / 2, 1.65), (math.hypot(s, 1.5), 0.1, 0.1), (0, math.atan2(1.5, s) * sg, 0), col=(0.8, 0.8, 0.8))
    # はしご
    for sx in (-0.2, 0.2): b.box('board', (sx, -s / 2 - 0.25, 2.0), (0.08, 0.08, 4.0), (-0.12, 0, 0))
    for i in range(14): b.box('board', (0, -s / 2 - 0.25 - 0.04 * 0, 0.3 + i * 0.28), (0.4, 0.06, 0.06), (-0.12, 0, 0))
    # 見張り台
    pz = hh
    b.box('board', (0, 0, pz), (s + 0.9, s + 0.9, 0.16), col=(0.85, 0.7, 0.6))
    for i in range(6): b.box('board', (0, -1.2 + i * 0.48, pz + 0.09), (s + 0.88, 0.02, 0.02), col=(0.3, 0.3, 0.3))
    for (c, sz) in (((0, -(s + 0.9) / 2, pz + 0.55), (s + 0.9, 0.1, 0.9)), ((0, (s + 0.9) / 2, pz + 0.55), (s + 0.9, 0.1, 0.9)), ((-(s + 0.9) / 2, 0, pz + 0.55), (0.1, s + 0.9, 0.9)), (((s + 0.9) / 2, 0, pz + 0.55), (0.1, s + 0.9, 0.9))):
        for i in range(5):
            b.box('board', (c[0] + (0 if sz[0] < 0.2 else 0), c[1], c[2] - 0.35 + i * 0.18), (sz[0], sz[1], 0.14) if True else sz, col=jitter_col((1, 1, 1), 0.15))
    for sx in (-1, 1):
        for sy in (-1, 1): b.box('log', (sx * (s + 0.7) / 2, sy * (s + 0.7) / 2, pz + 1.45), (0.14, 0.14, 1.9))
    # 屋根（四角錐）＋雪
    rz = pz + 2.4
    b.cyl('roof', (0, 0, rz + 0.2), 2.05, 0.9, 'Z', seg=4, r2=0.06, rz=math.pi / 4, col=(1, 1, 1), jit=0.05)
    b.cyl('snow', (0, 0, rz + 0.3), 1.95, 0.85, 'Z', seg=4, r2=0.08, rz=math.pi / 4, col=(1, 1, 1), jit=0.0)
    b.box('board', (0, 0, rz - 0.3), (2.6, 2.6, 0.08))
    for i in range(4): b.blob((1.25 * math.cos(i * 1.57 + 0.78), 1.25 * math.sin(i * 1.57 + 0.78), rz - 0.12), (0.5, 0.5, 0.18), seed=i)
    b.cyl('iron', (0, 0, rz + 1.0), 0.03, 0.8, 'Z', seg=5)
    b.box('glow', (0, 0, pz + 0.6), (0.3, 0.3, 0.3))   # ランタン
    snowdrift(b, s, s)
    return b.finish('tower')

def build_props():
    b = Builder()
    # 井戸
    b.cyl('stone', (0, 0, 0.45), 0.8, 0.9, 'Z', seg=14, col=(0.85, 0.85, 0.85), jit=0.2)
    for i in range(14):
        a = i * 2 * math.pi / 14; b.box('stone', (0.8 * math.cos(a), 0.8 * math.sin(a), 0.5), (0.34, 0.22, 0.9), (0, 0, a + math.pi / 2), col=jitter_col((1, 1, 1), 0.25), jit=0.25)
    b.cyl('snow', (0, 0, 0.88), 0.62, 0.06, 'Z', seg=14, col=(0.2, 0.25, 0.3))
    for sx in (-1, 1): b.box('log', (sx * 0.85, 0, 1.4), (0.14, 0.14, 2.0))
    b.cyl('log', (0, 0, 1.0), 0.07, 1.8, 'X', col=(0.8, 0.8, 0.8))
    for sg in (-1, 1): b.box('roof', (0, sg * 0.5, 2.55), (2.0, 1.2, 0.07), (-sg * 0.7, 0, 0))
    for sg in (-1, 1): b.snow((0, sg * 0.5, 2.6), (2.05, 1.2, 0.1), (-sg * 0.7, 0, 0), amp=0.1, cuts=6, seed=sg + 4)
    b.cyl('iron', (0.25, 0, 0.55), 0.18, 0.28, 'Z', seg=10)
    b.blob((0, 0, 0.0), (1.9, 1.9, 0.35), seed=1)
    return b.finish('well')

def build_fence():
    b = Builder(); n = 8; sp = 1.6
    for i in range(n + 1):
        x = i * sp; b.box('log', (x, 0, 0.55 + R.uniform(-0.05, 0.05)), (0.13, 0.13, 1.15), (R.uniform(-0.05, 0.05), R.uniform(-0.05, 0.05), 0), col=jitter_col((1, 1, 1), 0.25), jit=0.2)
        b.snow((x, 0, 1.14), (0.22, 0.22, 0.08), amp=0.08, cuts=2, seed=i)
    for z in (0.45, 0.85):
        for i in range(n):
            b.box('board', ((i + 0.5) * sp, 0, z + R.uniform(-0.02, 0.02)), (sp * 0.98, 0.07, 0.11), (0, R.uniform(-0.03, 0.03), 0), col=jitter_col((1, 1, 1), 0.2), jit=0.2)
            b.snow(((i + 0.5) * sp, 0, z + 0.07), (sp * 0.9, 0.12, 0.05), amp=0.05, cuts=5, seed=i * 3 + z * 10, round_=0.1)
    return b.finish('fence')

# ---------- preview & export ----------
def clear():
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)

def setup_preview(w=1280, h=720):
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 32; sc.cycles.use_denoising = True
    sc.render.resolution_x = w; sc.render.resolution_y = h
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'None'; sc.view_settings.exposure = 0.0
    world = bpy.data.worlds.new('w'); sc.world = world; world.use_nodes = True
    bg = world.node_tree.nodes['Background']; bg.inputs[0].default_value = (0.7, 0.8, 0.95, 1); bg.inputs[1].default_value = 1.1
    sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 4.0; sun.angle = 0.05
    so = bpy.data.objects.new('sun', sun); so.rotation_euler = (math.radians(58), 0, math.radians(-35)); sc.collection.objects.link(so)
    gm = bpy.data.meshes.new('g'); bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=2, y_segments=2, size=40); bm.to_mesh(gm); bm.free()
    g = bpy.data.objects.new('preview_ground', gm); sc.collection.objects.link(g)
    gmat = bpy.data.materials.new('gs'); gmat.use_nodes = True; gmat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.92, 0.95, 1, 1)
    gmat.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.95; g.data.materials.append(gmat)
    cam = bpy.data.cameras.new('cam'); co = bpy.data.objects.new('cam', cam); sc.collection.objects.link(co); sc.camera = co
    return co, so

def shoot(co, target, dist, az, el, name, fov=30):
    co.data.angle = math.radians(fov)
    a, e = math.radians(az), math.radians(el)
    co.location = Vector(target) + Vector((dist * math.cos(e) * math.sin(a), -dist * math.cos(e) * math.cos(a), dist * math.sin(e)))
    d = Vector(target) - co.location; co.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = os.path.join(OUT, name + '.png'); bpy.ops.render.render(write_still=True)

def export(objs, name):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, name + '.glb'), export_format='GLB', use_selection=True, export_apply=True, export_yup=True)
    tris = sum(len(o.data.polygons) for o in objs)
    print(name, 'objs', len(objs), 'faces', tris)

if __name__ == '__main__':
    co, so = setup_preview()
    specs = [('house', build_house, (0, 0, 2.3), 15, 38, 28), ('barn', build_barn, (0, 0, 2.6), 20, 38, 26),
             ('tower', build_tower, (0, 0, 3.5), 15, 35, 26), ('well', build_props, (0, 0, 1.2), 8, 35, 28), ('fence', build_fence, (6.4, 0, 0.6), 14, 30, 24)]
    only = os.environ.get('ONLY')
    for name, fn, tgt, dist, az, el in specs:
        if only and name != only: continue
        objs = fn(); export(objs, name)
        dist *= 2.1; shoot(co, tgt, dist, az, el, name + '_a'); shoot(co, tgt, dist, az + 140, el - 6, name + '_b')
        for o in objs: bpy.data.objects.remove(o, do_unlink=True)
