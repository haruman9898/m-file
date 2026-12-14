"""プレイヤーロボット：TRELLIS一体メッシュ → パーツ分解 → 関節機構で再構築 → 骨入れ(Mixamo命名) → GLB。
実行: bpyenv/bin/python build_player.py -- <入力dir(player-robot.glb, machine-gun.glb)> <出力dir> [render(0/1)]
座標: 元モデルは Z上・正面=-Y・高さ1.0(Z -0.5..0.5)。出力は全高2.0(アンテナ含む)・足元z=0・正面=-Y(glTFでは+Z)。
キャラクターの右 = -X、左 = +X（Mixamo の Left* は +X）。"""
import bpy, bmesh, sys, os, math, json
import numpy as np
from mathutils import Vector, Matrix
A = sys.argv[sys.argv.index('--') + 1:]; IN, OUT = A[0], A[1]; DO_RENDER = (A[2] == '1') if len(A) > 2 else True
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=os.path.join(IN, 'player-robot.glb'))
src = [o for o in bpy.data.objects if o.type == 'MESH'][0]; src.parent = None
for o in list(bpy.data.objects):
    if o.type == 'EMPTY': bpy.data.objects.remove(o)
src.name = 'orig'; mat_tex = src.data.materials[0]
SC = 2.0                                   # 高さ1.0 → 2.0
def N(p): return Vector((p[0] * SC, p[1] * SC, p[2] * SC + 1.0))       # 元座標→出力座標
# ---------- 関節（元座標・左=+X。右は X を反転） ----------
J = dict(hip=(.085, 0, 0), knee=(.085, -.017, -.218), ankle=(.085, -.011, -.408), toe=(.085, -.13, -.5),
         hips=(0, 0, .04), spine=(0, 0, .105), spine1=(0, 0, .18), spine2=(0, 0, .26), neck=(0, -.005, .37), head=(0, -.005, .39), headtop=(0, 0, .5),
         shoulder=(.15, .01, .285), elbow=(.178, .014, .175), wrist=(.216, -.028, .05), handend=(.235, -.05, -.07))
def mir(p, s): return (p[0] * s, p[1], p[2])
# ---------- 1) 一体メッシュに平面カットを入れる（切り口をきれいにするため） ----------
def side(s): return s
def unit(v): v = Vector(v); return v / v.length
bm = bmesh.new(); bm.from_mesh(src.data)
bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
print('WELDED verts', len(bm.verts), 'faces', len(bm.faces))
cuts = [((0, 0, -.047), (0, 0, 1)), ((0, 0, -.175), (0, 0, 1)), ((0, 0, -.375), (0, 0, 1)), ((0, 0, .105), (0, 0, 1)), ((0, 0, .365), (0, 0, 1))]
AX = {}   # 前腕の軸方向（元座標）
for s in (1, -1):
    e, w = Vector(mir(J['elbow'], s)), Vector(mir(J['wrist'], s)); d = unit(w - e); AX[s] = d
    cuts.append(((e + d * .026)[:], d[:])); cuts.append(((w - d * .012)[:], d[:]))
for p, n in cuts:
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=p, plane_no=n, dist=1e-5)
bm.to_mesh(src.data); bm.free()
# ---------- 2) 面ごとにパーツへ分類 ----------
me = src.data; me.calc_loop_triangles(); polys = me.polygons
cen = np.array([p.center for p in polys]); PN = len(polys)
part = np.empty(PN, dtype=object)
for i, c in enumerate(cen):
    x, y, z = c; ax = abs(x); s = 1 if x >= 0 else -1; sn = 'L' if s > 0 else 'R'
    if z > .365 and ax < .085: part[i] = 'head'; continue
    # 腕ゾーン
    e = Vector(mir(J['elbow'], s)); w = Vector(mir(J['wrist'], s)); d = AX[s]
    de = (Vector(c) - (e + d * .026)).dot(d); dw = (Vector(c) - (w - d * .012)).dot(d)
    if (ax > .112 and z > .105) or (ax > .148 and -.095 < z <= .105):
        if dw > 0 and ax > .148: part[i] = 'hand_' + sn
        elif de > 0 and ax > .112: part[i] = 'forearm_' + sn
        else: part[i] = 'upperarm_' + sn
        continue
    if y > .048 and z > .105: part[i] = 'backpack'; continue
    if z > .105: part[i] = 'torso'; continue
    if z > -.047: part[i] = 'pelvis'; continue
    if z > -.175: part[i] = 'thigh_' + sn
    elif z > -.375: part[i] = 'shin_' + sn
    else: part[i] = 'foot_' + sn
names = sorted(set(part)); print('PARTS', len(names), names)
# ---------- 3) パーツごとのオブジェクトに分割＋切り口を塞ぐ ----------
mat_inner = bpy.data.materials.new('inner'); mat_inner.use_nodes = True; pb = mat_inner.node_tree.nodes['Principled BSDF']
pb.inputs['Base Color'].default_value = (.03, .032, .036, 1); pb.inputs['Metallic'].default_value = .85; pb.inputs['Roughness'].default_value = .45
mat_joint = bpy.data.materials.new('joint'); mat_joint.use_nodes = True; pb = mat_joint.node_tree.nodes['Principled BSDF']
pb.inputs['Base Color'].default_value = (.09, .095, .1, 1); pb.inputs['Metallic'].default_value = .9; pb.inputs['Roughness'].default_value = .4
def to_out(me_, ):     # 元座標→出力座標へ頂点を変換
    for v in me_.vertices: v.co = N(v.co)
OBJ = {}
for nm in names:
    keep = [i for i in range(PN) if part[i] == nm]
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
    kill = [bm.faces[i] for i in range(PN) if part[i] != nm]
    bmesh.ops.delete(bm, geom=kill, context='FACES')
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bd = [e for e in bm.edges if e.is_boundary]
    nb = len(bd); mi = None
    if bd:
        before = set(f.index for f in bm.faces)
        r = bmesh.ops.holes_fill(bm, edges=bd, sides=24)
        for f in r['faces']: f.material_index = 1
    m2 = bpy.data.meshes.new(nm); bm.to_mesh(m2); bm.free()
    m2.materials.append(mat_tex); m2.materials.append(mat_inner)
    o = bpy.data.objects.new(nm, m2); sc.collection.objects.link(o); OBJ[nm] = o
    for v in m2.vertices: v.co = N(v.co)
    for p in m2.polygons: p.use_smooth = False
    print('PART', nm, len(m2.polygons), 'boundary_edges', nb)
bpy.data.objects.remove(src)
# ---------- 4) 関節機構（ボール/円筒）：切り口の寸法から決める。左右は同じ関数で生成（ミラー） ----------
def ext(o, axis):      # オブジェクトの寸法
    vs = np.array([v.co for v in o.data.vertices]); return vs.min(0), vs.max(0)
HW = []   # 追加した関節部品の記録
def cut_ball(nm, parent_nm, down_nm, p_orig, n_orig, shrink=.88, flat=1.0):
    """切り口に、断面と同じ半径のボールを置く（曲げたときに隙間を埋める内部機構）。位置・半径は下流パーツの切り口の頂点から決める"""
    p = np.array(N(p_orig)); n = np.array(Vector(n_orig).normalized())
    vs = np.array([v.co for v in OBJ[down_nm].data.vertices]); d = (vs - p) @ n; sl = vs[np.abs(d) < .012]
    if len(sl) < 3: print('WARN no cut verts', nm); return
    c = sl.mean(0); ex = (sl[:, 0].max() - sl[:, 0].min()) / 2 * shrink; ey = (sl[:, 1].max() - sl[:, 1].min()) / 2 * shrink; rad = max(ex, ey)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, radius=1.0, location=tuple(c))
    o = bpy.context.object; o.name = nm; o.scale = (ex, ey, min(ex, ey) * flat)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(mat_joint); OBJ[nm] = o; o['parent_part'] = parent_nm; HW.append((nm, round(float(rad), 3)))
for s_ in (1, -1):
    sg = 'L' if s_ > 0 else 'R'; d = AX[s_]; e = Vector(mir(J['elbow'], s_)); w = Vector(mir(J['wrist'], s_))
    cut_ball(f'jt_hip_{sg}', 'pelvis', 'thigh_' + sg, (mir(J['hip'], s_)[0], 0, -.047), (0, 0, 1))
    cut_ball(f'jt_knee_{sg}', 'thigh_' + sg, 'shin_' + sg, (mir(J['knee'], s_)[0], 0, -.175), (0, 0, 1))
    cut_ball(f'jt_ankle_{sg}', 'shin_' + sg, 'foot_' + sg, (mir(J['ankle'], s_)[0], 0, -.375), (0, 0, 1))
    cut_ball(f'jt_elbow_{sg}', 'upperarm_' + sg, 'forearm_' + sg, tuple(e + d * .026), tuple(d))
    cut_ball(f'jt_wrist_{sg}', 'forearm_' + sg, 'hand_' + sg, tuple(w - d * .012), tuple(d))
cut_ball('jt_neck', 'torso', 'head', (0, 0, .365), (0, 0, 1), shrink=.5, flat=.7)
cut_ball('jt_waist', 'pelvis', 'torso', (0, 0, .105), (0, 0, 1), shrink=.8, flat=.6)
print('HARDWARE', len(HW))
# ---------- 5) 保存して後段へ ----------
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'stageA.blend'))
for nm, o in OBJ.items(): pass
# ---------- 6) 報告用の数値 ----------
rep = {}
for nm in list(OBJ):
    if nm.startswith('jt_'): continue
    vs = np.array([v.co for v in OBJ[nm].data.vertices]); rep[nm] = dict(tris=int(sum(len(p.vertices) - 2 for p in OBJ[nm].data.polygons)), bbox_min=[round(float(x), 3) for x in vs.min(0)], bbox_max=[round(float(x), 3) for x in vs.max(0)])
json.dump(rep, open(os.path.join(OUT, 'parts_report.json'), 'w'), indent=1)
print('REPORT written')
