"""三面図準拠の兵士（顔は全て覆う）。+Z上・前方=-Y・右手=-X。
実行: bpyenv/bin/python -I soldier3.py -- <outdir>   env: VOXMUL(有機部品のボクセル倍率) BEVSEG NORENDER
出力: soldier3.glb, soldier3_front/side/back.png, soldier3_sheet.png"""
import bpy, bmesh, math, sys, os
from mathutils import Vector, Matrix, Euler

OUT = sys.argv[sys.argv.index('--') + 1] if '--' in sys.argv else '/tmp/s3out'
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
VM = float(os.environ.get('VOXMUL', '1')); BEVSEG = int(os.environ.get('BEVSEG', '2'))

def mat(name, col, rough=0.8, metal=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    return m
# key: (material, organic?)  organic=ボクセル溶接で滑らかに / False=硬い部品（面取り）
OLIVE = (0.036, 0.041, 0.032)
MATS = {
    'cloth': (mat('cloth', OLIVE, 0.95), 'org', 0.021), 'pants': (mat('pants', (0.041, 0.044, 0.034), 0.95), 'org', 0.021),
    'glove': (mat('glove', (0.025, 0.025, 0.027), 0.7), 'org', 0.012), 'boot': (mat('boot', (0.035, 0.032, 0.030), 0.65), 'org', 0.014),
    'mask': (mat('mask', (0.020, 0.020, 0.022), 0.9), 'org', 0.013),
    'helmet': (mat('helmet', (0.044, 0.049, 0.037), 0.5), 'sub', 0),
    'carrier': (mat('carrier', (0.026, 0.028, 0.024), 0.9), 'hard', 0), 'pack': (mat('pack', (0.031, 0.034, 0.027), 0.92), 'hard', 0),
    'patch': (mat('patch', (0.048, 0.051, 0.039), 1.0), 'hard', 0), 'black': (mat('black', (0.025, 0.025, 0.028), 0.6), 'hard', 0),
    'gun': (mat('gun', (0.030, 0.030, 0.034), 0.4, 0.8), 'hard', 0), 'glass': (mat('glass', (0.000, 0.000, 0.000), 0.05, 0.3), 'hard', 0),
    'pad': (mat('pad', (0.024, 0.026, 0.024), 0.6), 'hard', 0), 'metal': (mat('metal', (0.068, 0.068, 0.068), 0.4, 0.9), 'hard', 0),
}
BM = {k: bmesh.new() for k in MATS}

def limb(k, p0, p1, r0, r1, seg=18):
    p0, p1 = Vector(p0), Vector(p1); d = p1 - p0
    bmesh.ops.create_cone(BM[k], cap_ends=True, segments=seg, radius1=r0, radius2=r1, depth=d.length, matrix=Matrix.Translation((p0 + p1) / 2) @ d.to_track_quat('Z', 'Y').to_matrix().to_4x4())
def ball(k, c, r, s=(1, 1, 1), seg=16):
    bmesh.ops.create_uvsphere(BM[k], u_segments=seg, v_segments=max(6, seg // 2), radius=r, matrix=Matrix.Translation(c) @ Matrix.Diagonal((*s, 1)))
def box(k, c, s, rot=(0, 0, 0)):
    bmesh.ops.create_cube(BM[k], size=1.0, matrix=Matrix.Translation(c) @ Euler(rot, 'XYZ').to_matrix().to_4x4() @ Matrix.Diagonal((*s, 1)))
def cyl(k, c, r, h, axis='Z', seg=14, r2=None):
    rot = {'Z': (0, 0, 0), 'X': (0, math.pi / 2, 0), 'Y': (math.pi / 2, 0, 0)}[axis]
    bmesh.ops.create_cone(BM[k], cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=h, matrix=Matrix.Translation(c) @ Euler(rot, 'XYZ').to_matrix().to_4x4())
def loft(k, rings, n=22, e=2.7):
    bm = BM[k]; rs = []
    for (z, cx, cy, rx, ry) in rings:
        r = []
        for i in range(n):
            t = 2 * math.pi * i / n; c, s = math.cos(t), math.sin(t)
            r.append(bm.verts.new((cx + rx * math.copysign(abs(c) ** (2 / e), c), cy + ry * math.copysign(abs(s) ** (2 / e), s), z)))
        rs.append(r)
    for a, b in zip(rs, rs[1:]):
        for i in range(n): bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(rs[0][::-1]); bm.faces.new(rs[-1])
def mirror(fn):
    for sx in (-1, 1): fn(sx)

# ================= 脚・ブーツ（足は少し開く） =================
for sx in (-1, 1):
    hip = (sx * 0.105, 0.0, 0.96); knee = (sx * 0.125, -0.015, 0.52); ank = (sx * 0.14, 0.0, 0.11)
    limb('pants', hip, knee, 0.125, 0.092); limb('pants', knee, ank, 0.09, 0.07); ball('pants', hip, 0.125); ball('pants', knee, 0.092)
    # カーゴポケット・ももの帯
    box('pants', (sx * 0.215, -0.01, 0.72), (0.045, 0.14, 0.2)); box('black', (sx * 0.22, -0.015, 0.74), (0.012, 0.15, 0.05))
    for z in (0.78, 0.64): box('black', (sx * 0.125, -0.0, z), (0.19, 0.2, 0.035))                 # ももの固定ストラップ
    # ニーパッド（大きめ）＋ストラップ
    ball('pad', (sx * 0.125, -0.085, 0.525), 0.085, (1.0, 0.55, 1.3), 14); box('black', (sx * 0.125, 0.0, 0.5), (0.17, 0.17, 0.03))
    box('black', (sx * 0.14, 0.0, 0.31), (0.15, 0.15, 0.03))                                         # すね上のストラップ
    # ブーツ（編み上げ・厚いソール）
    box('boot', (ank[0], ank[1] - 0.06, 0.075), (0.115, 0.31, 0.15)); limb('boot', (ank[0], ank[1] + 0.02, 0.12), (ank[0], ank[1] + 0.02, 0.3), 0.078, 0.07)
    box('black', (ank[0], ank[1] - 0.065, 0.015), (0.12, 0.32, 0.03)); box('boot', (ank[0], ank[1] - 0.17, 0.07), (0.1, 0.09, 0.11))
    for z in (0.16, 0.2, 0.24): box('black', (ank[0], ank[1] - 0.04, z), (0.14, 0.03, 0.012))        # 紐
# ================= 胴体 =================
loft('pants', [(0.84, 0, 0, 0.18, 0.115), (0.96, 0, 0, 0.185, 0.12), (1.06, 0, 0, 0.18, 0.115)])
loft('cloth', [(1.02, 0, 0, 0.18, 0.115), (1.16, 0, 0, 0.18, 0.115), (1.3, 0, -0.005, 0.2, 0.125), (1.42, 0, 0, 0.245, 0.135), (1.48, 0, 0, 0.21, 0.115), (1.53, 0, 0, 0.085, 0.078)])
# プレートキャリア（前後プレート・肩・カマーバンド）
loft('carrier', [(1.12, 0, -0.005, 0.2, 0.13), (1.28, 0, -0.005, 0.21, 0.138), (1.42, 0, -0.005, 0.225, 0.14), (1.47, 0, 0, 0.2, 0.125)], e=3.4)
for sx in (-1, 1):
    box('carrier', (sx * 0.12, 0.0, 1.5), (0.07, 0.19, 0.03)); box('carrier', (sx * 0.18, -0.005, 1.46), (0.05, 0.2, 0.04))   # 肩ストラップ
    box('carrier', (sx * 0.215, 0.0, 1.2), (0.05, 0.2, 0.2))                                             # 脇のカマーバンド
box('patch', (0, -0.152, 1.37), (0.17, 0.02, 0.12)); box('carrier', (0, -0.158, 1.43), (0.1, 0.03, 0.05))      # 胸のベルクロ
for i, sx in enumerate((-0.085, 0, 0.085)):                                                                  # 弾倉ポーチ3つ
    box('carrier', (sx, -0.168, 1.22), (0.075, 0.06, 0.15)); box('gun', (sx, -0.18, 1.3), (0.04, 0.03, 0.05)); box('black', (sx, -0.2, 1.2), (0.02, 0.012, 0.12))
for sx in (-1, 1): box('carrier', (sx * 0.16, -0.16, 1.2), (0.06, 0.055, 0.14))                              # サイドポーチ
box('black', (0, -0.155, 1.08), (0.4, 0.04, 0.05)); box('carrier', (0.06, -0.165, 1.04), (0.1, 0.06, 0.1))   # ベルト・小物
for sx in (-1, 1): box('carrier', (sx * 0.23, -0.02, 1.02), (0.07, 0.1, 0.12))                               # 腰のポーチ
# 背面：バックパック（MOLLE）・無線機・アンテナ
box('pack', (0, 0.205, 1.27), (0.31, 0.15, 0.42)); box('pack', (0, 0.215, 1.5), (0.27, 0.12, 0.08))
for z in (1.1, 1.17, 1.24, 1.31, 1.38, 1.45): box('black', (0, 0.285, z), (0.27, 0.012, 0.012))             # MOLLE の横テープ
for sx in (-1, 1): box('pack', (sx * 0.19, 0.2, 1.2), (0.05, 0.09, 0.18))
box('carrier', (0, 0.15, 1.35), (0.34, 0.03, 0.36))
box('black', (0.17, 0.2, 1.58), (0.055, 0.05, 0.15)); cyl('black', (0.17, 0.2, 1.7), 0.011, 0.5, 'Z', 8, 0.007)  # 無線機＋アンテナ
cyl('metal', (0.17, 0.2, 1.67), 0.013, 0.025, 'Z', 8)
# スリングで背負ったライフル（右肩〜左腰へ斜め、銃口を下に）
GX, GY = 0.04, 0.275
def gp(t, off=0.0): return (GX - 0.33 * t + off, GY, 1.4 - 0.78 * t)
a0 = Vector(gp(0)); a1 = Vector(gp(1)); gdir = (a1 - a0).normalized(); gang = math.atan2(-(a1 - a0).x, (a1 - a0).z)
def gbox(c, s): box('gun', c, s, (0, -gang * -1, 0) if False else (0, -gang, 0))
for (t, s, k) in ((0.05, (0.05, 0.05, 0.16), 'gun'), (0.2, (0.055, 0.06, 0.2), 'gun'), (0.42, (0.05, 0.05, 0.3), 'gun'), (0.6, (0.045, 0.045, 0.18), 'gun')):
    c = gp(t); box('gun', c, s, (0, -gang, 0))
limb('gun', gp(0.7), gp(1.0), 0.011, 0.011, 8); box('black', gp(0.28, 0.0), (0.04, 0.05, 0.12), (0, -gang, 0))     # 銃身・マガジン
box('gun', (gp(0.18)[0] - 0.02, gp(0.18)[1] + 0.03, gp(0.18)[2] - 0.08), (0.035, 0.04, 0.14), (0, -gang + 0.3, 0))
# ホルスター（右もも）・ドロップレッグプレート
box('black', (-0.225, -0.03, 0.72), (0.075, 0.1, 0.24)); box('gun', (-0.225, -0.025, 0.62), (0.05, 0.07, 0.1)); box('black', (-0.185, -0.025, 0.86), (0.05, 0.14, 0.03))
# ================= 首・頭・ヘルメット =================
limb('mask', (0, 0, 1.5), (-0.01, -0.01, 1.62), 0.075, 0.062); limb('cloth', (0, 0, 1.49), (0, -0.01, 1.57), 0.1, 0.085)   # 襟
HC = (-0.01, -0.015, 1.7)
ball('mask', HC, 0.098, (0.92, 1.0, 1.1), 16)                                                                # 頭（黒いマスク）
limb('mask', (HC[0], HC[1] - 0.01, HC[2] - 0.085), (HC[0], HC[1] - 0.05, HC[2] - 0.02), 0.082, 0.085, 14)       # 鼻・口を覆うマスク
bh = bmesh.new(); bmesh.ops.create_uvsphere(bh, u_segments=22, v_segments=12, radius=0.128)
bmesh.ops.delete(bh, geom=[v for v in bh.verts if v.co.z < -0.02], context='VERTS')
bmesh.ops.transform(bh, matrix=Matrix.Translation((HC[0], HC[1] + 0.005, HC[2] + 0.035)) @ Matrix.Diagonal((1.0, 1.12, 0.95, 1)), verts=bh.verts)
vm = {v: BM['helmet'].verts.new(v.co) for v in bh.verts}
for f in bh.faces:
    try: BM['helmet'].faces.new([vm[v] for v in f.verts])
    except ValueError: pass
bh.free()
box('helmet', (HC[0], HC[1] - 0.14, HC[2] + 0.06), (0.08, 0.04, 0.07)); box('black', (HC[0], HC[1] - 0.155, HC[2] + 0.07), (0.06, 0.02, 0.05))   # NVGシュラウド
box('patch', (HC[0], HC[1] + 0.12, HC[2] + 0.08), (0.1, 0.03, 0.06))                                      # 後頭部ベルクロ
for sx in (-1, 1):
    box('black', (HC[0] + sx * 0.12, HC[1] + 0.0, HC[2] + 0.0), (0.03, 0.12, 0.04)); box('helmet', (HC[0] + sx * 0.125, HC[1] + 0.0, HC[2] + 0.06), (0.025, 0.1, 0.05))   # サイドレール
# ゴーグル（暗いレンズ・ストラップ）
box('glass', (HC[0], HC[1] - 0.095, HC[2] + 0.012), (0.18, 0.04, 0.06)); box('black', (HC[0], HC[1] - 0.088, HC[2] + 0.012), (0.2, 0.05, 0.075))
box('black', (HC[0], HC[1] + 0.0, HC[2] + 0.012), (0.2, 0.19, 0.03))
# ================= 腕（Aポーズ） =================
for sx in (-1, 1):
    sh = (sx * 0.255, 0.0, 1.42); el = (sx * 0.30, 0.015, 1.15); wr = (sx * 0.325, -0.01, 0.92)
    ball('cloth', sh, 0.095, seg=14); limb('cloth', sh, el, 0.088, 0.07); ball('cloth', el, 0.07); limb('cloth', el, wr, 0.068, 0.05)
    box('patch', (sx * 0.27, 0.0, 1.32), (0.04, 0.09, 0.1), (0, -0.0, 0)); box('black', (sx * 0.30, 0.0, 1.0), (0.1, 0.1, 0.035))         # 袖のベルクロ・手首の袖口
    ball('pad', (sx * 0.30, 0.04, 1.15), 0.07, (0.8, 0.5, 0.9), 10)                                          # ひじ
    ball('glove', (sx * 0.33, -0.015, 0.87), 0.058, (0.95, 1.1, 1.35), 12); limb('glove', (sx * 0.33, -0.03, 0.9), (sx * 0.33, -0.045, 0.78), 0.05, 0.045)   # 手
    for i in range(4): limb('glove', (sx * (0.315 + i * 0.01), -0.03, 0.84), (sx * (0.315 + i * 0.01), -0.05, 0.76), 0.012, 0.01, 6)

# ================= 仕上げ =================
objs = []
for k, bm in BM.items():
    if not bm.verts: bm.free(); continue
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(k); bm.to_mesh(me); bm.free()
    m, kind, vox = MATS[k]
    for p in me.polygons: p.use_smooth = kind != 'hard'
    o = bpy.data.objects.new('soldier3_' + k, me); o.data.materials.append(m); sc.collection.objects.link(o); objs.append(o)
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
    if kind == 'org':
        rm = o.modifiers.new('r', 'REMESH'); rm.mode = 'VOXEL'; rm.voxel_size = vox * VM; rm.use_smooth_shade = True
        sm = o.modifiers.new('sm', 'SMOOTH'); sm.factor = 0.9; sm.iterations = 6
    elif kind == 'sub':
        md = o.modifiers.new('s', 'SUBSURF'); md.levels = 1; md.render_levels = 1
    else:
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(38))
        bv = o.modifiers.new('b', 'BEVEL'); bv.width = 0.0045; bv.segments = BEVSEG; bv.limit_method = 'ANGLE'; bv.angle_limit = math.radians(38)

# ================= 三面図の絵を3方向から投影して焼き込む（TEX=1, REFIMG=三面図PNG） =================
TEX = bool(os.environ.get('TEX'))
if TEX:
    img = bpy.data.images.load(os.environ['REFIMG']); img.colorspace_settings.name = 'sRGB'
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.convert(target='MESH')                   # モディファイアを確定
    S_, IW, IH, FEET = 578.0, 1920.0, 1280.0, 1194.0; CXF, CXB, CXS = 402.0, 1516.0, 945.0
    def proj_mat(name):
        m = bpy.data.materials.new(name + '_p'); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; Lk = nt.links; N.clear()
        def nd(t, **k):
            n = N.new(t)
            for a, v in k.items(): setattr(n, a, v)
            return n
        def M(op, a=None, b=None, c=None, clamp=False):
            n = nd('ShaderNodeMath', operation=op); n.use_clamp = clamp
            for i, v in enumerate((a, b, c)):
                if v is None: continue
                if isinstance(v, (int, float)): n.inputs[i].default_value = v
                else: Lk.new(v, n.inputs[i])
            return n.outputs[0]
        tc = nd('ShaderNodeTexCoord'); sp = nd('ShaderNodeSeparateXYZ'); sn = nd('ShaderNodeSeparateXYZ')
        Lk.new(tc.outputs['Object'], sp.inputs[0]); Lk.new(tc.outputs['Normal'], sn.inputs[0])
        X, Y, Z = sp.outputs; nx, ny, nz = sn.outputs
        v = M('MULTIPLY_ADD', Z, S_ / IH, 1 - FEET / IH)
        def samp(u):
            cb = nd('ShaderNodeCombineXYZ'); Lk.new(u, cb.inputs[0]); Lk.new(v, cb.inputs[1])
            t = nd('ShaderNodeTexImage'); t.image = img; t.extension = 'EXTEND'; t.interpolation = 'Linear'; Lk.new(cb.outputs[0], t.inputs[0])
            bw = nd('ShaderNodeRGBToBW'); Lk.new(t.outputs['Color'], bw.inputs[0])
            bg = nd('ShaderNodeMapRange'); bg.clamp = True; bg.inputs['From Min'].default_value = 0.42; bg.inputs['From Max'].default_value = 0.56; Lk.new(bw.outputs[0], bg.inputs[0])
            dk = nd('ShaderNodeRGB'); dk.outputs[0].default_value = (0.03, 0.034, 0.028, 1)
            mm = nd('ShaderNodeMix', data_type='RGBA'); Lk.new(bg.outputs[0], mm.inputs[0]); Lk.new(t.outputs['Color'], mm.inputs[6]); Lk.new(dk.outputs[0], mm.inputs[7]); return mm.outputs[2]
        cF = samp(M('MULTIPLY_ADD', X, S_ / IW, CXF / IW)); cB = samp(M('MULTIPLY_ADD', X, -S_ / IW, CXB / IW)); cS = samp(M('MULTIPLY_ADD', Y, -S_ / IW, CXS / IW))
        wF = M('POWER', M('MAXIMUM', M('MULTIPLY', ny, -1.0), 0.0), 4.0); wB = M('POWER', M('MAXIMUM', ny, 0.0), 4.0)
        wS = M('ADD', M('POWER', M('ABSOLUTE', nx), 4.0), 0.06)
        def mix(a, b, f):
            n = nd('ShaderNodeMix', data_type='RGBA'); Lk.new(f, n.inputs[0]); Lk.new(a, n.inputs[6]); Lk.new(b, n.inputs[7]); return n.outputs[2]
        fb = mix(cF, cB, M('DIVIDE', wB, M('ADD', M('ADD', wF, wB), 1e-4)))
        col = mix(fb, cS, M('DIVIDE', wS, M('ADD', M('ADD', M('ADD', wF, wB), wS), 1e-4)))
        b = nd('ShaderNodeBsdfPrincipled'); Lk.new(col, b.inputs['Base Color']); b.inputs['Roughness'].default_value = 0.85
        o = nd('ShaderNodeOutputMaterial'); Lk.new(b.outputs[0], o.inputs[0]); return m
    cache = {}
    for o in objs:
        if o.name.endswith('_glass'): continue
        o.data.materials.clear(); o.data.materials.append(proj_mat(o.name))
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join(); jo = bpy.context.view_layer.objects.active; jo.name = 'soldier3'
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.003); bpy.ops.object.mode_set(mode='OBJECT')
    tex = bpy.data.images.new('s3_tex', 2048, 2048)
    for slot in jo.material_slots:
        t = slot.material.node_tree.nodes.new('ShaderNodeTexImage'); t.image = tex; slot.material.node_tree.nodes.active = t
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 8; sc.cycles.use_denoising = False
    sc.render.bake.use_pass_direct = False; sc.render.bake.use_pass_indirect = False; sc.render.bake.use_pass_color = True; sc.render.bake.margin = 8
    bpy.ops.object.bake(type='DIFFUSE')
    tex.filepath_raw = os.path.join(OUT, 'soldier3_tex.png'); tex.file_format = 'PNG'; tex.save()
    fm = bpy.data.materials.new('soldier3'); fm.use_nodes = True; fb = fm.node_tree.nodes['Principled BSDF']
    ti = fm.node_tree.nodes.new('ShaderNodeTexImage'); ti.image = tex; fm.node_tree.links.new(ti.outputs[0], fb.inputs['Base Color']); fb.inputs['Roughness'].default_value = 0.85
    jo.data.materials.clear(); jo.data.materials.append(fm)
    for p in jo.data.polygons: p.use_smooth = True
    objs = [jo]
dg = bpy.context.evaluated_depsgraph_get(); tris = 0
for o in objs:
    me = o.evaluated_get(dg).to_mesh(); me.calc_loop_triangles(); tris += len(me.loop_triangles)
print('SOLDIER3 tris', tris)
bpy.ops.object.select_all(action='DESELECT')
for o in objs: o.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, ('soldier3_tex.glb' if TEX else 'soldier3.glb')), export_format='GLB', use_selection=True, export_apply=True, export_yup=True)
if os.environ.get('NORENDER'): sys.exit(0)

# 三面図と同じ並び（正面・側面・背面）で正投影レンダ
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 48; sc.cycles.use_denoising = True
sc.view_settings.view_transform = 'Standard'
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (0.9, 0.91, 0.92, 1); w.node_tree.nodes['Background'].inputs[1].default_value = 0.55
sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 3.4; sun.angle = 0.25; so = bpy.data.objects.new('sun', sun); so.rotation_euler = (math.radians(50), 0, math.radians(-35)); sc.collection.objects.link(so)
fill = bpy.data.lights.new('fill', 'SUN'); fill.energy = 1.0; fo = bpy.data.objects.new('fill', fill); fo.rotation_euler = (math.radians(70), 0, math.radians(150)); sc.collection.objects.link(fo)
cam = bpy.data.cameras.new('c'); cam.type = 'ORTHO'; cam.ortho_scale = 2.15; co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
sc.render.resolution_x = 640; sc.render.resolution_y = 960
for name, loc in (('front', (0, -6, 0.93)), ('side', (-6, 0, 0.93)), ('back', (0, 6, 0.93))):
    co.location = loc; co.rotation_euler = (Vector((0, 0, 0.93)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = os.path.join(OUT, ('soldier3tex_%s.png' if TEX else 'soldier3_%s.png') % name); bpy.ops.render.render(write_still=True)
