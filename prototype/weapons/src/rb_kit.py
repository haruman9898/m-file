import os
"""パーツ構築キット（純Python頂点リスト→最後に1メッシュ化）。座標は各パーツのローカル(=ピボット原点)。
右手側(-X)は左(+X)を作って mirror=True で鏡像にする。"""
import math, bpy, bmesh
from mathutils import Vector, Matrix, Euler
from contextlib import contextmanager

ARM, ARM2, DARK, JNT, GLS, YEL, BLK, LMP = range(8)
MAT_DEF = [  # name, base color(linear), metallic, roughness, emission
    ('armor_olive',  (0.070, 0.078, 0.058), 0.55, 0.62, None),
    ('armor_grey',   (0.060, 0.064, 0.060), 0.55, 0.58, None),
    ('dark_metal',   (0.030, 0.032, 0.036), 0.85, 0.42, None),
    ('polished',     (0.42, 0.41, 0.39),    1.0,  0.16, None),
    ('sensor_glass', (0.006, 0.012, 0.016), 0.0,  0.04, ((0.02, 0.55, 0.60), 0.12)),
    ('warn_yellow',  (0.62, 0.36, 0.02),    0.0,  0.55, None),
    ('rubber_black', (0.012, 0.012, 0.013), 0.0,  0.55, None),
    ('lamp_orange',  (0.50, 0.14, 0.02),    0.0,  0.35, ((0.9, 0.25, 0.03), 0.5)),
]

def make_materials():
    mats = []
    for n, col, met, rough, em in MAT_DEF:
        m = bpy.data.materials.new(n); m.use_nodes = True
        b = m.node_tree.nodes['Principled BSDF']
        b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Metallic'].default_value = met; b.inputs['Roughness'].default_value = rough
        if em:
            b.inputs['Emission Color'].default_value = (*em[0], 1); b.inputs['Emission Strength'].default_value = em[1]
        mats.append(m)
    return mats

def rotm(r):
    return Euler([math.radians(a) for a in r], 'XYZ').to_matrix().to_4x4()

_FACE = {  # (u, v, n) 軸
    '-y': ((1, 0, 0), (0, 0, 1), (0, -1, 0)), '+y': ((-1, 0, 0), (0, 0, 1), (0, 1, 0)),
    '-x': ((0, -1, 0), (0, 0, 1), (-1, 0, 0)), '+x': ((0, 1, 0), (0, 0, 1), (1, 0, 0)),
    '+z': ((1, 0, 0), (0, 1, 0), (0, 0, 1)), '-z': ((1, 0, 0), (0, -1, 0), (0, 0, -1)),
}
def fmat(face):
    u, v, n = _FACE[face]
    return Matrix(((u[0], v[0], n[0], 0), (u[1], v[1], n[1], 0), (u[2], v[2], n[2], 0), (0, 0, 0, 1)))

def chamfer_rect(w, h, cut):
    c = min(cut, w * .45, h * .45); a, b = w / 2, h / 2
    if c <= 1e-5: return [(-a, -b), (a, -b), (a, b), (-a, b)]
    return [(-a + c, -b), (a - c, -b), (a, -b + c), (a, b - c), (a - c, b), (-a + c, b), (-a, b - c), (-a, -b + c)]

def trap(wt, wb, h, cut=0.0):
    a, b, c = wt / 2, wb / 2, h / 2
    if cut <= 1e-5: return [(-b, -c), (b, -c), (a, c), (-a, c)]
    k = cut
    return [(-b + k, -c), (b - k, -c), (b, -c + k), (a, c - k), (a - k, c), (-a + k, c), (-a, c - k), (-b, -c + k)]

def clip_poly(poly, w, h):  # Sutherland-Hodgman で矩形(中心原点)にクリップ
    def clip(pts, inside, inter):
        out = []
        for i in range(len(pts)):
            p, q = pts[i], pts[(i + 1) % len(pts)]
            if inside(q):
                if not inside(p): out.append(inter(p, q))
                out.append(q)
            elif inside(p): out.append(inter(p, q))
        return out
    a, b = w / 2, h / 2
    def ix(xv):
        return lambda p, q: (xv, p[1] + (q[1] - p[1]) * (xv - p[0]) / (q[0] - p[0]))
    def iy(yv):
        return lambda p, q: (p[0] + (q[0] - p[0]) * (yv - p[1]) / (q[1] - p[1]), yv)
    pts = list(poly)
    for ins, it in ((lambda p: p[0] >= -a, ix(-a)), (lambda p: p[0] <= a, ix(a)), (lambda p: p[1] >= -b, iy(-b)), (lambda p: p[1] <= b, iy(b))):
        if not pts: break
        pts = clip(pts, ins, it)
    return pts

class PB:
    def __init__(s, name, pivot=(0, 0, 0), W=None):
        s.name = name; s.pivot = Vector(pivot); s.W = W if W is not None else Matrix.Translation(pivot)
        s.V = []; s.F = []; s.M = []; s.S = []; s.stack = [Matrix.Identity(4)]
        s.empties = []
    # ---------- 低レベル ----------
    @contextmanager
    def grp(s, c=(0, 0, 0), r=(0, 0, 0), T=None):
        M = s.stack[-1] @ (T if T is not None else Matrix.Translation(c) @ rotm(r))
        s.stack.append(M)
        try: yield
        finally: s.stack.pop()
    def _add(s, verts, faces, mat, smooth=False, T=None):
        M = s.stack[-1] if T is None else s.stack[-1] @ T
        o = len(s.V)
        s.V.extend([tuple(M @ Vector(v)) for v in verts])
        s.F.extend([tuple(i + o for i in f) for f in faces]); s.M.extend([mat] * len(faces))
        s.S.extend([smooth] * len(faces) if not isinstance(smooth, list) else smooth)
    # ---------- プリミティブ ----------
    def box(s, c, size, m=ARM, b=0.004, r=(0, 0, 0), tp=None, tb=None):
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
        sx, sy, sz = size
        for v in bm.verts:
            x, y, z = v.co.x, v.co.y, v.co.z
            if z > 0 and tp: x *= tp[0]; y *= tp[1]
            if z < 0 and tb: x *= tb[0]; y *= tb[1]
            v.co = Vector((x * sx, y * sy, z * sz))
        bb = min(b, min(size) * .45)
        if bb > 1e-5: bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bb, offset_type='OFFSET', segments=1, affect='EDGES')
        bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
        V = [v.co[:] for v in bm.verts]; F = [tuple(v.index for v in f.verts) for f in bm.faces]; bm.free()
        s._add(V, F, m, False, Matrix.Translation(c) @ rotm(r))
    def prism(s, c, poly, t, m=ARM, face='-y', r=(0, 0, 0), off=0.0):
        n = len(poly); V = []
        for z in (-t / 2, t / 2):
            V += [(p[0], p[1], z + off) for p in poly]
        F = [tuple(range(n, 2 * n)), tuple(reversed(range(n)))]
        for i in range(n):
            j = (i + 1) % n; F.append((i, j, n + j, n + i))
        s._add(V, F, m, False, Matrix.Translation(c) @ fmat(face) @ rotm(r))
    def plate(s, c, w, h, t, face='-y', m=ARM, cut=0.008, r=(0, 0, 0)):
        s.prism(c, chamfer_rect(w, h, cut), t, m, face, r)
    def cyl(s, p0, p1, r, m=DARK, seg=14, r2=None, caps=True):
        p0 = Vector(p0); p1 = Vector(p1); d = p1 - p0; L = d.length
        if L < 1e-6: return
        R = Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix().to_4x4()
        r2 = r if r2 is None else r2
        V = []; F = []
        for z, rr in ((0, r), (L, r2)):
            V += [(rr * math.cos(2 * math.pi * i / seg), rr * math.sin(2 * math.pi * i / seg), z) for i in range(seg)]
        for i in range(seg):
            j = (i + 1) % seg; F.append((i, j, seg + j, seg + i))
        s._add(V, F, m, True, Matrix.Translation(p0) @ R)
        if caps:
            for z, rr, rev in ((0, r, True), (L, r2, False)):
                if rr < 1e-6: continue
                vv = [(rr * math.cos(2 * math.pi * i / seg), rr * math.sin(2 * math.pi * i / seg), z) for i in range(seg)]
                ff = [tuple(reversed(range(seg))) if rev else tuple(range(seg))]
                s._add(vv, ff, m, False, Matrix.Translation(p0) @ R)
    def cylc(s, c, axis, r, h, m=DARK, seg=14, r2=None):
        a = {'x': Vector((1, 0, 0)), 'y': Vector((0, 1, 0)), 'z': Vector((0, 0, 1))}[axis] * (h / 2); c = Vector(c)
        s.cyl(c - a, c + a, r, m, seg, r2)
    def sph(s, c, r, m=JNT, seg=10, rings=6):
        V = [(0, 0, r)]; F = []
        for k in range(1, rings):
            th = math.pi * k / rings
            V += [(r * math.sin(th) * math.cos(2 * math.pi * i / seg), r * math.sin(th) * math.sin(2 * math.pi * i / seg), r * math.cos(th)) for i in range(seg)]
        V.append((0, 0, -r))
        for i in range(seg): F.append((0, 1 + (i + 1) % seg, 1 + i))
        for k in range(rings - 2):
            a = 1 + k * seg; b = a + seg
            for i in range(seg):
                j = (i + 1) % seg; F.append((a + i, a + j, b + j, b + i))
        last = len(V) - 1; a = 1 + (rings - 2) * seg
        for i in range(seg): F.append((last, a + i, a + (i + 1) % seg))
        s._add(V, F, m, True, Matrix.Translation(c))
    def loft(s, sections, m=ARM, caps=True):
        n = len(sections[0]); V = [p for sec in sections for p in sec]; F = []
        for k in range(len(sections) - 1):
            for i in range(n):
                j = (i + 1) % n; F.append((k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i))
        if caps:
            F.append(tuple(reversed(range(n)))); F.append(tuple(range((len(sections) - 1) * n, len(sections) * n)))
        s._add(V, F, m, False)
    def tube(s, pts, r, m=BLK, seg=8, sub=4, ribs=None):
        pts = [Vector(p) for p in pts]
        if sub > 0 and len(pts) > 2:  # Catmull-Rom
            q = [pts[0]] + pts + [pts[-1]]; out = []
            for i in range(1, len(q) - 2):
                for k in range(sub):
                    t = k / sub; p0, p1, p2, p3 = q[i - 1], q[i], q[i + 1], q[i + 2]
                    out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
            out.append(pts[-1]); pts = out
        n = len(pts); rings = []
        tan = [(pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized() for i in range(n)]
        up = Vector((0, 0, 1)) if abs(tan[0].z) < .9 else Vector((1, 0, 0))
        nrm = tan[0].cross(up).normalized()
        for i in range(n):
            nrm = (nrm - tan[i] * nrm.dot(tan[i])).normalized(); bn = tan[i].cross(nrm)
            rr = r * (1 + (ribs[1] * (1 if (int(i * ribs[0] / max(n - 1, 1) * 2) % 2 == 0) else -1) if ribs else 0))
            rings.append([tuple(pts[i] + (nrm * math.cos(2 * math.pi * k / seg) + bn * math.sin(2 * math.pi * k / seg)) * rr) for k in range(seg)])
        V = [p for ring in rings for p in ring]; F = []
        for i in range(n - 1):
            for k in range(seg):
                j = (k + 1) % seg; F.append((i * seg + k, i * seg + j, (i + 1) * seg + j, (i + 1) * seg + k))
        s._add(V, F, m, True)
        # キャップ
        s._add([tuple(x) for x in rings[0]], [tuple(reversed(range(seg)))], m)
        s._add([tuple(x) for x in rings[-1]], [tuple(range(seg))], m)
    # ---------- 複合パーツ ----------
    def bolt(s, c, face='-y', r=0.005, h=0.004, m=JNT):
        P = chamfer_rect(r * 2, r * 2, r * .6)
        s.prism(c, [(r * math.cos(math.pi / 3 * i), r * math.sin(math.pi / 3 * i)) for i in range(6)], h, m, face)
    def bolts(s, cs, face='-y', r=0.005, h=0.004, m=JNT):
        for c in cs: s.bolt(c, face, r, h, m)
    def vent(s, c, w, h, face='-y', n=6, m_back=DARK, m_rib=ARM2, horizontal=True):
        M = fmat(face); c = Vector(c); nn = Vector(M.col[2][:3]); U = Vector(M.col[0][:3]); Vv = Vector(M.col[1][:3])
        s.plate(c, w, h, 0.004, face, m_back, 0.003)
        for i in range(n):
            f = (i + .5) / n - .5
            if horizontal:
                s.plate(c + Vv * (f * h) + nn * 0.003, w * .94, h / n * .38, 0.003, face, m_rib, 0.0)
            else:
                s.plate(c + U * (f * w) + nn * 0.003, w / n * .38, h * .94, 0.003, face, m_rib, 0.0)
    def stripes(s, c, w, h, face='-y', n=4, t=0.003, ang=45, base=YEL, bar=BLK, bf=0.5):
        """黄地に黒の斜め帯。n=帯の本数の目安(長辺方向)"""
        s.plate(c, w, h, t, face, base, 0.003)
        p = (h if w <= h else w) / n; k = math.tan(math.radians(ang)); bw = p * bf
        span = int((w + h) / p) + 3
        for i in range(-span, span):
            x0 = i * p
            poly = [(x0 - h / 2 / k, -h / 2), (x0 + bw - h / 2 / k, -h / 2), (x0 + bw + h / 2 / k, h / 2), (x0 + h / 2 / k, h / 2)]
            cp = clip_poly(poly, w, h)
            if len(cp) >= 3:
                a = sum(cp[j][0] * cp[(j + 1) % len(cp)][1] - cp[(j + 1) % len(cp)][0] * cp[j][1] for j in range(len(cp)))
                if a < 0: cp = cp[::-1]
                s.prism(c, cp, t * .4, bar, face, off=t * .5)
    def tri(s, c, size, face='-y', t=0.003):
        a = size
        poly = [(-a, -a * .58), (a, -a * .58), (0, a * 1.15)]
        s.prism(c, poly, t, BLK, face)
        b = a * .78; poly2 = [(-b, -b * .58 - a * .02), (b, -b * .58 - a * .02), (0, b * 1.12 - a * .02)]
        s.prism(c, poly2, t * 1.4, YEL, face, off=0)
        M = fmat(face); n = Vector(M.col[2][:3]); u = Vector(M.col[0][:3]); v = Vector(M.col[1][:3]); c = Vector(c)
        s.plate(c + v * (a * .12) + n * t * .8, a * .16, a * .55, t * .5, face, BLK, 0.0)
        s.plate(c - v * (a * .30) + n * t * .8, a * .17, a * .17, t * .5, face, BLK, 0.0)
    def gear(s, c, axis, r, teeth=12, t=0.01, m=JNT):
        poly = []
        for i in range(teeth * 4):
            ang = 2 * math.pi * i / (teeth * 4); rr = r if (i % 4) in (0, 1) else r * .82
            poly.append((rr * math.cos(ang), rr * math.sin(ang)))
        face = {'x': '+x', 'y': '+y', 'z': '+z'}[axis]
        s.prism(c, poly, t, m, face)
    def joint(s, c, axis, r, w, outer=ARM2):
        """関節軸: 暗い外筒 + 磨き円盤 + 中心キャップ + ボルト"""
        s.cylc(c, axis, r, w, DARK, 18)
        ax = {'x': Vector((1, 0, 0)), 'y': Vector((0, 1, 0)), 'z': Vector((0, 0, 1))}[axis]; c = Vector(c)
        for sg in (-1, 1):
            cc = c + ax * (sg * w * .5)
            s.cylc(cc + ax * sg * 0.0015, axis, r * .78, 0.004, JNT, 18)
            s.cylc(cc + ax * sg * 0.004, axis, r * .45, 0.004, DARK, 12)
            s.cylc(cc + ax * sg * 0.007, axis, r * .22, 0.004, JNT, 10)
    def piston(s, p0, p1, r, m_sleeve=DARK):
        p0 = Vector(p0); p1 = Vector(p1); mid = p0.lerp(p1, .55)
        s.cyl(p0, mid, r, m_sleeve, 10); s.cyl(mid, p1, r * .5, JNT, 8)
        s.cyl(p0 + (p1 - p0).normalized() * 0.0, p0 + (p1 - p0).normalized() * 0.006, r * 1.25, JNT, 10)
    # ---------- 機構モジュール ----------
    def bundle(s, pts, n=4, r=0.004, spread=0.012, m=BLK, sub=4):
        """ケーブル束: 経路に沿って n 本を円状にずらして並走させる(+結束バンド)"""
        pts = [Vector(q) for q in pts]; tg = (pts[-1] - pts[0]).normalized()
        up = Vector((0, 0, 1)) if abs(tg.z) < .9 else Vector((1, 0, 0)); a = tg.cross(up).normalized(); b = tg.cross(a)
        for k in range(n):
            ang = 2 * math.pi * k / n; off = a * math.cos(ang) * spread + b * math.sin(ang) * spread
            s.tube([q + off for q in pts], r, m if k % 3 else DARK, 6, sub)
        for t in (0.25, 0.6):
            q = pts[0].lerp(pts[-1], t); s.cyl(q - tg * 0.004, q + tg * 0.004, spread + r * 1.6, JNT, 10)
    def ball_joint(s, c, r, axis='x'):
        s.sph(c, r, DARK, 14, 8); ax = {'x': Vector((1, 0, 0)), 'y': Vector((0, 1, 0)), 'z': Vector((0, 0, 1))}[axis]; c = Vector(c)
        s.cylc(c + ax * r * .75, axis, r * .62, r * .35, JNT, 14); s.cylc(c - ax * r * .75, axis, r * .62, r * .35, JNT, 14)
        s.cylc(c + ax * r * .95, axis, r * .3, r * .2, DARK, 10)
    def piston_col(s, p0, p1, r, n=2, gap=0.02):
        p0 = Vector(p0); p1 = Vector(p1); d = (p1 - p0).normalized(); up = Vector((0, 0, 1)) if abs(d.z) < .9 else Vector((1, 0, 0)); a = d.cross(up).normalized()
        for k in range(n):
            o = a * (k - (n - 1) / 2) * gap; s.piston(p0 + o, p1 + o, r)
        for t in (0.0, 1.0):
            q = p0.lerp(p1, t); s.cyl(q - a * gap * n / 2, q + a * gap * n / 2, r * 1.5, JNT, 8)
    # ---------- 板割り自動工程 ----------
    def _panelize(s, V, F, M, S, thr, bolts):
        bm = bmesh.new(); vs = [bm.verts.new(v) for v in V]
        for f, m, sm in zip(F, M, S):
            try:
                fc = bm.faces.new([vs[i] for i in f]); fc.material_index = m; fc.smooth = sm
            except ValueError: pass
        bm.faces.ensure_lookup_table()
        big = []
        for f in bm.faces:
            if f.material_index in (ARM, ARM2) and not f.smooth and len(f.verts) <= 8 and f.calc_area() > thr:
                el = [e.calc_length() for e in f.edges]
                if min(el) > float(os.environ.get('PANEL_EDGE', 0.02)): big.append(f)
        info = []
        if bolts:
            for f in big:
                if len(f.verts) == 4 and f.calc_area() > thr * 1.6:
                    c = f.calc_center_median(); n = f.normal.copy(); info.append(([c + (v.co - c).normalized() * max((v.co - c).length - 0.017, 0.004) for v in f.verts], n))
        if big:
            bmesh.ops.inset_individual(bm, faces=big, thickness=0.006, depth=float(os.environ.get('PANEL_LIP', 0.0015)))
            bmesh.ops.inset_individual(bm, faces=[f for f in big if f.is_valid], thickness=float(os.environ.get('PANEL_GT', 0.0035)), depth=-min(float(os.environ.get('PANEL_GRV', 0.0035)), s._cap))
        for pts, n in info:
            R = Vector((0, 0, 1)).rotation_difference(n).to_matrix().to_4x4()
            for q in pts:
                r = bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.0048, radius2=0.0048, depth=0.003, matrix=Matrix.Translation(q + n * 0.0003) @ R)
                for v in r['verts']:
                    for f in v.link_faces: f.material_index = JNT
        return bm
    # ---------- 出力 ----------
    def finish(s, mats, mirror=False, panel=True, thr=0.0025):
        V = s.V; F = s.F; S = s.S; W = s.W
        if mirror:
            V = [(-x, y, z) for x, y, z in V]; F = [tuple(reversed(f)) for f in F]
            Sx = Matrix.Diagonal((-1, 1, 1, 1)); W = Sx @ W @ Sx
        me = bpy.data.meshes.new(s.name)
        if panel:
            s._cap = 0.0035 if s.name == 'pelvis' and 'PANEL_GRV' in os.environ else 99; bm = s._panelize(V, F, s.M, S, float(os.environ.get('PANEL_THR', thr)), True); bm.to_mesh(me); bm.free()
        else:
            me.from_pydata(V, [], F); me.update(); me.polygons.foreach_set('material_index', s.M); me.polygons.foreach_set('use_smooth', S)
        for m in mats: me.materials.append(m)
        me.update(); ob = bpy.data.objects.new(s.name, me); bpy.context.scene.collection.objects.link(ob)
        ob.matrix_world = W
        return ob
