"""次の敵「HEL」正面イラスト（Blender / 正投影 / 均一光 / 背景均一）。
実行: bpyenv/bin/python hel_front.py -- <out.png> [yaw度]   yaw=0 正面, 90 右側面, 180 背面"""
import bpy, bmesh, sys, math, random
from mathutils import Vector
A = sys.argv[sys.argv.index('--')+1:]; OUT = A[0]; YAW = float(A[1]) if len(A) > 1 else 0.0
random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
def N(nt, t, **kw):
    n = nt.nodes.new(t)
    for k, v in kw.items(): setattr(n, k, v)
    return n
def mat(name, base, rough, metal, grime=0.6, bump=0.4, emit=None):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    o = N(nt, 'ShaderNodeOutputMaterial'); p = N(nt, 'ShaderNodeBsdfPrincipled')
    if emit:
        p.inputs['Base Color'].default_value = (*[c*.1 for c in emit], 1); p.inputs['Emission Color'].default_value = (*emit, 1); p.inputs['Emission Strength'].default_value = 5
        nt.links.new(p.outputs[0], o.inputs[0]); return m
    tc = N(nt, 'ShaderNodeTexCoord'); mp = N(nt, 'ShaderNodeMapping'); mp.inputs['Scale'].default_value = (.18, .18, .18); nt.links.new(tc.outputs['Object'], mp.inputs[0])
    nz = N(nt, 'ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 3; nz.inputs['Detail'].default_value = 12; nz.inputs['Roughness'].default_value = .65; nt.links.new(mp.outputs[0], nz.inputs['Vector'])
    cr = N(nt, 'ShaderNodeValToRGB'); nt.links.new(nz.outputs['Fac'], cr.inputs[0]); cr.color_ramp.elements[0].position = .3; cr.color_ramp.elements[1].position = .75
    cr.color_ramp.elements[0].color = (*[c*(1-grime*.8) for c in base], 1); cr.color_ramp.elements[1].color = (*[min(1, c*1.2) for c in base], 1)
    # 上から垂れる汚れ（縦に伸びたノイズ）
    mp2 = N(nt, 'ShaderNodeMapping'); mp2.inputs['Scale'].default_value = (1.6, 1.6, .1); nt.links.new(tc.outputs['Object'], mp2.inputs[0])
    n2 = N(nt, 'ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 2.2; n2.inputs['Detail'].default_value = 6; nt.links.new(mp2.outputs[0], n2.inputs['Vector'])
    r2 = N(nt, 'ShaderNodeValToRGB'); r2.color_ramp.elements[0].position = .45; r2.color_ramp.elements[1].position = .7; nt.links.new(n2.outputs['Fac'], r2.inputs[0])
    r2.color_ramp.elements[0].color = (1, 1, 1, 1); r2.color_ramp.elements[1].color = (.25, .22, .2, 1)
    mx = N(nt, 'ShaderNodeMixRGB', blend_type='MULTIPLY'); mx.inputs['Fac'].default_value = grime; nt.links.new(cr.outputs[0], mx.inputs['Color1']); nt.links.new(r2.outputs[0], mx.inputs['Color2'])
    nt.links.new(mx.outputs[0], p.inputs['Base Color']); p.inputs['Metallic'].default_value = metal; p.inputs['Roughness'].default_value = rough
    bp = N(nt, 'ShaderNodeBump'); bp.inputs['Strength'].default_value = bump; bp.inputs['Distance'].default_value = .06; nt.links.new(nz.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs[0], p.inputs['Normal'])
    nt.links.new(p.outputs[0], o.inputs[0]); return m
IRON = mat('iron', (.07, .075, .085), .5, .85); IRON2 = mat('iron2', (.13, .135, .15), .55, .75)
BONE = mat('bone', (.62, .58, .5), .42, 0.0, grime=.7, bump=.25); RUST = mat('rust', (.22, .1, .05), .7, .5, grime=.9)
GLOW = mat('glow', None, 0, 0, emit=(1.0, .08, .05)); VOID = mat('void', (.005, .005, .007), .9, 0, grime=0, bump=0)
root = bpy.data.objects.new('root', None); sc.collection.objects.link(root)
def fin(o, m, bevel=.0, smooth=True):
    o.data.materials.append(m)
    for p in o.data.polygons: p.use_smooth = smooth
    if bevel:
        b = o.modifiers.new('b', 'BEVEL'); b.width = bevel; b.segments = 3; b.limit_method = 'ANGLE'; b.angle_limit = math.radians(40)
    o.parent = root; return o
def box(m, sx, sy, sz, x, y, z, bevel=.4, rx=0, ry=0, rz=0, taper=None):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        if taper and v.co.z < 0: v.co.x *= taper[0]; v.co.y *= taper[1]
        v.co.x *= sx; v.co.y *= sy; v.co.z *= sz
    me = bpy.data.meshes.new('b'); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new('b', me); sc.collection.objects.link(o)
    o.location = (x, y, z); o.rotation_euler = (math.radians(rx), math.radians(ry), math.radians(rz)); return fin(o, m, bevel, smooth=False)
def cyl(m, r, h, x, y, z, rx=0, ry=0, rz=0, seg=24, r2=None, bevel=.0):
    bpy.ops.mesh.primitive_cone_add(vertices=seg, radius1=r, radius2=(r if r2 is None else r2), depth=h, location=(x, y, z), rotation=(math.radians(rx), math.radians(ry), math.radians(rz)))
    o = bpy.context.object; sc.collection.objects.link(o) if o.name not in sc.collection.objects else None; return fin(o, m, bevel)
def sph(m, sx, sy, sz, x, y, z):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=40, ring_count=24, radius=1, location=(x, y, z)); o = bpy.context.object; o.scale = (sx, sy, sz); return fin(o, m)
def tor(m, R, r, x, y, z, rx=90, ry=0, rz=0, sx=1, sy=1, sz=1):
    bpy.ops.mesh.primitive_torus_add(major_segments=64, minor_segments=14, major_radius=R, minor_radius=r, location=(x, y, z), rotation=(math.radians(rx), math.radians(ry), math.radians(rz)))
    o = bpy.context.object; o.scale = (sx, sy, sz); return fin(o, m)
def limb(m, p0, p1, r0, r1, seg=18):  # p0→p1 のテーパー円柱
    p0, p1 = Vector(p0), Vector(p1); d = p1-p0; mid = (p0+p1)/2
    bpy.ops.mesh.primitive_cone_add(vertices=seg, radius1=r0, radius2=r1, depth=d.length, location=mid)
    o = bpy.context.object; o.rotation_euler = (Vector((0, 0, -1)).rotation_difference(d.normalized())).to_euler(); return fin(o, m)

# ===== 寸法: 全高 約140（Z上, 正面=-Y）, 左右対称 =====
for s in (-1, 1):
    # 脚: 足 → 下腿 → 膝 → 大腿
    box(IRON, 15, 24, 5, s*12, -2, 2.5, bevel=.8)                       # 足
    box(IRON2, 11, 12, 4, s*12, 0, 7, bevel=.7)                         # 足首カバー
    limb(IRON, (s*12, 0, 8), (s*12.5, 0, 40), 4.2, 5.6)                 # 下腿（細く長い）
    box(IRON2, 9, 3, 26, s*12.5, -5.5, 24, bevel=.6, taper=(.8, 1))    # すね装甲
    cyl(IRON2, 7, 9, s*12.5, 0, 42, rx=90); tor(RUST, 6.2, .6, s*12.5, -4.6, 42)  # 膝
    limb(IRON, (s*12.5, 0, 43), (s*12, 0, 72), 6.4, 7.6)                # 大腿
    box(IRON2, 13, 4, 22, s*12.2, -6.5, 58, bevel=.8, taper=(.85, 1))  # 大腿装甲
    # 腕: 肩 → 上腕 → 肘 → 前腕 → 5本指（極端に長く、床近くまで届く）
    sh = Vector((s*27, 0, 112)); el = Vector((s*37, -2, 72)); wr = Vector((s*41, -3, 36))
    sph(IRON2, 8, 8.5, 7, *sh)                                          # 肩
    box(IRON, 18, 12, 4, s*28, 0, 119, bevel=1.2, rz=s*-6)              # 肩の笠
    limb(IRON, sh, el, 3.6, 2.6); sph(IRON2, 3.6, 3.6, 3.6, *el); limb(IRON, el, wr, 2.6, 1.7)
    sph(IRON2, 3, 3, 3, *wr)
    for k in range(5):                                                   # 指
        a = (k-2)*7.0; ln = 22 + (3 if k in (1, 2, 3) else 0) + (k % 2)*3
        tip = wr + Vector((math.sin(math.radians(a))*ln*.9 + s*(k-2)*.0, -1.5, -math.cos(math.radians(a))*ln))
        limb(BONE, wr + Vector((0, 0, -1)), tip, .9, .35, seg=10)
        mid = (wr+tip)/2; sph(BONE, .8, .8, .8, *mid)
# 骨盤と腰
box(IRON, 38, 18, 8, 0, 0, 74, bevel=1.2, taper=(.75, .9)); box(IRON2, 26, 4, 9, 0, -9.5, 75, bevel=.8)
cyl(IRON2, 5, 8, 0, 0, 80)                                               # 腰の関節
# 胴: 肩幅広→腰細の逆三角形ケージ。中は暗い空洞＋赤い核
box(IRON, 48, 22, 30, 0, 2, 99, bevel=1.5, taper=(.55, .8)); box(VOID, 34, 4, 26, 0, -9.4, 98, bevel=.5, taper=(.6, 1))
sph(GLOW, 4.6, 2.4, 4.6, 0, -10.6, 100)                                       # 胸の核（赤）
tor(IRON, 6.8, 1.0, 0, -10.4, 100, rx=90)
for i in range(8):                                                       # あばら骨（前に張り出すアーチ）
    z = 88 + i*3.6; w = 17 - abs(i-3.5)*.0 - (i*.15)
    b = tor(BONE, w, .9, 0, -9.0, z, rx=90, sx=1.0, sy=1.0, sz=.55); b.scale = (1.0, .9, .45)
box(BONE, 2.2, 2.5, 30, 0, -11, 99, bevel=.5)                            # 胸骨
# 首（極端に細長い）と頭（のっぺらぼうの面）
limb(IRON, (0, 0, 112), (0, -1, 128), 2.2, 1.6)
for z in (116, 120, 124): tor(IRON2, 3.0, .5, 0, 0, z, rx=0)
sph(BONE, 9.5, 8.5, 15, 0, -2, 142)                                     # 頭（縦に長い楕円）
box(VOID, .9, 3, 20, 0, -9.8, 142, bevel=.2)                              # 縦スリット
for i in range(9):                                                       # 頭の周りの光輪に並ぶ小さな目
    a = math.radians(-100 + i*25); R = 20
    sph(GLOW, .95, .95, .95, math.sin(a)*R, -6, 142 - math.cos(a)*R*-1*-1 + 0)
tor(IRON2, 20, .55, 0, 3, 142, rx=90)                                    # 光輪（頭の後ろ）
# 腰から垂れる鎖とヴェール（背面側に、長さの違う縦スラットで布のように）
for i in range(17):
    x = -19 + i*2.4; L = 34 + random.uniform(-8, 8) - abs(x)*.15
    box(IRON2 if i % 3 else RUST, 2.0, .6, L, x, 9 + abs(x)*.05, 108 - L/2 + 4 - abs(x)*.28, bevel=.15, rx=random.uniform(-3, 3))
for i in range(10):
    x = -12 + i*2.7; L = 22 + random.uniform(0, 14)
    limb(IRON, (x, -3, 71), (x + random.uniform(-.8, .8), -3.5, 71-L), .55, .5, seg=8)
for s in (-1, 1):   # 背中のアンテナ状スパイク（シルエットを不気味に）
    for k in range(3):
        limb(IRON2, (s*(20+k*4), 6, 118), (s*(26+k*6), 9, 138+k*6), 1.2, .15, seg=10)

# ===== 撮影: 正投影・均一照明・背景均一 =====
root.rotation_euler[2] = math.radians(YAW)
cam = bpy.data.cameras.new('c'); cam.type = 'ORTHO'; cam.ortho_scale = 196; co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co)
co.location = (0, -400, 82); co.rotation_euler = (math.radians(90), 0, 0); sc.camera = co
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; bg = w.node_tree.nodes['Background']; bg.inputs[0].default_value = (.5, .5, .52, 1); bg.inputs[1].default_value = 1.1
for (x, z, e) in ((0, 80, 60000), (-120, 140, 20000), (120, 140, 20000)):   # 大きな面光源で均一に
    l = bpy.data.lights.new('l', 'AREA'); l.energy = e; l.size = 220; lo = bpy.data.objects.new('l', l); sc.collection.objects.link(lo)
    lo.location = (x, -330, z); lo.rotation_euler = (math.radians(90), 0, 0)
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = int(__import__('os').environ.get('SAMPLES', 48)); sc.cycles.use_denoising = True
sc.view_settings.view_transform = 'Standard'; sc.render.resolution_x = 1024; sc.render.resolution_y = 1536; sc.render.filepath = OUT; sc.render.image_settings.file_format = 'PNG'
bpy.ops.render.render(write_still=True)
