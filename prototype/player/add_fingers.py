"""右手(hand_R)に人差し指(3節)を追加し、骨 mixamorig:RightHandIndex1/2/3 に剛体ウェイトで割り当てる。
TRELLISの手は指が融合した塊なので、塊の前縁に独立した六角柱の指節を足す(機械的な指)。
実行: bpyenv/bin/python add_fingers.py -- <in.blend> <out.blend>"""
import bpy, bmesh, sys, math, os
from mathutils import Vector, Matrix
A = sys.argv[sys.argv.index('--') + 1:]; bpy.ops.wm.open_mainfile(filepath=A[0]); P = 'mixamorig:'
ao = bpy.data.objects['Armature']; o = bpy.data.objects['hand_R']; me = o.data
B0 = Vector((float(os.environ.get("BX", -.455)), -.163, float(os.environ.get("BZ", 1.0)))); D = Vector((0, -.34, -.94)).normalized()

DY, DZ, DX = [float(os.environ.get(k, d)) for k, d in (('DY', -.145), ('DZ', .97), ('DX', -.445))]
_L = float(os.environ.get("FL", 1.0)); SEG = [(.052 * _L, .0165, .0150), (.042 * _L, .0150, .0138), (.036 * _L, .0138, .0105)]   # 長さ, 根元半径, 先端半径
bm = bmesh.new(); bm.from_mesh(me); uvl = bm.loops.layers.uv.active
cl = bm.loops.layers.color.get('AO'); cv = bm.verts.layers.color.get('AO') if not cl else None
bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
# 元の塊の最前列の指(人差し指に当たる葉)を削除し、新しい独立した指に置き換える(指が6本にならないように)
_del = [f for f in bm.faces if f.calc_center_median().y < DY and f.calc_center_median().z < DZ and f.calc_center_median().x < DX]
bmesh.ops.delete(bm, geom=_del, context='FACES_ONLY' if False else 'FACES'); bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
f0 = min(bm.faces, key=lambda f: (f.calc_center_median() - Vector((-.5, -.05, 1.0))).length)   # 無地寄りの面のUVに畳む
uv0 = f0.loops[0][uvl].uv.copy(); n0 = len(bm.verts)
u = Vector((1, 0, 0)); v = D.cross(u).normalized(); u = v.cross(D).normalized()
base = B0.copy(); joints = []; groups = []
for si, (ln, r0, r1) in enumerate(SEG):
    joints.append(base.copy()); tip = base + D * ln; ext = D * .004   # 次の節にわずかに食い込ませる
    rings = []
    for c, r in ((base - (D * .003 if si else Vector())), r0), ((tip + ext), r1):
        rings.append([bm.verts.new(c + (u * math.cos(a) + v * math.sin(a)) * r * (1.0 if k % 2 == 0 else .88)) for k, a in enumerate([math.pi / 3 * j for j in range(6)])])
    fs = []
    for j in range(6):
        fs.append(bm.faces.new([rings[0][j], rings[0][(j + 1) % 6], rings[1][(j + 1) % 6], rings[1][j]]))
    fs.append(bm.faces.new(rings[0][::-1])); fs.append(bm.faces.new(rings[1]))
    for f in fs:
        f.material_index = 0; f.smooth = False
        for l in f.loops:
            l[uvl].uv = uv0
            if cl: l[cl] = (.55, .55, .55, 1)
    if cv:
        for vv in rings[0] + rings[1]: vv[cv] = (.55, .55, .55, 1)
    groups.append(rings[0] + rings[1]); base = tip
bm.verts.index_update(); bm.verts.ensure_lookup_table(); groups = [[vv.index for vv in g] for g in groups]; bm.normal_update(); bm.to_mesh(me); bm.free()
for si, ids in enumerate(groups):
    vg = o.vertex_groups.new(name=P + 'RightHandIndex%d' % (si + 1)); vg.add(ids, 1.0, 'REPLACE')
_hv = o.vertex_groups[P + 'RightHand']; _miss = [v.index for v in me.vertices if len(v.groups) == 0]; _hv.add(_miss, 1.0, 'REPLACE')   # 削除でウェイトが落ちた頂点を手ボーンに戻す
print('REWEIGHTED', len(_miss))
bpy.context.view_layer.objects.active = ao; bpy.ops.object.mode_set(mode='EDIT'); eb = ao.data.edit_bones
prev = eb[P + 'RightHand']
for si in range(3):
    b = eb.new(P + 'RightHandIndex%d' % (si + 1)); b.head = joints[si]; b.tail = joints[si] + Vector((0, 0, SEG[si][0])); b.roll = 0; b.parent = prev; b.use_connect = False; prev = b
bpy.ops.object.mode_set(mode='OBJECT')
print('FINGERS', len(me.vertices), n0, [tuple(round(x, 3) for x in j) for j in joints], 'tip', tuple(round(x, 3) for x in base))
bpy.ops.wm.save_as_mainfile(filepath=A[1])
