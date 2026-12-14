"""装甲分割の作り込み（stageA.blend → stageA2.blend）。
1) 大きな平面を n-gon にまとめ、パネル単位で inset→溝(内部マテリアル)→パネルを少し隆起させる（パネルライン）。
2) 関節の隙間に露出機構（ピストン・ケーブル束・リング）を追加。左右は同じ関数でミラー生成。
実行: bpyenv/bin/python detail_player.py -- <stageA.blend> <out.blend>"""
import bpy, bmesh, sys, math, json
import numpy as np
from mathutils import Vector, Matrix
A = sys.argv[sys.argv.index('--') + 1:]; SRC, DST = A[0], A[1]
bpy.ops.wm.open_mainfile(filepath=SRC); sc = bpy.context.scene
AREA = float(__import__('os').environ.get('AREA', 0.0009))   # パネル化する最小面積(m²)
GR = float(__import__('os').environ.get('GR', .005))        # 溝の幅
RS = float(__import__('os').environ.get('RS', .004))        # 隆起量
mat_inner = bpy.data.materials['inner']; mat_joint = bpy.data.materials['joint']
rep = {}
for o in [o for o in bpy.data.objects if o.type == 'MESH' and not o.name.startswith('jt_')]:
    bm = bmesh.new(); bm.from_mesh(o.data)
    n0 = len(bm.faces)
    # 内部（切り口の蓋）は触らない。元テクスチャ面だけ n-gon 化
    tex = [f for f in bm.faces if f.material_index == 0]
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(7), verts=bm.verts[:], edges=[e for e in bm.edges if all(f.material_index == 0 for f in e.link_faces)], use_dissolve_boundaries=False)
    bm.faces.ensure_lookup_table()
    big = [f for f in bm.faces if f.material_index == 0 and f.calc_area() > AREA and 3 <= len(f.verts) <= 10 and f.calc_area() / max(sum(e.calc_length() for e in f.edges), 1e-6) ** 2 > .035 and f.calc_area() / max(sum(e.calc_length() for e in f.edges), 1e-6) > 2.2 * GR]
    # 溝: 面全体を inset(thickness=GR)、輪になった面を内部マテリアルに
    r = bmesh.ops.inset_region(bm, faces=big, thickness=GR, depth=-RS, use_even_offset=True, use_boundary=True)
    for f in r['faces']: f.material_index = 1
    # パネル隆起
    for f in big:
        if f.is_valid:
            pass
    bm.normal_update(); bm.to_mesh(o.data); bm.free()
    rep[o.name] = dict(faces_before=n0, panels=len(big), faces_after=len(o.data.polygons))
    for p in o.data.polygons: p.use_smooth = False
# ---------- 露出機構 ----------
def cyl(nm, parent, a, b, r, mat=None, seg=10):
    a, b = Vector(a), Vector(b); d = b - a; L = d.length
    bpy.ops.mesh.primitive_cylinder_add(vertices=seg, radius=r, depth=L, location=(a + b) / 2)
    o = bpy.context.object; o.name = nm; o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = d.to_track_quat('Z', 'Y')
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    o.data.materials.append(mat or mat_joint); o['parent_part'] = parent
    for p in o.data.polygons: p.use_smooth = True
    return o
def ring(nm, parent, c, r_out, h, seg=24):
    bpy.ops.mesh.primitive_cylinder_add(vertices=seg, radius=r_out, depth=h, location=c)
    o = bpy.context.object; o.name = nm; o.data.materials.append(mat_joint); o['parent_part'] = parent; return o
def info(nm):
    vs = np.array([v.co for v in bpy.data.objects[nm].data.vertices]); return vs.min(0), vs.max(0)
add = 0
for sg, s in (('L', 1), ('R', -1)):
    # 膝: 後ろ側に太腿→すねへのピストン、膝下にリング
    mn, mx = info('shin_' + sg); cx = (mn[0] + mx[0]) / 2; ky = mx[1]; hz = 1.0 + 2 * -.175
    cyl(f'mc_knee_piston_{sg}', 'shin_' + sg, (cx, ky - .06, hz + .14), (cx, ky - .035, hz - .12), .02); add += 1
    cyl(f'mc_knee_rod_{sg}', 'thigh_' + sg, (cx + .035 * s, ky - .07, hz + .13), (cx + .035 * s, ky - .06, hz - .02), .011); add += 1
    # 肘: 外側にピストン
    mn, mx = info('forearm_' + sg); ex = .178 * 2 * s; ez = 1.0 + 2 * .175
    cyl(f'mc_elbow_piston_{sg}', 'forearm_' + sg, (ex + .035 * s, .028, ez + .09), (ex + .035 * s, .028, ez - .09), .016); add += 1
    # 足首: 前側のケーブル
    cx2 = .085 * 2 * s; az = 1.0 + 2 * -.375
    cyl(f'mc_ankle_cable_{sg}', 'foot_' + sg, (cx2, -.07, az + .12), (cx2, -.05, az - .04), .012); add += 1
    # 腰: 骨盤から胴へ上がるケーブル束（脊柱の露出）
    for k, dx in enumerate((-.05, 0, .05)):
        cyl(f'mc_waist_cable_{sg}_{k}', 'pelvis', (dx * 1 + .03 * s, -.06, 1.0 + .1), (dx + .03 * s, -.07, 1.0 + .3), .012); add += 1
# 背骨の太いロッド（中央）
cyl('mc_spine_rod', 'pelvis', (0, .02, 1.12), (0, .02, 1.32), .03); add += 1
# 首: ケーブル
cyl('mc_neck_cable_a', 'torso', (.03, -.03, 1.66), (.03, -.03, 1.78), .012); add += 1
cyl('mc_neck_cable_b', 'torso', (-.03, -.03, 1.66), (-.03, -.03, 1.78), .012); add += 1

# ---------- ②大きさの違う円を重ねたリング（関節の外側）。左右は同じ関数でミラー ----------
def outer_x(nm, zc, s, half=.06):
    vs = np.array([v.co for v in bpy.data.objects[nm].data.vertices]); m = np.abs(vs[:, 2] - zc) < half
    return (vs[m, 0].max() if s > 0 else vs[m, 0].min()) if m.any() else None
def ring_stack(nm, parent, c, s, radii, step=.009, seg=28):
    """c: 最初の円盤が面に接する位置。外側へ向けて半径を小さくしながら重ねる（X軸方向の円筒）。"""
    for i, r in enumerate(radii):
        bpy.ops.mesh.primitive_cylinder_add(vertices=seg, radius=r, depth=step * (1.6 if i == 0 else 1.0), location=(c[0] + s * (i * step + step * .3), c[1], c[2]))
        o = bpy.context.object; o.name = f'{nm}_{i}'; o.rotation_euler = (0, math.radians(90), 0)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
        o.data.materials.append(mat_joint if i % 2 == 0 else mat_inner); o['parent_part'] = parent
        for p in o.data.polygons: p.use_smooth = True
    # 中心のボルト
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=radii[-1] * .35, depth=step, location=(c[0] + s * (len(radii) * step + step * .5), c[1], c[2]))
    o = bpy.context.object; o.name = f'{nm}_bolt'; o.rotation_euler = (0, math.radians(90), 0); bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    o.data.materials.append(mat_inner); o['parent_part'] = parent
RINGS = [  # 名前, 親(接続先パーツ接尾辞), 部位, 関節の元座標(y,z), 基準パーツ, 半径列
    ('knee', 'shin', (-.017, -.175), 'thigh', [.085, .066, .048, .03]),
    ('hip', 'thigh', (0, -.047), 'pelvis', [.075, .056, .038]),
    ('ankle', 'foot', (-.011, -.375), 'shin', [.06, .045, .03]),
    ('elbow', 'forearm', (.014, .175), 'upperarm', [.05, .037, .025]),
    ('shoulder', 'upperarm', (.01, .285), 'torso', [.066, .05, .035]),
]
for sg, s in (('L', 1), ('R', -1)):
    for nm, par, (jy, jz), base, radii in RINGS:
        bn = base if base in ('torso', 'pelvis') else f'{base}_{sg}'
        zc = 1.0 + 2 * jz
        ox = outer_x(bn, zc + (.0 if base != 'torso' else -.02), s, .07)
        if nm == 'shoulder': ox = outer_x(f'upperarm_{sg}', zc, s, .06)
        if ox is None: print('skip', nm, sg); continue
        ring_stack(f'ring_{nm}_{sg}', f'{par}_{sg}', (ox - s * .004, jy * 2, zc), s, radii); add += 1
rep['mechanism_objects'] = add
json.dump(rep, open(DST.replace('.blend', '_report.json'), 'w'), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=DST); print('DETAIL', add, json.dumps(rep)[:600])
