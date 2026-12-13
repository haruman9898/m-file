"""ガルムの脚1本をBlenderで組む試作（17部位）。実行: bpyenv/bin/python garm_leg.py -- <new|old> <view 0-2> <out.png>
曲がる面はX-Z（前=+X）、関節円盤の軸はY。"""
import bpy, bmesh, sys, math, os, random
from mathutils import Vector, Matrix
A = sys.argv[sys.argv.index('--')+1:]; WHICH, VIEW, OUT = A[0], int(A[1]), A[2]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
L1, L2, PHI1, PHI2 = 26.0, 34.0, 0.38, 0.2
K = Vector((math.sin(PHI1)*L1, 0, -math.cos(PHI1)*L1)); AK = K + Vector((-math.sin(PHI2)*L2, 0, -math.cos(PHI2)*L2))

# ---------------- マテリアル ----------------
def new_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); return m, nt
def N(nt, t, **kw):
    n = nt.nodes.new(t)
    for k, v in kw.items(): setattr(n, k, v)
    return n
def metal_mat(name, base, rough=0.55, metal=0.8, wear=True, grime=True, hazard=False, bump=0.5):
    m, nt = new_mat(name); o = N(nt, 'ShaderNodeOutputMaterial'); p = N(nt, 'ShaderNodeBsdfPrincipled')
    tc = N(nt, 'ShaderNodeTexCoord'); mp = N(nt, 'ShaderNodeMapping'); nt.links.new(tc.outputs['Object'], mp.inputs[0]); mp.inputs['Scale'].default_value = (0.25, 0.25, 0.25)
    nz = N(nt, 'ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 3.0; nz.inputs['Detail'].default_value = 10; nz.inputs['Roughness'].default_value = 0.6; nt.links.new(mp.outputs[0], nz.inputs['Vector'])
    cr = N(nt, 'ShaderNodeValToRGB'); nt.links.new(nz.outputs['Fac'], cr.inputs[0]); cr.color_ramp.elements[0].position = 0.35; cr.color_ramp.elements[1].position = 0.7
    cr.color_ramp.elements[0].color = (base[0]*0.55, base[1]*0.55, base[2]*0.55, 1); cr.color_ramp.elements[1].color = (base[0]*1.25, base[1]*1.25, base[2]*1.25, 1)
    col = cr.outputs['Color']
    if hazard:   # 黄黒の斜めストライプ
        mp2 = N(nt, 'ShaderNodeMapping'); nt.links.new(tc.outputs['Object'], mp2.inputs[0]); mp2.inputs['Scale'].default_value = (0.9, 0.9, 0.9)
        w = N(nt, 'ShaderNodeTexWave', wave_type='BANDS', bands_direction='DIAGONAL'); w.inputs['Scale'].default_value = 1.6; w.inputs['Distortion'].default_value = 0.3; nt.links.new(mp2.outputs[0], w.inputs['Vector'])
        st = N(nt, 'ShaderNodeMath', operation='GREATER_THAN'); st.inputs[1].default_value = 0.5; nt.links.new(w.outputs['Fac'], st.inputs[0])
        mx = N(nt, 'ShaderNodeMixRGB'); nt.links.new(st.outputs[0], mx.inputs['Fac']); mx.inputs['Color1'].default_value = (0.02, 0.02, 0.025, 1); mx.inputs['Color2'].default_value = (0.42, 0.31, 0.06, 1)
        mx2 = N(nt, 'ShaderNodeMixRGB', blend_type='MULTIPLY'); mx2.inputs['Fac'].default_value = 1.0; nt.links.new(mx.outputs[0], mx2.inputs['Color1']); nt.links.new(cr.outputs['Color'], mx2.inputs['Color2']); col = mx2.outputs[0]
    if grime:    # 上から垂れる汚れ
        mp3 = N(nt, 'ShaderNodeMapping'); nt.links.new(tc.outputs['Object'], mp3.inputs[0]); mp3.inputs['Scale'].default_value = (1.2, 1.2, 0.12)
        n3 = N(nt, 'ShaderNodeTexNoise'); n3.inputs['Scale'].default_value = 2.0; n3.inputs['Detail'].default_value = 6; nt.links.new(mp3.outputs[0], n3.inputs['Vector'])
        r3 = N(nt, 'ShaderNodeValToRGB'); nt.links.new(n3.outputs['Fac'], r3.inputs[0]); r3.color_ramp.elements[0].position = 0.5; r3.color_ramp.elements[1].position = 0.75
        g = N(nt, 'ShaderNodeMixRGB', blend_type='MULTIPLY'); g.inputs['Fac'].default_value = 0.8; nt.links.new(col, g.inputs['Color1'])
        inv = N(nt, 'ShaderNodeMath', operation='SUBTRACT'); inv.inputs[0].default_value = 1.0; nt.links.new(r3.outputs['Color'], inv.inputs[1])
        mm = N(nt, 'ShaderNodeMath', operation='MULTIPLY_ADD'); mm.inputs[1].default_value = 0.45; mm.inputs[2].default_value = 0.55; nt.links.new(inv.outputs[0], mm.inputs[0])
        cc = N(nt, 'ShaderNodeCombineColor'); [nt.links.new(mm.outputs[0], cc.inputs[i]) for i in range(3)]; nt.links.new(cc.outputs[0], g.inputs['Color2']); col = g.outputs[0]
    # 出っ張りの擦れ（Bevelノードで角を検出）
    if wear:
        bv = N(nt, 'ShaderNodeBevel'); bv.inputs['Radius'].default_value = 0.22; bv.samples = 6
        geo = N(nt, 'ShaderNodeNewGeometry'); dt = N(nt, 'ShaderNodeVectorMath', operation='DOT_PRODUCT'); nt.links.new(bv.outputs[0], dt.inputs[0]); nt.links.new(geo.outputs['Normal'], dt.inputs[1])
        e = N(nt, 'ShaderNodeMapRange'); e.inputs['From Min'].default_value = 0.985; e.inputs['From Max'].default_value = 0.93; e.inputs['To Min'].default_value = 0.0; e.inputs['To Max'].default_value = 1.0; nt.links.new(dt.outputs['Value'], e.inputs['Value'])
        wn = N(nt, 'ShaderNodeTexNoise'); wn.inputs['Scale'].default_value = 9; wn.inputs['Detail'].default_value = 8; nt.links.new(mp.outputs[0], wn.inputs['Vector'])
        wm = N(nt, 'ShaderNodeMath', operation='MULTIPLY'); nt.links.new(e.outputs[0], wm.inputs[0]); nt.links.new(wn.outputs['Fac'], wm.inputs[1])
        ws = N(nt, 'ShaderNodeMath', operation='SMOOTH_MIN' if False else 'GREATER_THAN'); ws.inputs[1].default_value = 0.18; nt.links.new(wm.outputs[0], ws.inputs[0])
        edge = N(nt, 'ShaderNodeMixRGB'); nt.links.new(ws.outputs[0], edge.inputs['Fac']); nt.links.new(col, edge.inputs['Color1']); edge.inputs['Color2'].default_value = (0.55, 0.55, 0.56, 1); col = edge.outputs[0]
        rr = N(nt, 'ShaderNodeMath', operation='MULTIPLY_ADD'); nt.links.new(ws.outputs[0], rr.inputs[0]); rr.inputs[1].default_value = -0.25; rr.inputs[2].default_value = rough; nt.links.new(rr.outputs[0], p.inputs['Roughness'])
    else: p.inputs['Roughness'].default_value = rough
    nt.links.new(col, p.inputs['Base Color']); p.inputs['Metallic'].default_value = metal
    bp = N(nt, 'ShaderNodeBump'); bp.inputs['Strength'].default_value = bump; bp.inputs['Distance'].default_value = 0.05; nt.links.new(nz.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs[0], p.inputs['Normal'])
    nt.links.new(p.outputs[0], o.inputs[0]); return m
M = {}
def init_mats():
    M['armor'] = metal_mat('armor', (0.12, 0.13, 0.14), 0.6, 0.55)
    M['dark'] = metal_mat('dark', (0.05, 0.055, 0.06), 0.5, 0.75)
    M['hazard'] = metal_mat('hazard', (0.5, 0.5, 0.5), 0.62, 0.45, hazard=True)
    m, nt = new_mat('steel'); o = N(nt, 'ShaderNodeOutputMaterial'); p = N(nt, 'ShaderNodeBsdfPrincipled'); p.inputs['Base Color'].default_value = (0.55, 0.56, 0.58, 1); p.inputs['Metallic'].default_value = 1.0; p.inputs['Roughness'].default_value = 0.32; nt.links.new(p.outputs[0], o.inputs[0]); M['steel'] = m
    m, nt = new_mat('rubber'); o = N(nt, 'ShaderNodeOutputMaterial'); p = N(nt, 'ShaderNodeBsdfPrincipled'); p.inputs['Base Color'].default_value = (0.012, 0.012, 0.014, 1); p.inputs['Roughness'].default_value = 0.75; nt.links.new(p.outputs[0], o.inputs[0]); M['rubber'] = m
    m, nt = new_mat('glow'); o = N(nt, 'ShaderNodeOutputMaterial'); p = N(nt, 'ShaderNodeBsdfPrincipled'); p.inputs['Base Color'].default_value = (0.1, 0.04, 0.01, 1); p.inputs['Emission Color'].default_value = (1.0, 0.45, 0.1, 1); p.inputs['Emission Strength'].default_value = 8; nt.links.new(p.outputs[0], o.inputs[0]); M['glow'] = m

# ---------------- 形の部品 ----------------
col = bpy.data.collections.new('leg'); sc.collection.children.link(col)
PARTS = {}
def finish(o, part, mat, bevel=0.0, seg=3, flat=False):
    o.name = part; o.data.materials.append(M[mat]); o.data.name = part + '_m'
    for p in o.data.polygons: p.use_smooth = not flat
    if bevel > 0:
        b = o.modifiers.new('bevel', 'BEVEL'); b.width = bevel; b.segments = seg; b.limit_method = 'ANGLE'; b.angle_limit = math.radians(35); b.harden_normals = True
        wn = o.modifiers.new('wn', 'WEIGHTED_NORMAL'); wn.keep_sharp = True
    PARTS.setdefault(part, []).append(o); return o
def link(o):
    for c in list(o.users_collection): c.objects.unlink(o)
    col.objects.link(o)
def mesh_from_bm(bm, name='m'):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new(name, me); col.objects.link(o); return o
def box(part, mat, size, loc, roty=0.0, bevel=0.5, taper=None, panels=0.0, off=(0, 0, 0)):
    """size=(x,y,z)。taper=(下端のx倍率,下端のy倍率)。panels>0なら、広い面(±Y)を凹ませる。"""
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size[0]; v.co.y *= size[1]; v.co.z *= size[2]
        if taper and v.co.z < 0: v.co.x *= taper[0]; v.co.y *= taper[1]
    if panels > 0:
        fs = [f for f in bm.faces if abs(f.normal.y) > 0.9]
        r = bmesh.ops.inset_individual(bm, faces=fs, thickness=panels, depth=-panels * 0.5, use_even_offset=True)
    o = mesh_from_bm(bm, part); o.location = loc; o.rotation_euler.y = roty; return finish(o, part, mat, bevel)
def cyl_y(part, mat, r, length, loc, roty=0.0, seg=36, bevel=0.0, flat=False):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=length)
    bmesh.ops.rotate(bm, verts=bm.verts, matrix=Matrix.Rotation(math.pi/2, 3, 'X')); o = mesh_from_bm(bm, part); o.location = loc; o.rotation_euler.y = roty; return finish(o, part, mat, bevel, 2, flat)
def cyl_axis(part, mat, r, length, loc, rotate_to_z=True, seg=20, bevel=0.0):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=length); o = mesh_from_bm(bm, part); o.location = loc; return finish(o, part, mat, bevel, 2)
def pos(x, z): return Vector((x, 0, z))
def seg_to_world(start, theta, u, v):   # 部材ローカル(u:横x', v:下向き距離)→ワールド(X,Z)
    return Vector((start.x + math.cos(theta)*u + math.sin(theta)*v, 0, start.z + math.sin(theta)*(-u) - math.cos(theta)*v))
def disc(part, c, r, L, wheel=True):
    cyl_y(part, 'dark', r, L, c, bevel=0.45)
    cyl_y(part, 'armor', r*0.93, L + 0.9, c, bevel=0.3)
    cyl_y(part, 'dark', r*0.72, L + 1.6, c, bevel=0.25)
    cyl_y(part, 'steel', r*0.28, L + 2.6, c, bevel=0.15, seg=24)
    for sy in (1, -1):
        for i in range(10):
            a = i/10*2*math.pi; cyl_y(part, 'steel', 0.32, 0.8, c + Vector((math.cos(a)*r*0.84, sy*(L/2 + 0.45), math.sin(a)*r*0.84)), seg=8, flat=True)
        for i in range(6):
            a = i/6*2*math.pi; box(part, 'armor', (r*0.4, 0.6, 0.55), c + Vector((math.cos(a)*r*0.52, sy*(L/2 + 0.9), math.sin(a)*r*0.52)), roty=-a, bevel=0.1, seg=1) if False else box(part, 'armor', (r*0.4, 0.6, 0.55), c + Vector((math.cos(a)*r*0.52, sy*(L/2 + 0.9), math.sin(a)*r*0.52)), roty=-a, bevel=0.1)
def bolts(part, M0, th, w, h, y, n=2):
    for i in range(n):
        t = 0 if n == 1 else i/(n-1) - 0.5
        for sv in (1, -1):
            c = seg_to_world(M0, th, t*(w-1.6), h*0.5 + sv*(h/2 - 0.7)); cyl_y(part, 'steel', 0.3, 0.5, Vector((c.x, y, c.z)), seg=8, flat=True)
def limb(start, th, L, wTop, wBot, depth, hazard_i, names, seed):
    rnd = random.Random(seed); nP = 3; gap = 0.7; segH = (L - gap*(nP-1))/nP; roty = -th
    pA, pS, pF, pH = names
    for i in range(nP):
        v0 = i*(segH + gap); t = (i + 0.5)/nP; w = wTop + (wBot - wTop)*t
        c = seg_to_world(start, th, 0.25*(i % 2) - 0.12, v0 + segH/2)
        box(pA, 'armor', (w, depth, segH), c, roty, bevel=0.7, taper=(0.9, 0.96), panels=0.9)
        for sy in (1, -1):
            ch = seg_to_world(start, th, 0, v0 + segH/2)
            box(pA, 'hazard' if i == hazard_i else 'dark', (w*0.5, 0.45, segH*0.62), Vector((ch.x, sy*(depth/2 + 0.05), ch.z)), roty, bevel=0.12)
            for k in range(3):
                cc = seg_to_world(start, th, (rnd.random()-0.5)*w*0.6, v0 + segH*(0.25 + 0.5*rnd.random())); box(pA, 'dark', (0.8 + rnd.random()*1.8, 0.5, 0.8 + rnd.random()*2.0), Vector((cc.x, sy*(depth/2 + 0.2), cc.z)), roty, bevel=0.1)
            if i != hazard_i:
                for k in range(4):
                    cc = seg_to_world(start, th, w*0.12, v0 + segH*(0.3 + 0.12*k)); box(pA, 'rubber', (w*0.32, 0.4, 0.22), Vector((cc.x, sy*(depth/2 + 0.1), cc.z)), roty, bevel=0.05)
        bolts(pA, start, th, w, v0 + segH*0 , 0, 0) if False else None
        for sy in (1, -1):
            for sv in (0.12, 0.88):
                for su in (-0.38, 0.38):
                    cc = seg_to_world(start, th, su*w, v0 + segH*sv); cyl_y(pA, 'steel', 0.3, 0.5, Vector((cc.x, sy*(depth/2 + 0.2), cc.z)), seg=8, flat=True)
    for sy in (1, -1):   # 側板
        c = seg_to_world(start, th, 0, L*0.5); box(pS, 'armor', (wTop*0.74, 1.2, L*0.76), Vector((c.x, sy*(depth/2 + 0.9), c.z)), roty, bevel=0.4, panels=0.0)
        box(pS, 'dark', (wTop*0.46, 0.7, L*0.5), Vector((c.x, sy*(depth/2 + 1.65), c.z)), roty, bevel=0.2)
    c = seg_to_world(start, th, -wTop*0.52, L*0.5); box(pF, 'dark', (wTop*0.5, depth*0.62, L), c, roty, bevel=0.4)
    for i in range(5):
        c = seg_to_world(start, th, -wTop*0.62, L*(0.12 + i*0.19)); box(pF, 'armor', (wTop*0.55, depth*0.72, 0.8), c, roty, bevel=0.2)
    for sy in (1,):    # 油圧シリンダー
        hu = -wTop*0.45
        c1 = seg_to_world(start, th, hu, L*0.3); cyl_axis(pH, 'dark', 1.25, L*0.46, Vector((c1.x, depth/2 + 2.4, c1.z)), bevel=0.2).rotation_euler.y = roty
        c2 = seg_to_world(start, th, hu, L*0.68); cyl_axis(pH, 'steel', 0.6, L*0.46, Vector((c2.x, depth/2 + 2.4, c2.z))).rotation_euler.y = roty
        for vv in (0.06, 0.94):
            c3 = seg_to_world(start, th, hu, L*vv); box(pH, 'dark', (2.2, 2.6, 1.8), Vector((c3.x, depth/2 + 2.4, c3.z)), roty, bevel=0.3)
        c4 = seg_to_world(start, th, hu + 1.5, L*0.4); box(pH, 'glow', (0.45, 0.45, 3.0), Vector((c4.x, depth/2 + 2.4, c4.z)), roty, bevel=0.08)
    # 軸が長手方向(Z)に揃うよう、油圧シリンダーのCylinder(Z軸)は上でroty回転済み
def cable(part, pts, r):
    cu = bpy.data.curves.new(part, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = r; cu.bevel_resolution = 3; sp = cu.splines.new('NURBS'); sp.points.add(len(pts)-1)
    for p, v in zip(sp.points, pts): p.co = (v[0], v[1], v[2], 1)
    sp.order_u = 3; sp.use_endpoint_u = True; o = bpy.data.objects.new(part, cu); col.objects.link(o); cu.materials.append(M['rubber']); PARTS.setdefault(part, []).append(o)

def build_new():
    init_mats()
    # ① 股関節ハウジング ② 股関節ディスク
    box('①股関節ハウジング', 'armor', (14, 14.5, 7.5), pos(-1.0, 4.2), bevel=1.3, panels=1.0)
    box('①股関節ハウジング', 'dark', (10, 12.5, 3.6), pos(-1.0, 8.9), bevel=0.8)
    box('①股関節ハウジング', 'dark', (10, 11, 2.4), pos(-1.0, -1.0), bevel=0.6)
    disc('②股関節ディスク', pos(0, 0), 7.6, 12.5)
    limb(Vector((0, 0, 0)), PHI1, L1, 11, 9.5, 11, 1, ['③上脚 外装甲板', '④上脚 側面板', '⑤上脚 内フレーム', '⑥上脚 油圧シリンダー'], 3)
    disc('⑦膝ディスク', pos(K.x, K.z), 6.0, 12)
    # ⑧ 膝カバー（前面の曲面シェル）
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=False, segments=24, radius1=7.3, radius2=7.3, depth=10.4); bmesh.ops.rotate(bm, verts=bm.verts, matrix=Matrix.Rotation(math.pi/2, 3, 'X'))
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().x < 1.5], context='FACES'); o = mesh_from_bm(bm, '⑧膝カバー'); o.location = pos(K.x, K.z)
    s = o.modifiers.new('sol', 'SOLIDIFY'); s.thickness = 1.0; finish(o, '⑧膝カバー', 'armor', 0.3)
    box('⑧膝カバー', 'dark', (2.4, 9.6, 7), pos(K.x + 6.9, K.z - 2.5), -0.3 * 0, bevel=0.4)
    limb(K, -PHI2, L2, 9.6, 7.6, 10, 0, ['⑨下脚 外装甲板', '⑩下脚 側面板', '⑪下脚 内フレーム', '⑫下脚 油圧シリンダー'], 7)
    disc('⑬足首ディスク', pos(AK.x, AK.z), 3.1, 8.5)
    box('⑭足本体', 'dark', (11, 9.8, 4.6), pos(AK.x + 0.8, AK.z - 4.4), bevel=0.9, taper=(1.0, 1.0), panels=0.6)
    box('⑭足本体', 'armor', (8, 8, 2.2), pos(AK.x + 0.4, AK.z - 2.2), bevel=0.5)
    for y in (-3.4, 0, 3.4):
        bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=4, radius1=1.7, radius2=0.0, depth=9); bmesh.ops.rotate(bm, verts=bm.verts, matrix=Matrix.Rotation(math.pi/2, 3, 'Y'))
        o = mesh_from_bm(bm, '⑮爪・スパイク'); o.location = (AK.x + 10.0, y, AK.z - 6.4); o.rotation_euler.y = 0.35; finish(o, '⑮爪・スパイク', 'steel', 0.0)
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=4, radius1=1.8, radius2=0.0, depth=7); bmesh.ops.rotate(bm, verts=bm.verts, matrix=Matrix.Rotation(-math.pi/2, 3, 'Y')); o = mesh_from_bm(bm, '⑮爪・スパイク'); o.location = (AK.x - 7.4, 0, AK.z - 6.2); o.rotation_euler.y = -0.4; finish(o, '⑮爪・スパイク', 'steel', 0.0)
    for (y, big) in ((5.8, 0.5), (-5.8, 0.5), (6.6, 0.35)):
        cable('⑯配管・ケーブル', [(-4, y, 3), (-1, y*1.1, -6), (K.x - 5.5, y*1.18, K.z + 6), (K.x - 7.5, y*1.15, K.z - 1), (K.x - 7.2, y*1.1, K.z - 9), (AK.x - 5, y*1.05, AK.z + 6)], big)
    box('⑰ボルト・リブ', 'dark', (10.5, 11.2, 1.2), seg_to_world(Vector((0, 0, 0)), PHI1, 0, L1*0.5), -PHI1, bevel=0.3)
    box('⑰ボルト・リブ', 'dark', (9.6, 10.4, 1.2), seg_to_world(K, -PHI2, 0, L2*0.5), PHI2, bevel=0.3)

def build_old():
    bpy.ops.object.empty_add(); root = bpy.context.object; root.name = 'old'
    for n, sc_, m0 in (('upper-leg', 35.0, 0), ('lower-leg', 38.0, 1)):
        before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f'../../game/models/garm-{n}.glb'); new = [o for o in bpy.data.objects if o not in before]
        for o in new:
            if o.type == 'MESH': pass
        meshes = [o for o in new if o.type == 'MESH']; empt = [o for o in new if o.type != 'MESH']
        THIGH = 0.68*35; SHIN = 0.84*38
        for o in meshes:
            o.parent = None; o.matrix_world = Matrix.Identity(4)
            for c in list(o.users_collection): c.objects.unlink(o)
            col.objects.link(o)
            o.scale = (sc_, sc_, sc_); o.rotation_euler = (0, 0, math.pi/2)
            if m0 == 0:
                o.location = Vector((0, 0, -0.34*35)); th = -PHI1
                o.rotation_mode = 'XYZ'; hold = o
                mat = Matrix.Rotation(th, 4, 'Y') @ Matrix.Translation(Vector((0, 0, -0.34*35))) @ Matrix.Rotation(math.pi/2, 4, 'Z') @ Matrix.Scale(35.0, 4)
            else:
                mat = Matrix.Rotation(-PHI1, 4, 'Y') @ Matrix.Translation(Vector((0, 0, -THIGH))) @ Matrix.Rotation(PHI1 + PHI2, 4, 'Y') @ Matrix.Translation(Vector((0, 0, -0.34*38))) @ Matrix.Rotation(math.pi/2, 4, 'Z') @ Matrix.Scale(38.0, 4)
            o.matrix_world = mat
        for e in empt:
            try: bpy.data.objects.remove(e)
            except Exception: pass

# ---------------- シーン ----------------
(build_new if WHICH == 'new' else build_old)()
for o in bpy.data.objects:
    if o.type == 'MESH' and o.name not in ('ground',):
        o.visible_shadow = True
bpy.ops.mesh.primitive_plane_add(size=500, location=(0, 0, AK.z - 8.8)); g = bpy.context.object; g.name = 'ground'
gm, gnt = new_mat('ground'); go = N(gnt, 'ShaderNodeOutputMaterial'); gp = N(gnt, 'ShaderNodeBsdfPrincipled'); gp.inputs['Base Color'].default_value = (0.22, 0.14, 0.08, 1); gp.inputs['Roughness'].default_value = 1; gnt.links.new(gp.outputs[0], go.inputs[0]); g.data.materials.append(gm)
w = bpy.data.worlds.new('w'); w.use_nodes = True; sc.world = w; wn = w.node_tree; wn.nodes.clear(); tcn = N(wn, 'ShaderNodeTexCoord'); gr = N(wn, 'ShaderNodeTexGradient', gradient_type='LINEAR'); mpw = N(wn, 'ShaderNodeMapping'); mpw.inputs['Rotation'].default_value = (math.radians(90), 0, 0); mpw.inputs['Scale'].default_value = (0.3, 0.3, 0.3); mpw.inputs['Location'].default_value = (0, 0, 0.2)
wn.links.new(tcn.outputs['Generated'], mpw.inputs[0]); wn.links.new(mpw.outputs[0], gr.inputs[0]); rr = N(wn, 'ShaderNodeValToRGB'); wn.links.new(gr.outputs[0], rr.inputs[0])
rr.color_ramp.elements[0].position = 0.35; rr.color_ramp.elements[0].color = (0.55, 0.32, 0.16, 1); rr.color_ramp.elements[1].position = 0.75; rr.color_ramp.elements[1].color = (0.10, 0.13, 0.19, 1)
bg = N(wn, 'ShaderNodeBackground'); wo = N(wn, 'ShaderNodeOutputWorld'); wn.links.new(rr.outputs[0], bg.inputs[0]); bg.inputs['Strength'].default_value = 0.6; wn.links.new(bg.outputs[0], wo.inputs[0])
sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 2.2; sun.color = (1.0, 0.7, 0.45); sun.angle = math.radians(2.5); so = bpy.data.objects.new('sun', sun); sc.collection.objects.link(so); so.rotation_euler = (math.radians(70), 0, math.radians(35))
fl = bpy.data.lights.new('fill', 'AREA'); fl.energy = 4000; fl.size = 80; fl.color = (0.5, 0.62, 0.85); fo = bpy.data.objects.new('fill', fl); sc.collection.objects.link(fo); fo.location = (-90, 70, -10); fo.rotation_euler = (math.radians(90), 0, math.radians(-50))
cam = bpy.data.cameras.new('c'); cam.lens = 70; co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
CAMS = [((150, -230, -20), (3, 0, -29)), ((0, -270, -28), (3, 0, -29)), ((70, -105, 2), (4, 0, -4))]
cp, ct = CAMS[VIEW]; co.location = cp; d = Vector(ct) - Vector(cp); co.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
if VIEW == 2: cam.lens = 85
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = int(os.environ.get('SAMPLES', 48)); sc.cycles.use_denoising = True
sc.render.resolution_x = 720; sc.render.resolution_y = 960; sc.view_settings.view_transform = 'Filmic' if 'Filmic' in [x.identifier for x in sc.view_settings.bl_rna.properties['view_transform'].enum_items] else 'AgX'
sc.render.filepath = OUT; bpy.ops.render.render(write_still=True)
# 集計
dg = bpy.context.evaluated_depsgraph_get(); tri = {}
for p, objs in PARTS.items():
    t = 0
    for o in objs:
        if o.type == 'MESH': e = o.evaluated_get(dg); me = e.to_mesh(); me.calc_loop_triangles(); t += len(me.loop_triangles); e.to_mesh_clear()
    tri[p] = t
print('TRIS', sum(tri.values()), 'parts', len(PARTS)); [print(' ', k, v) for k, v in tri.items()]
