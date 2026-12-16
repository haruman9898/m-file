"""両手を「細い手のひら＋指(4本×3節＋親指3節)」に作り直す。TRELLISの融合した厚い手は、手首側(z>=CUT)の袖口だけ残して下を削除し、
独立した六角柱の指(各節に骨 mixamorig:{Left,Right}Hand{Index,Middle,Ring,Pinky,Thumb}{1..3}、剛体ウェイト)に置き換える。
実行: bpyenv/bin/python build_hands.py -- <in.blend> <out.blend>"""
import bpy, bmesh, sys, math, os
from mathutils import Vector
A = sys.argv[sys.argv.index('--') + 1:]; bpy.ops.wm.open_mainfile(filepath=A[0]); P = 'mixamorig:'; ao = bpy.data.objects['Armature']
CUT = float(os.environ.get('CUT', 1.06)); LS = float(os.environ.get('FL', 1.0))
# 右手の設計(手首ボーン基準の世界座標、休止姿勢: 指は-Z、手のひら法線は+X、親指は-Y側)
PX = -.458          # 手のひらの中心x
FY = [-.137, -.106, -.076, -.048]          # 指のy (人差し指が最前=最小y)
FZ0 = .985          # 指の付け根z
FIN = {'Index': (FY[0], (.036, .030, .026), .0128), 'Middle': (FY[1], (.040, .033, .028), .0128), 'Ring': (FY[2], (.036, .030, .026), .0122), 'Pinky': (FY[3], (.028, .023, .020), .0112)}
THUMB = (Vector((-.436, -.152, 1.03)), Vector((0, -.55, -.83)).normalized(), (.034, .028, .024), .0135)
def build(side):
    s = -1 if side == 'Right' else 1; o = bpy.data.objects['hand_' + side[0]]; me = o.data; mx = (lambda v: Vector((-v.x, v.y, v.z))) if s > 0 else (lambda v: v)
    bm = bmesh.new(); bm.from_mesh(me); uvl = bm.loops.layers.uv.active; cl = bm.loops.layers.color.get('AO'); cv = None if cl else bm.verts.layers.color.get('AO')
    bm.faces.ensure_lookup_table()
    f0 = min(bm.faces, key=lambda f: (f.calc_center_median() - mx(Vector((-.5, -.05, 1.1)))).length); uv0 = f0.loops[0][uvl].uv.copy()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().z < CUT], context='FACES'); bm.verts.ensure_lookup_table()
    groups = {}
    def prism(c0, d, ln, r0, r1, name, ext=.004):
        d = d.normalized(); u = Vector((1, 0, 0)); v = d.cross(u)
        if v.length < 1e-3: u = Vector((0, 1, 0)); v = d.cross(u)
        v.normalize(); u = v.cross(d).normalized(); rings = []
        for c, r in ((c0 - d * .003, r0), (c0 + d * (ln + ext), r1)):
            rings.append([bm.verts.new(mx(c + (u * math.cos(a) + v * math.sin(a)) * r * (1.0 if k % 2 == 0 else .88))) for k, a in enumerate([math.pi / 3 * j for j in range(6)])])
        fs = [bm.faces.new([rings[0][j], rings[0][(j + 1) % 6], rings[1][(j + 1) % 6], rings[1][j]]) for j in range(6)] + [bm.faces.new(rings[0][::-1]), bm.faces.new(rings[1])]
        if s > 0:
            for f in fs: f.normal_flip()
        for f in fs:
            f.material_index = 0; f.smooth = False
            for l in f.loops:
                l[uvl].uv = uv0
                if cl: l[cl] = (.55, .55, .55, 1)
        groups.setdefault(name, []).extend(rings[0] + rings[1]); return c0 + d * ln
    joints = {}
    def chain(fn, c0, d, lens, r0, r1):
        c = c0
        for i, ln in enumerate(lens):
            joints[fn + str(i + 1)] = mx(c); rr0 = r0 + (r1 - r0) * i / 3 if False else r0 * (1 - .1 * i); c = prism(c, d, ln * LS, rr0, rr0 * .92, fn + str(i + 1))
    for nm, (y, lens, r) in FIN.items(): chain(nm, Vector((PX + (float(os.environ.get('IX', .02)) if nm == 'Index' else 0), y, FZ0)), Vector((0, -.12, -1)) if nm == 'Index' else Vector((0, 0, -1)), lens, r, r * .85)
    chain('Thumb', THUMB[0], THUMB[1], THUMB[2], THUMB[3], THUMB[3] * .85)
    # 手のひら：袖口の切断面の下から指の付け根まで(厚み .056, 幅 y∈[-.158,-.03])
    x0, x1, y0, y1, z0, z1 = PX - .029, PX + .029, -.158, -.030, FZ0 - .004, CUT + .02
    pv = [bm.verts.new(mx(Vector((x, (y + (.012 if y == y0 else -.01) if z == z0 else y), z)))) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]   # 下端(指の付け根)は少し絞る
    pf = []
    for q in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 2, 6, 4), (1, 5, 7, 3), (0, 4, 5, 1), (2, 3, 7, 6)):
        try: pf.append(bm.faces.new([pv[i] for i in q]))
        except ValueError: pass
    bmesh.ops.recalc_face_normals(bm, faces=pf)
    for f in pf:
        f.material_index = 0
        for l in f.loops:
            l[uvl].uv = uv0
            if cl: l[cl] = (.55, .55, .55, 1)
    palm = pv
    if cv:
        for vs in list(groups.values()) + [palm]:
            for v in vs: v[cv] = (.55, .55, .55, 1)
    bm.verts.index_update(); bm.verts.ensure_lookup_table(); gi = {k: [v.index for v in vs] for k, vs in groups.items()}
    # 削除で孤立した頂点や面のない頂点は除去
    bm.normal_update(); bm.to_mesh(me); bm.free()
    hv = o.vertex_groups[P + side + 'Hand']; used = set(); 
    for k, ids in gi.items():
        vg = o.vertex_groups.new(name=P + side + 'Hand' + k); vg.add(ids, 1.0, 'REPLACE'); used.update(ids)
    rest = [v.index for v in me.vertices if v.index not in used]; hv.add(rest, 1.0, 'REPLACE')   # 袖口＋手のひらは手首ボーン
    for k in gi: 
        for i in gi[k]: hv.remove([i])
    return joints
BONES = []
bpy.context.view_layer.objects.active = ao
J = {}
for side in ('Right', 'Left'):
    bpy.ops.object.mode_set(mode='OBJECT'); J[side] = build(side)
bpy.context.view_layer.objects.active = ao; bpy.ops.object.mode_set(mode='EDIT'); eb = ao.data.edit_bones
for side in ('Right', 'Left'):
    for k, j in J[side].items():
        fn = k[:-1]; i = int(k[-1]); par = eb[P + side + 'Hand'] if i == 1 else eb[P + side + 'Hand' + fn + str(i - 1)]
        b = eb.new(P + side + 'Hand' + k); b.head = j; b.tail = j + Vector((0, 0, .02)); b.roll = 0; b.parent = par; b.use_connect = False
bpy.ops.object.mode_set(mode='OBJECT')
for side in ('Right', 'Left'):
    o = bpy.data.objects['hand_' + side[0]]; print('HAND', side, len(o.data.vertices), [vg.name[-8:] for vg in o.vertex_groups][:4])
bpy.ops.wm.save_as_mainfile(filepath=A[1])
