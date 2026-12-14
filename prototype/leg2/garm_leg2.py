"""ガルム脚（参照: 4面図v14 + ターンテーブル動画のフレーム）。Blender。<=1万三角形、主要装甲は別オブジェクト、ピボット3か所、GLB書き出し。
実行: bpyenv/bin/python garm_leg2.py -- <out_dir> [render(0/1)]   前=-X、脚幅方向=Y、上=Z。"""
import bpy, bmesh, sys, math, os
from mathutils import Vector
A = sys.argv[sys.argv.index('--')+1:]; OUT = A[0]; DO_RENDER = (A[1] == '1') if len(A) > 1 else True
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
def mat(name, c, rough, metal, em=None):
    m = bpy.data.materials.new(name); m.use_nodes = True; p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*c, 1); p.inputs['Roughness'].default_value = rough; p.inputs['Metallic'].default_value = metal
    if em: p.inputs['Emission Color'].default_value = (*em, 1); p.inputs['Emission Strength'].default_value = 4
    return m
M = dict(armor=mat('armor', (.075, .08, .09), .62, .65), dark=mat('dark', (.028, .03, .034), .55, .75), steel=mat('steel', (.34, .35, .37), .34, 1.0), rubber=mat('rubber', (.012, .012, .014), .8, 0),
         yellow=mat('yellow', (.5, .34, .035), .6, .2), red=mat('red', (.45, .045, .03), .6, .2), glow=mat('glow', (.1, .04, .01), .5, 0, em=(1, .45, .1)), white=mat('white', (.55, .55, .5), .6, .1))
def empty(name, loc, parent=None):
    e = bpy.data.objects.new(name, None); sc.collection.objects.link(e); e.location = loc
    if parent: e.parent = parent
    return e
def fin(o, m, parent, bevel=0.0, bseg=1):
    o.data.materials.append(M[m])
    for p in o.data.polygons: p.use_smooth = False
    if bevel: b = o.modifiers.new('b', 'BEVEL'); b.width = bevel; b.segments = bseg; b.limit_method = 'ANGLE'; b.angle_limit = math.radians(40)
    o.parent = parent; o.matrix_parent_inverse = parent.matrix_world.inverted(); return o
def box(name, m, parent, size, loc, rot=(0, 0, 0), bevel=0.35, taper=None, bseg=1):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        if taper and v.co.z < 0: v.co.x *= taper[0]; v.co.y *= taper[1]
        v.co.x *= size[0]; v.co.y *= size[1]; v.co.z *= size[2]
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
    o.location = loc; o.rotation_euler = [math.radians(r) for r in rot]; return fin(o, m, parent, bevel, bseg)
def cyl(name, m, parent, r, d, loc, rot=(0, 0, 0), seg=24, r2=None, bevel=0.0):
    bpy.ops.mesh.primitive_cone_add(vertices=seg, radius1=r, radius2=(r if r2 is None else r2), depth=d, location=loc, rotation=[math.radians(a) for a in rot])
    o = bpy.context.object; o.name = name; return fin(o, m, parent, bevel)
def tor(name, m, parent, R, r, loc, rot=(90, 0, 0), seg=28):
    bpy.ops.mesh.primitive_torus_add(major_segments=seg, minor_segments=6, major_radius=R, minor_radius=r, location=loc, rotation=[math.radians(a) for a in rot])
    o = bpy.context.object; o.name = name; return fin(o, m, parent)
def sph(name, m, parent, r, loc):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=r, location=loc); o = bpy.context.object; o.name = name; return fin(o, m, parent)
def limb(name, m, parent, p0, p1, r, seg=10, r2=None):
    p0, p1 = Vector(p0), Vector(p1); d = p1 - p0
    bpy.ops.mesh.primitive_cone_add(vertices=seg, radius1=r, radius2=(r if r2 is None else r2), depth=d.length, location=(p0 + p1) / 2)
    o = bpy.context.object; o.name = name; o.rotation_euler = Vector((0, 0, 1)).rotation_difference(d.normalized()).to_euler(); return fin(o, m, parent)
def loft(name, m, parent, secs, n=3.2, seg=20, cap=True):
    """断面リング(z, cx, hx, hy)を積む。スーパー楕円(指数n)＝角の丸い断面。端は閉じる"""
    bm = bmesh.new(); rings = []
    for (z, cx, hx, hy) in secs:
        ring = []
        for k in range(seg):
            t = 2 * math.pi * k / seg; c, sn = math.cos(t), math.sin(t)
            ring.append(bm.verts.new((cx + hx * math.copysign(abs(c) ** (2 / n), c), hy * math.copysign(abs(sn) ** (2 / n), sn), z)))
        rings.append(ring)
    for a, b in zip(rings[:-1], rings[1:]):
        for k in range(seg): bm.faces.new((a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k]))
    if cap:
        bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
    return fin(o, m, parent, 0.0)
STEPS = [(1.0, 1.0, 'steel'), (.86, 1.2, 'dark'), (.72, 1.0, 'armor'), (.58, 1.3, 'steel'), (.44, 1.4, 'dark'), (.28, 1.6, 'armor')]
def stepped(pref, parent, c, y0, s_, R, n=5, seg=16, sat=False):   # 大きさの異なる同心円を段状に重ねる（軸=Y）。c=(x,z)、y0=面の位置
    cum = 0.0
    for k, (rf, h, m) in enumerate(STEPS[:n]):
        cyl(f'{pref}_st{k}', m, parent, R * rf, h, (c[0], s_ * (y0 + cum + h / 2 - .2), c[1]), rot=(90, 0, 0), seg=seg); cum += h
    if sat:   # 縁の小円（大きさ違い）
        for k, (ang, rr) in enumerate(((35, .17), (155, .11), (265, .14))):
            a = math.radians(ang); cyl(f'{pref}_sat{k}', 'steel' if k != 1 else 'yellow', parent, R * rr, 1.1, (c[0] + math.cos(a) * R * .8, s_ * (y0 + .45), c[1] + math.sin(a) * R * .8), rot=(90, 0, 0), seg=8)
def disc_pair(pref, parent, z, R, depth, yo, hub=True, ring=True):   # 左右の円盤（軸=Y）。縁に段付きの同心円
    big = R > 8
    for s_, n in ((1, 'L'), (-1, 'R')):
        cyl(f'{pref}_disc_{n}', 'armor', parent, R, depth, (0, s_ * yo, z), rot=(90, 0, 0), seg=20 if big else 14, bevel=.5)
        stepped(f'{pref}_{n}', parent, (0, z), yo + depth / 2, s_, R * .94, n=5 if big else 3, seg=16 if big else 12, sat=big)
def hazard(prefix, parent, y, zc, h, x0, x1, n=4, m='yellow'):   # 斜めの黄色い帯
    for i in range(n):
        z = zc - h / 2 + (i + .5) * h / n
        box(f'{prefix}_{i}', m, parent, (abs(x1 - x0) * .85, .5, 1.0), ((x0 + x1) / 2, y, z), rot=(0, -38, 0), bevel=0)
root = empty('Leg', (0, 0, 0)); sc.collection.objects.link(root) if root.name not in sc.collection.objects else None
HIP_Z, KNEE_Z, ANK_Z = 105.0, 56.0, 14.5
hip = empty('Pivot_Hip', (0, 0, HIP_Z), root); knee = empty('Pivot_Knee', (0, 0, KNEE_Z - HIP_Z), hip); ank = empty('Pivot_Ankle', (0, 0, ANK_Z - KNEE_Z), knee)
bpy.context.view_layer.update()
# ---- 股関節（胴体側に残る）：大きな二連円盤とハブ ----
disc_pair('hip', root, HIP_Z, 10.5, 8.0, 8.5)
box('hip_hub', 'dark', root, (9, 12, 15), (0, 0, HIP_Z), bevel=.5)
box('hip_panel', 'white', root, (.5, 4, 1.4), (-4.9, 0, HIP_Z + 2.5), bevel=0); box('hip_panel2', 'yellow', root, (.5, 4, 1.0), (-4.9, 0, HIP_Z + .6), bevel=0)
# ---- 大腿（股関節ピボットの子）：箱型の大きな装甲 ----
box('thigh_clamp', 'dark', hip, (11, 10, 7), (0, 0, HIP_Z - 8.5), bevel=.5)
box('thigh_front', 'armor', hip, (4.5, 10, 25), (-5.8, 0, 81), bevel=1.7, bseg=2)
# ---- 曲面装甲（loft）：大腿・すね・膝ガード ----
loft('thigh_shell', 'armor', hip, [(65.2, 3.8, 4.2, 3.2), (66.6, 3.8, 6.6, 4.4), (68.6, 3.6, 8.0, 5.4), (74, 3.5, 8.6, 5.7), (82, 3.5, 8.7, 5.75), (90, 3.8, 8.4, 5.6), (94, 4.2, 7.6, 5.2), (96.4, 4.6, 6.0, 4.4), (97.6, 4.8, 3.6, 3.2)], n=3.4, seg=20)
loft('shin_main', 'armor', knee, [(15.5, 0.6, 3.4, 3.0), (17.0, .5, 4.0, 3.5), (26, .6, 5.0, 4.3), (36, 1.0, 5.9, 4.9), (45, .9, 6.2, 5.1), (49.5, .6, 5.4, 4.6), (51.0, .4, 3.8, 3.4)], n=3.0, seg=16)
loft('shin_front', 'armor', knee, [(22, -4.2, 1.2, 3.0), (28, -5.6, 1.5, 3.6), (36, -6.9, 1.7, 3.9), (44, -7.3, 1.6, 3.9), (49, -6.4, 1.3, 3.4)], n=3.6, seg=14)
loft('knee_crest', 'armor', hip, [(64.0, -7.0, 1.4, 4.2), (60.0, -10.4, 2.0, 4.8), (55.5, -11.0, 2.2, 4.8), (51.5, -9.0, 1.8, 4.4), (48.5, -6.0, 1.2, 3.6)], n=3.6, seg=14)
box('thigh_rear', 'armor', hip, (2.4, 10, 24), (13.2, 0, 80.5), bevel=1.0, bseg=2)
for i in range(4): box(f'thigh_vent_{i}', 'rubber', hip, (.5, 7.5, .8), (14.6, 0, 74 + i * 3.4), bevel=0)
for s, n in ((1, 'L'), (-1, 'R')):
    box(f'thigh_side_{n}', 'armor', hip, (15, 1.8, 27), (3.5, s * 6.4, 80.5), bevel=.85, bseg=2)
    hazard(f'thigh_hz_{n}', hip, s * 7.5, 80.5, 22, -2, 8, n=4)
    cyl(f'thigh_hyd_sleeve_{n}', 'dark', hip, 1.8, 13, (-9.5, s * 3.8, 90), rot=(0, 8, 0), seg=10); cyl(f'thigh_hyd_rod_{n}', 'steel', hip, 1.0, 20, (-10.3, s * 3.8, 76), rot=(0, 8, 0), seg=8)
box('thigh_light', 'glow', hip, (.4, 2.0, 1.0), (-8.4, 0, 70), bevel=0)
# ---- 膝（大腿の子）----
knee_pivot = knee
disc_pair('knee', hip, KNEE_Z, 9.5, 7.0, 8.0)
box('knee_hub', 'dark', hip, (9, 11, 12), (0, 0, KNEE_Z), bevel=.5)
for s, n in ((1, 'L'), (-1, 'R')): cyl(f'knee_drum_{n}', 'armor', hip, 4.6, 3.2, (-1.5, s * 8.2, 47), rot=(90, 0, 0), seg=16); cyl(f'knee_drum_hub_{n}', 'steel', hip, 2.0, 1.0, (-1.5, s * 9.9, 47), rot=(90, 0, 0), seg=10)
# ---- 下腿（膝ピボットの子）：先細りの装甲 ----
box('shin_warning', 'red', knee, (.5, 4, 3), (-7.4, 0, 43), bevel=0)
for s, n in ((1, 'L'), (-1, 'R')):
    box(f'shin_side_{n}', 'armor', knee, (10, 1.6, 30), (0, s * 4.7, 34), bevel=.4, taper=(.7, 1))
    hazard(f'shin_hz_{n}', knee, s * 5.6, 33, 22, -3, 3, n=4)
    limb(f'shin_hyd_{n}', 'steel', knee, (-8.2, s * 2.4, 50), (-6.2, s * 2.4, 18), 1.0, seg=8)
    limb(f'shin_cable_{n}', 'rubber', knee, (6.2, s * 1.8, 50), (5.0, s * 1.8, 19), .85, seg=6)
cyl('shin_knee_cap', 'dark', knee, 5.5, 5, (0, 0, 49), seg=14, rot=(90, 0, 0))
# ---- 足首（足首ピボットの子）と足：スパイダー状の4本爪 ----
disc_pair('ankle', ank, ANK_Z, 4.4, 3.0, 5.0, ring=False)
sph('ankle_ball', 'dark', ank, 3.6, (0, 0, ANK_Z))
box('foot_core', 'armor', ank, (9, 8, 4), (0, 0, 8), bevel=.5); cyl('foot_hub', 'dark', ank, 5.0, 3.2, (0, 0, 5), seg=14)
for k, ang in enumerate((40, 140, 220, 320)):
    a = math.radians(ang); c = Vector((math.cos(a) * 8.5, math.sin(a) * 8.5, 3.2))
    box(f'foot_claw_{k}', 'armor', ank, (14, 3.4, 2.8), tuple(c), rot=(0, 0, ang), bevel=.4)
    box(f'foot_pad_{k}', 'rubber', ank, (3.2, 3.6, 1.2), (math.cos(a) * 15.5, math.sin(a) * 15.5, .6), rot=(0, 0, ang), bevel=.2)

# ---- 追加ディテール（参照の「機械の寄せ集め」感）----
for s, n in ((1, 'L'), (-1, 'R')):
    box(f'thigh_panel_{n}', 'dark', hip, (8, 1.0, 6), (6.5, s * 7.6, 86), bevel=.3); box(f'thigh_label_{n}', 'white', hip, (3, .5, 1.6), (4.5, s * 8.2, 86.5), bevel=0)
    tor(f'thigh_cable_{n}', 'rubber', hip, 5.5, .55, (11.5, s * 3.0, 94.5), rot=(0, 90, 0), seg=10)
    cyl(f'thigh_hyd2_sleeve_{n}', 'dark', hip, 1.5, 10, (-9.6, s * 6.2, 66.5), rot=(0, -6, 0), seg=10); cyl(f'thigh_hyd2_rod_{n}', 'steel', hip, .85, 16, (-9.0, s * 6.2, 56), rot=(0, -6, 0), seg=8)
    for zz in (32.0, 22.5):
        stepped(f'shin_disc_{n}_{int(zz)}', knee, (0, zz), 6.3, s, 3.0, n=3, seg=12)
for s, n in ((1, 'L'), (-1, 'R')):
    stepped(f'shin_big_{n}', knee, (1.0, 42.0), 6.5, s, 4.2, n=4, seg=14); stepped(f'thigh_rim_a_{n}', hip, (-2.0, 93.0), 7.9, s, 3.4, n=3, seg=12); stepped(f'thigh_rim_b_{n}', hip, (8.5, 69.0), 7.9, s, 2.6, n=3, seg=10)
for i in range(3): limb(f'shin_cable_b{i}', 'rubber', knee, (6.8, (i - 1) * 1.6, 50), (5.3, (i - 1) * 1.6, 20), .7, seg=6)
box('shin_lower_guard', 'armor', knee, (9, 7.5, 6), (0, 0, 17.5), bevel=2.0, bseg=2); box('shin_label', 'white', knee, (.5, 3.0, 2.0), (-6.0, 0, 27), bevel=0)
for k, ang in enumerate((40, 140, 220, 320)):   # 爪を2節に
    a = math.radians(ang); box(f'foot_claw2_{k}', 'dark', ank, (5.5, 2.4, 2.0), (math.cos(a) * 16.0, math.sin(a) * 16.0, 2.2), rot=(0, 0, ang), bevel=.3)
cyl('foot_stack_a', 'steel', ank, 2.6, 3.5, (0, 0, 9.5), seg=12); cyl('foot_stack_b', 'dark', ank, 3.6, 2.0, (0, 0, 11.6), seg=12)
# ---- 細部追加2：継ぎ目・ボルト・配線・足 ----
def bolts(pref, parent, pts, axis='x', r=.55, m='steel', seg=4):
    rot = {'x': (0, 90, 0), 'y': (90, 0, 0), 'z': (0, 0, 0)}[axis]
    for i, p in enumerate(pts): cyl(f'{pref}_{i}', m, parent, r, .7, p, rot=rot, seg=seg)
def seam(name, parent, size, loc, m='rubber'): box(name, m, parent, size, loc, bevel=0)
for s, n in ((1, 'L'), (-1, 'R')):
    for zz in (72.0, 79.5, 87.0): seam(f'thigh_seam_{n}_{int(zz)}', hip, (14.5, .35, .45), (3.5, s * 7.35, zz))
    seam(f'thigh_vseam_{n}', hip, (.45, .35, 26), (-3.2, s * 7.35, 80.5)); seam(f'thigh_vseam2_{n}', hip, (.45, .35, 26), (10.2, s * 7.35, 80.5))
    bolts(f'thigh_bolt_{n}', hip, [(x, s * 7.6, z) for x in (3.5,) for z in (68.5, 75.5, 83.5, 91.0)], 'y')
    box(f'thigh_stripe_{n}', 'red', hip, (.5, 1.2, 8), (-8.1, s * 3.8, 84), bevel=0)
    box(f'thigh_tank_{n}', 'dark', hip, (3.5, 2.2, 14), (14.2, s * 4.2, 86), bevel=.4)
    for zz in (80.0, 92.0): cyl(f'thigh_tank_band_{n}_{int(zz)}', 'steel', hip, 1.4, .9, (14.2, s * 4.2, zz), seg=8)
for i in range(3): limb(f'thigh_hose_{i}', 'rubber', hip, (-6.5 + i * .3, (i - 1) * 2.4, 94.5), (-8.3, (i - 1) * 1.8, 68), .5, seg=6)
for x in (-7.5, 0, 7.5, 14): box(f'thigh_rib_{x}', 'dark', hip, (1.2, 8.4, 1.2), (x, 0, 99.2), bevel=0)
for s, n in ((1, 'L'), (-1, 'R')):
    pass
    limb(f'hip_pipe_{n}', 'steel', root, (-7.5, s * 5.5, HIP_Z + 8), (-8.5, s * 5.5, HIP_Z - 7), .9, seg=8)
for s, n in ((1, 'L'), (-1, 'R')):
    pass
for k in range(3): seam(f'knee_guard_line_{k}', hip, (.4, 8.4, .4), (-11.6, 0, KNEE_Z - 2 + k * 2.6))
for s, n in ((1, 'L'), (-1, 'R')):
    for zz in (22.0, 29.0, 38.0, 45.0): seam(f'shin_seam_{n}_{int(zz)}', knee, (9.0 * (.72 + .28 * (zz - 17) / 33), .35, .4), (0, s * 5.55, zz))
    bolts(f'shin_bolt_{n}', knee, [(x, s * 5.6, z) for x in (0.0,) for z in (24.0, 31.0, 41.0, 47.0)], 'y', r=.5)
    box(f'shin_vent_{n}', 'dark', knee, (5.0, .8, 4.0), (0, s * 6.0, 39.0), bevel=0)
    for k in range(3): seam(f'shin_vent_slat_{n}_{k}', knee, (4.2, .3, .35), (0, s * 6.5, 37.8 + k * 1.2), m='steel')
for k in range(3): seam(f'shin_front_seam_{k}', knee, (.4, 6.5, .4), (-7.2, 0, 26 + k * 6))
box('shin_visor', 'armor', knee, (6.5, 10.5, 2.5), (-3.5, 0, 50.5), bevel=1.1, bseg=2); box('shin_stripe_y', 'yellow', knee, (.5, 6, 1.4), (-7.0, 0, 46), bevel=0)
box('shin_stripe_r', 'red', knee, (.5, 6, 1.0), (-7.1, 0, 31), bevel=0)
for i in range(4): box(f'shin_rear_rib_{i}', 'dark', knee, (1.0, 7.0, 1.0), (4.3 + i * .15, 0, 24 + i * 6), bevel=0)
for s, n in ((1, 'L'), (-1, 'R')):
    limb(f'shin_hose_{n}', 'rubber', knee, (-3.5, s * 5.0, 48), (-2.5, s * 4.6, 19), .55, seg=6)
    cyl(f'shin_clamp_{n}_a', 'steel', knee, .95, 1.0, (-3.2, s * 4.9, 40), seg=8); cyl(f'shin_clamp_{n}_b', 'steel', knee, .95, 1.0, (-2.8, s * 4.8, 28), seg=8)
for s, n in ((1, 'L'), (-1, 'R')):
    limb(f'ankle_hyd_{n}', 'steel', ank, (0, s * 5.2, 20), (0, s * 5.2, 11), .9, seg=8)
    bolts(f'ankle_bolt_{n}', ank, [(math.cos(2*math.pi*k/6) * 3.2, s * 6.9, ANK_Z + math.sin(2*math.pi*k/6) * 3.2) for k in range(4)], 'y', r=.4)
for k, ang in enumerate((40, 140, 220, 320)):
    a = math.radians(ang); ca, sa = math.cos(a), math.sin(a); px, py = -sa, ca
    box(f'foot_claw3_{k}', 'dark', ank, (4.0, 1.9, 1.5), (ca * 20.0, sa * 20.0, 1.6), rot=(0, 0, ang), bevel=0)
    box(f'foot_tip_{k}', 'steel', ank, (2.6, 1.4, 1.1), (ca * 22.8, sa * 22.8, 1.0), rot=(0, 0, ang), bevel=0, taper=(.4, .5))
    box(f'foot_ridge_{k}', 'dark', ank, (10, .8, .7), (ca * 9.5, sa * 9.5, 5.0), rot=(0, 0, ang), bevel=0)
    bolts(f'foot_bolt_{k}', ank, [(ca * d + px * w, sa * d + py * w, 5.0) for d in (9.0,) for w in (-1.0, 1.0)], 'z', r=.35)
    limb(f'foot_hyd_{k}', 'steel', ank, (ca * 4.5, sa * 4.5, 10), (ca * 11, sa * 11, 5.2), .6, seg=6)
    box(f'foot_stripe_{k}', 'yellow', ank, (3.0, 1.0, .4), (ca * 14.0, sa * 14.0, 4.7), rot=(0, 0, ang), bevel=0)
cyl('foot_ring', 'steel', ank, 6.2, .8, (0, 0, 7.0), seg=18); cyl('foot_collar', 'dark', ank, 4.4, 1.6, (0, 0, 13.0), seg=14)
# ---- 質感：継ぎ目なしPBRテクスチャ(tex/)をワールド座標キューブ投影UV(1タイル=24単位)で貼る ----
TEXDIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tex'); TILE = 24.0; _img = {}
BAKE = os.environ.get('BAKE', '1') == '1'; ATLAS = int(os.environ.get('ATLAS', 4096))
def timg(n, cs):
    k = (n, cs)
    if k not in _img:
        im = bpy.data.images.load(os.path.join(TEXDIR, n)); im.colorspace_settings.name = cs; _img[k] = im
    return _img[k]
WEAR = dict(armor=1.0, dark=.8, steel=.35, rubber=0.0, yellow=1.2, red=1.0, white=1.1)
BK = {}   # 素材ごとのベイク用ノード参照
for nm in WEAR:
    m = M[nm]; nt = m.node_tree; L = nt.links; pb = nt.nodes['Principled BSDF']; out = nt.nodes['Material Output']
    uvn = nt.nodes.new('ShaderNodeUVMap'); uvn.uv_map = 'UVMap'
    def tex(f, cs):
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = timg(f, cs); L.new(uvn.outputs['UV'], t.inputs['Vector']); return t
    a, o, n = tex(f'{nm}_albedo.png', 'sRGB'), tex(f'{nm}_orm.png', 'Non-Color'), tex(f'{nm}_normal.png', 'Non-Color')
    sp = nt.nodes.new('ShaderNodeSeparateColor'); L.new(o.outputs['Color'], sp.inputs['Color'])
    nmn = nt.nodes.new('ShaderNodeNormalMap'); L.new(n.outputs['Color'], nmn.inputs['Color']); L.new(nmn.outputs['Normal'], pb.inputs['Normal'])
    # 縁の摩耗：AO(inside)の凸エッジ × ノイズ → 地金
    aoi = nt.nodes.new('ShaderNodeAmbientOcclusion'); aoi.inside = True; aoi.inputs['Distance'].default_value = .2
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 1.4; nz.inputs['Detail'].default_value = 10; nz.inputs['Roughness'].default_value = .65
    tcn = nt.nodes.new('ShaderNodeTexCoord'); L.new(tcn.outputs['Object'], nz.inputs['Vector'])
    inv = nt.nodes.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0; L.new(aoi.outputs['AO'], inv.inputs[1])   # 凸=大
    mix_n = nt.nodes.new('ShaderNodeMath'); mix_n.operation = 'MULTIPLY_ADD'; mix_n.inputs[1].default_value = .9; mix_n.inputs[2].default_value = .45
    L.new(nz.outputs['Fac'], mix_n.inputs[0])
    prod = nt.nodes.new('ShaderNodeMath'); prod.operation = 'MULTIPLY'; L.new(inv.outputs[0], prod.inputs[0]); L.new(mix_n.outputs[0], prod.inputs[1])
    ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.color_ramp.elements[0].position = .22; ramp.color_ramp.elements[1].position = .34; L.new(prod.outputs[0], ramp.inputs['Fac'])
    wsc = nt.nodes.new('ShaderNodeMath'); wsc.operation = 'MULTIPLY'; wsc.inputs[1].default_value = WEAR[nm]; L.new(ramp.outputs['Color'], wsc.inputs[0])  # RGB→先頭チャンネルで足りる
    edge = wsc.outputs[0]
    # 隙間の汚れ：AO(outside)
    aoo = nt.nodes.new('ShaderNodeAmbientOcclusion'); aoo.inside = False; aoo.inputs['Distance'].default_value = 5.0
    dirtc = nt.nodes.new('ShaderNodeMath'); dirtc.operation = 'POWER'; dirtc.inputs[1].default_value = 1.6; L.new(aoo.outputs['AO'], dirtc.inputs[0])
    dmul = nt.nodes.new('ShaderNodeMath'); dmul.operation = 'MULTIPLY_ADD'; dmul.inputs[1].default_value = .75; dmul.inputs[2].default_value = .25; L.new(dirtc.outputs[0], dmul.inputs[0])
    albD = nt.nodes.new('ShaderNodeMix'); albD.data_type = 'RGBA'; albD.blend_type = 'MULTIPLY'; albD.inputs[0].default_value = 1.0; L.new(a.outputs['Color'], albD.inputs[6]); 
    gry = nt.nodes.new('ShaderNodeCombineColor'); [L.new(dmul.outputs[0], gry.inputs[i]) for i in range(3)]; L.new(gry.outputs['Color'], albD.inputs[7])
    wc = nt.nodes.new('ShaderNodeMix'); wc.data_type = 'RGBA'; L.new(edge, wc.inputs[0]); L.new(albD.outputs[2], wc.inputs[6])
    wcol = nt.nodes.new('ShaderNodeMix'); wcol.data_type = 'RGBA'; wcol.blend_type = 'MULTIPLY'; wcol.inputs[0].default_value = 1.0; wcol.inputs[6].default_value = (.5, .5, .52, 1); L.new(nz.outputs['Color'], wcol.inputs[7])
    L.new(wcol.outputs[2], wc.inputs[7])
    rgh = nt.nodes.new('ShaderNodeMix'); rgh.data_type = 'FLOAT'; L.new(edge, rgh.inputs[0]); rgh.inputs[3].default_value = .32
    rd = nt.nodes.new('ShaderNodeMath'); rd.operation = 'MULTIPLY_ADD'; rd.inputs[1].default_value = -.35; L.new(dmul.outputs[0], rd.inputs[0]); L.new(sp.outputs['Green'], rd.inputs[2])
    rsum = nt.nodes.new('ShaderNodeMath'); rsum.operation = 'ADD'; L.new(rd.outputs[0], rsum.inputs[0]); rsum.inputs[1].default_value = .35   # 汚れが濃いほど粗く
    L.new(rsum.outputs[0], rgh.inputs[2])
    mtl = nt.nodes.new('ShaderNodeMix'); mtl.data_type = 'FLOAT'; L.new(edge, mtl.inputs[0]); L.new(sp.outputs['Blue'], mtl.inputs[2]); mtl.inputs[3].default_value = 1.0
    L.new(wc.outputs[2], pb.inputs['Base Color']); L.new(rgh.outputs[0], pb.inputs['Roughness']); L.new(mtl.outputs[0], pb.inputs['Metallic'])
    BK[nm] = dict(col=wc.outputs[2], rough=rgh.outputs[0], metal=mtl.outputs[0], nt=nt, pb=pb, out=out)
import random
for ob in sc.objects:
    if ob.type != 'MESH': continue
    me = ob.data; uv = me.uv_layers.new(name='UVMap'); W = ob.matrix_world; rr = random.Random(ob.name); off = (rr.random(), rr.random())
    for poly in me.polygons:
        nw = (W.to_3x3() @ poly.normal); ax = max(range(3), key=lambda i: abs(nw[i]))
        for li in poly.loop_indices:
            p = W @ me.vertices[me.loops[li].vertex_index].co
            u, v = ((p.y, p.z) if ax == 0 else (p.x, p.z) if ax == 1 else (p.x, p.y))
            uv.data[li].uv = (u / TILE + off[0], v / TILE + off[1])
if BAKE:
    # 1) モディファイア適用＋丸み装甲の滑らかなシェーディング（鋭い辺は残す）
    dg = bpy.context.evaluated_depsgraph_get(); meshes = [o for o in sc.objects if o.type == 'MESH']
    for ob in meshes:
        if ob.modifiers:
            nm_ = bpy.data.meshes.new_from_object(ob.evaluated_get(dg)); ob.modifiers.clear(); ob.data = nm_
        bm = bmesh.new(); bm.from_mesh(ob.data)
        for e in bm.edges:
            e.smooth = not (len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(32))
        for f in bm.faces: f.smooth = True
        bm.to_mesh(ob.data); bm.free()
    bake_objs = [o for o in meshes if o.data.materials[0].name != 'glow']
    # 2) 共通アトラスUV（UVBake）：スマートUV→パック
    for o in bake_objs: o.data.uv_layers.new(name='UVBake')
    bpy.ops.object.select_all(action='DESELECT')
    for o in bake_objs: o.select_set(True)
    bpy.context.view_layer.objects.active = bake_objs[0]
    for o in bake_objs: o.data.uv_layers.active = o.data.uv_layers['UVBake']
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.0015)
    bpy.ops.uv.pack_islands(margin=0.0015, rotate=True)
    bpy.ops.object.mode_set(mode='OBJECT')
    # 3) ベイク（EMITで色・ORM、NORMALで法線）
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = int(os.environ.get('BSAMPLES', 24)); sc.cycles.use_denoising = False
    imgs = {}
    for k, cs in (('albedo', 'sRGB'), ('orm', 'Non-Color'), ('normal', 'Non-Color')):
        im = bpy.data.images.new(f'atlas_{k}', ATLAS, ATLAS, alpha=False); im.colorspace_settings.name = cs; imgs[k] = im
    def prep(img):
        for nm, d in BK.items():
            nt = d['nt']; t = nt.nodes.get('bake_t') or nt.nodes.new('ShaderNodeTexImage'); t.name = 'bake_t'; t.image = img; nt.nodes.active = t
    def emit_through(kind):
        for nm, d in BK.items():
            nt = d['nt']; em = nt.nodes.get('bake_em') or nt.nodes.new('ShaderNodeEmission'); em.name = 'bake_em'
            if kind == 'albedo': nt.links.new(d['col'], em.inputs['Color'])
            else:
                cb = nt.nodes.get('bake_cb') or nt.nodes.new('ShaderNodeCombineColor'); cb.name = 'bake_cb'; cb.inputs['Red'].default_value = 1.0
                nt.links.new(d['rough'], cb.inputs['Green']); nt.links.new(d['metal'], cb.inputs['Blue']); nt.links.new(cb.outputs['Color'], em.inputs['Color'])
            nt.links.new(em.outputs['Emission'], d['out'].inputs['Surface'])
    for kind, typ in (('albedo', 'EMIT'), ('orm', 'EMIT'), ('normal', 'NORMAL')):
        prep(imgs[kind])
        if typ == 'EMIT': emit_through(kind)
        else:
            for nm, d in BK.items(): d['nt'].links.new(d['pb'].outputs['BSDF'], d['out'].inputs['Surface'])
        bpy.ops.object.bake(type=typ, margin=8, margin_type='EXTEND', use_clear=True, normal_space='TANGENT'); print('BAKED', kind)
    for k, im in imgs.items(): im.pack()
    # 4) 全パーツ共通のアトラス素材に置換（光る部品は別のまま）
    am = bpy.data.materials.new('atlas'); am.use_nodes = True; nt = am.node_tree; L = nt.links; pb = nt.nodes['Principled BSDF']
    uvn = nt.nodes.new('ShaderNodeUVMap'); uvn.uv_map = 'UVBake'
    def tx(k, cs):
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = imgs[k]; L.new(uvn.outputs['UV'], t.inputs['Vector']); return t
    ta, to, tn = tx('albedo', 'sRGB'), tx('orm', 'Non-Color'), tx('normal', 'Non-Color')
    sp = nt.nodes.new('ShaderNodeSeparateColor'); L.new(to.outputs['Color'], sp.inputs['Color']); nmn = nt.nodes.new('ShaderNodeNormalMap'); nmn.uv_map = 'UVBake'
    L.new(ta.outputs['Color'], pb.inputs['Base Color']); L.new(sp.outputs['Green'], pb.inputs['Roughness']); L.new(sp.outputs['Blue'], pb.inputs['Metallic'])
    L.new(tn.outputs['Color'], nmn.inputs['Color']); L.new(nmn.outputs['Normal'], pb.inputs['Normal'])
    for o in bake_objs:
        o.data.materials.clear(); o.data.materials.append(am); o.data.uv_layers.remove(o.data.uv_layers['UVMap'])
    glow_objs = [o for o in meshes if o not in bake_objs]
    sc.cycles.samples = int(os.environ.get('SAMPLES', 40)); sc.cycles.use_denoising = True
# ---- 姿勢：参照の側面は「膝が前・足が後ろ」のくの字。すねを後方へ傾け、足は垂直に戻す ----
SHIN_TILT = math.radians(-9.6); bpy.context.view_layer.update(); print('BEFORE', [tuple(round(v,1) for v in bpy.data.objects[n].matrix_world.translation) for n in ('shin_main','Pivot_Ankle','foot_core','Pivot_Knee')]); knee.rotation_euler[1] = SHIN_TILT; ank.rotation_euler[1] = -SHIN_TILT; bpy.context.view_layer.update(); print('AFTER', [tuple(round(v,1) for v in bpy.data.objects[n].matrix_world.translation) for n in ('shin_main','Pivot_Ankle','foot_core','Pivot_Knee')])
# ---- 集計 ----
dg = bpy.context.evaluated_depsgraph_get(); tris = 0; nobj = 0
for o in sc.objects:
    if o.type == 'MESH':
        e = o.evaluated_get(dg); me = e.to_mesh(); tris += sum(len(p.vertices) - 2 for p in me.polygons); e.to_mesh_clear(); nobj += 1
print('TRIS', tris, 'MESH_OBJECTS', nobj)
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, 'garm_leg2.glb'), export_format='GLB', export_apply=True, export_image_format='JPEG', export_jpeg_quality=92)
if DO_RENDER:
    cam = bpy.data.cameras.new('c'); cam.type = 'ORTHO'; cam.ortho_scale = 128; co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; bg = w.node_tree.nodes['Background']; bg.inputs[0].default_value = (.30, .31, .33, 1); bg.inputs[1].default_value = 1.0
    for (x, y, z, e) in ((0, -300, 140, 90000), (-250, 150, 160, 12000), (250, 150, 60, 30000)):
        l = bpy.data.lights.new('l', 'AREA'); l.energy = e; l.size = 250; lo = bpy.data.objects.new('l', l); sc.collection.objects.link(lo); lo.location = (x, y, z)
        d = Vector((0, 0, 60)) - lo.location; lo.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = int(os.environ.get('SAMPLES', 40)); sc.cycles.use_denoising = True
    sc.view_settings.view_transform = 'Standard'; sc.render.resolution_x = 780; sc.render.resolution_y = 1500
    views = {'front': (-400, 0, 60, 90, 0, -90), 'right': (0, 400, 60, 90, 0, 180), 'back': (400, 0, 60, 90, 0, 90), 'left': (0, -400, 60, 90, 0, 0)}
    for name, (x, y, z, rx, ry, rz) in views.items():
        if name not in os.environ.get('VIEWS', 'front,right,back,left').split(','): continue
        co.location = (x, y, z); co.rotation_euler = (math.radians(rx), math.radians(ry), math.radians(rz)); sc.render.filepath = os.path.join(OUT, f'leg_{name}.png'); bpy.ops.render.render(write_still=True)
