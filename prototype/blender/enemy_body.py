"""敵キャラ（Museの三面図から寸法を取る）。+Z上・前方=-Y・右手=-X。
実行: bpyenv/bin/python -I enemy.py -- <outdir>   env: VOXMUL(有機部品のボクセル倍率) BEVSEG NORENDER
出力: enemy.glb, enemy_front/side/back.png, enemy_sheet.png"""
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
OLIVE = (0.06, 0.065, 0.045)
def _m(n,c,r=0.9,me=0.0): return mat(n,c,r,me)
MATS = {
    'cloth': (_m('cloth', OLIVE), 'org', 0.014), 'pants': (_m('pants', (0.07, 0.07, 0.05)), 'org', 0.014),
    'skin': (_m('skin', (0.35, 0.22, 0.16), 0.7), 'org', 0.009), 'hand': (_m('hand', (0.35, 0.22, 0.16), 0.7), 'org', 0.009), 'sleeve': (_m('sleeve', OLIVE), 'org', 0.014), 'boot': (_m('boot', (0.12, 0.08, 0.05), 0.8), 'org', 0.011),
    'hair': (_m('hair', (0.02, 0.015, 0.012), 0.8), 'org', 0.009), 'cap': (_m('cap', OLIVE, 0.9), 'org', 0.011),
    'carrier': (_m('carrier', (0.3, 0.24, 0.15)), 'hard', 0), 'black': (_m('black', (0.03, 0.03, 0.03), 0.6), 'hard', 0),
    'strap': (_m('strap', (0.3, 0.24, 0.15)), 'hard', 0), 'glass': (_m('glass', (0, 0, 0), 0.05, 0.3), 'hard', 0),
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


# ============ 寸法は三面図の画素から（1399px=1.8m）=============
SC = 1.8 / 1399.0
Z = lambda py: (1469 - py) * SC
X = lambda px: (px - 389) * SC
Yw = lambda px: -(px - 958) * SC
# --- 脚・ブーツ ---
for sx in (-1, 1):
    hip = (sx * 0.10, 0.0, 0.80); knee = (sx * 0.127, -0.01, Z(1070)); ank = (sx * 0.15, 0.03, 0.14)
    limb('pants', hip, knee, 0.108, 0.074); ball('pants', hip, 0.108); limb('pants', knee, (sx * 0.15, 0.03, Z(1250)), 0.074, 0.070); ball('pants', knee, 0.074)
    limb('pants', (sx * 0.15, 0.03, Z(1250)), (sx * 0.15, 0.03, Z(1300)), 0.075, 0.062)          # 裾のたるみ
    box('pants', (sx * 0.185, -0.01, Z(950)), (0.055, 0.16, 0.18)); box('black', (sx * 0.2, -0.01, Z(950)+0.075), (0.012, 0.15, 0.03))      # カーゴポケット
    limb('boot', (sx * 0.15, 0.03, 0.30), (sx * 0.15, 0.035, 0.11), 0.052, 0.058)                      # ブーツの筒
    limb('boot', (sx * 0.15, 0.085, 0.07), (sx * 0.15, -0.06, 0.055), 0.058, 0.052); ball('boot', (sx * 0.15, -0.11, 0.05), 1.0, (0.05, 0.06, 0.042), 10); ball('boot', (sx * 0.15, 0.09, 0.075), 0.056)
    limb('black', (sx * 0.15, 0.08, 0.02), (sx * 0.15, -0.12, 0.02), 0.05, 0.05, 10)
# --- 胴（ジャケット）・骨盤 ---
loft('pants', [(Z(930), 0, 0, 0.20, 0.12), (Z(850), 0, 0, 0.205, 0.125), (Z(790), 0, 0, 0.20, 0.12)])
loft('cloth', [(Z(830), 0, 0.0, 0.205, 0.125), (Z(740), 0, 0.005, 0.222, 0.138), (Z(660), 0, 0.0, 0.222, 0.145), (Z(590), 0, 0.0, 0.208, 0.15), (Z(500), 0, -0.002, 0.20, 0.158),
                (Z(420), 0, 0, 0.21, 0.155), (Z(360), 0, 0, 0.215, 0.14), (Z(315), 0, 0.005, 0.185, 0.12), (Z(290), 0, 0.008, 0.095, 0.095), (Z(268), 0, 0.005, 0.09, 0.09)], e=2.8)
# ジャケットの前ポケット・襟
for sx in (-1, 1):
    box('cloth', (sx * 0.145, -0.152, Z(700)), (0.085, 0.03, 0.10)); box('cloth', (sx * 0.15, -0.14, Z(450)), (0.075, 0.03, 0.07))
    box('cloth', (sx * 0.075, 0.0, Z(300)+0.01), (0.06, 0.2, 0.05))                                    # 襟
# --- 胸のチェストリグ（タン色のポーチ）と背中のハーネス ---
box('carrier', (0, -0.168, Z(500)), (0.2, 0.04, 0.36))
for i in range(4): box('carrier', (-0.075 + i * 0.05, -0.19, Z(440)), (0.043, 0.045, 0.09))
for i in range(6): box('carrier', (-0.1 + i * 0.04, -0.19, Z(600)), (0.036, 0.05, 0.10))
for sx in (-1, 1):
    limb('strap', (sx * 0.16, 0.12, Z(320)), (sx * 0.0, 0.158, Z(380)), 0.014, 0.014, 6); limb('strap', (sx * 0.0, 0.158, Z(380)), (-sx * 0.13, 0.152, Z(560)), 0.014, 0.014, 6)
box('strap', (0, 0.155, Z(555)), (0.32, 0.024, 0.04))
# --- 腕（Aポーズ）：肩→ひじ→手首（三面図の画素から）---
for sx in (-1, 1):
    sh = (sx * 0.19, 0.0, 1.43); el = (sx * 0.289, 0.005, 1.13); wr = (sx * 0.368, -0.005, 0.873)
    ball('sleeve', sh, 0.066, seg=14); limb('sleeve', sh, el, 0.070, 0.054); ball('sleeve', el, 0.054); limb('sleeve', el, wr, 0.052, 0.044)
    limb('sleeve', (sx * 0.36, -0.005, 0.90), (sx * 0.368, -0.005, 0.86), 0.048, 0.048)                    # 袖口
    ball('hand', (sx * 0.378, -0.01, 0.80), 0.046, (0.85, 0.7, 1.45), 12)                               # 手
    limb('hand', (sx * 0.375, -0.012, 0.84), (sx * 0.382, -0.03, 0.72), 0.03, 0.026, 8)
# --- 首・頭・帽子・ひげ ---
limb('skin', (0, 0.0, 1.50), (0, -0.005, 1.575), 0.052, 0.050)
HC = (0.0, -0.014, 1.64)
ball('skin', HC, 1.0, (0.066, 0.085, 0.118), 18)                                                   # 頭
ball('skin', (0, -0.098, 1.625), 0.02, (0.9, 1.1, 1.3), 8)                                         # 鼻
ball('hair', (0, 0.025, 1.68), 1.0, (0.07, 0.082, 0.08), 12)                                       # 髪（帽子の下）
ball('hair', (0, -0.055, 1.545), 1.0, (0.060, 0.052, 0.058), 12); ball('hair', (0, -0.07, 1.505), 1.0, (0.048, 0.04, 0.05), 10)   # ひげ
bh = bmesh.new(); bmesh.ops.create_uvsphere(bh, u_segments=22, v_segments=12, radius=0.10)
bmesh.ops.delete(bh, geom=[v for v in bh.verts if v.co.z < -0.012], context='VERTS')
bmesh.ops.transform(bh, matrix=Matrix.Translation((0, 0.0, 1.70)) @ Matrix.Diagonal((0.97, 1.12, 1.0, 1)), verts=bh.verts)
vm = {v: BM['cap'].verts.new(v.co) for v in bh.verts}
for f in bh.faces:
    try: BM['cap'].faces.new([vm[v] for v in f.verts])
    except ValueError: pass
bh.free()
box('cap', (0, -0.115, 1.708), (0.155, 0.075, 0.012), (0.18, 0, 0))                                    # つば
# ================= 仕上げ =================
objs = []
for k, bm in BM.items():
    if not bm.verts: bm.free(); continue
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(k); bm.to_mesh(me); bm.free()
    m, kind, vox = MATS[k]
    for p in me.polygons: p.use_smooth = kind != 'hard'
    o = bpy.data.objects.new('enemy_' + k, me); o.data.materials.append(m); sc.collection.objects.link(o); objs.append(o)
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
    S_, IW, IH, FEET = 1399.0/1.8, 1909.0, 1540.0, 1469.0; CXF, CXB, CXS = 389.0, 1518.0, 958.0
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
            bg = nd('ShaderNodeMapRange'); bg.clamp = True; bg.inputs['From Min'].default_value = 0.52; bg.inputs['From Max'].default_value = 0.60; Lk.new(bw.outputs[0], bg.inputs[0])
            dk = nd('ShaderNodeRGB'); dk.outputs[0].default_value = (0.05, 0.055, 0.04, 1)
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
    for o in objs:
        if o.name.endswith(('_sleeve', '_hand')):
            vg = o.vertex_groups.new(name='armv'); vg.add([v.index for v in o.data.vertices], 1.0, 'REPLACE')
    cache = {}
    for o in objs:
        if o.name.endswith('_glass'): continue
        o.data.materials.clear(); o.data.materials.append(proj_mat(o.name))
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join(); jo = bpy.context.view_layer.objects.active; jo.name = 'enemy'
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.003); bpy.ops.object.mode_set(mode='OBJECT')
    tex = bpy.data.images.new('enemy_tex', 2048, 2048)
    for slot in jo.material_slots:
        t = slot.material.node_tree.nodes.new('ShaderNodeTexImage'); t.image = tex; slot.material.node_tree.nodes.active = t
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 8; sc.cycles.use_denoising = False
    sc.render.bake.use_pass_direct = False; sc.render.bake.use_pass_indirect = False; sc.render.bake.use_pass_color = True; sc.render.bake.margin = 8
    bpy.ops.object.bake(type='DIFFUSE')
    tex.filepath_raw = os.path.join(OUT, 'enemy_tex.png'); tex.file_format = 'PNG'; tex.save()
    fm = bpy.data.materials.new('enemy'); fm.use_nodes = True; fb = fm.node_tree.nodes['Principled BSDF']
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
if TEX:
    bpy.data.images['enemy_tex'].pack(); bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'enemy_body.blend'))
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, ('enemy_tex.glb' if TEX else 'enemy.glb')), export_format='GLB', use_selection=True, export_apply=True, export_yup=True)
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
    sc.render.filepath = os.path.join(OUT, ('enemytex_%s.png' if TEX else 'enemy_%s.png') % name); bpy.ops.render.render(write_still=True)
