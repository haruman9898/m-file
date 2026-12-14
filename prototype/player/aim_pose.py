"""機関銃を構えた姿勢（両手持ち）を作る。腕は2ボーンIK（解析解）で解き、体を前傾させて届かせる。銃は RightHand ボーンの子にする。
実行: bpyenv/bin/python aim_pose.py -- <stageB_rigged.blend> <machine-gun.glb> <出力dir> [render 0/1]
出力: player-robot-rigged.glb（銃なし・Aポーズ）、player-robot-rigged-gun.glb（銃つき・Aim_Poseアクション）、aim renders、aim_report.json"""
import bpy, sys, os, math, json
import numpy as np
from mathutils import Vector, Matrix, Quaternion
A = sys.argv[sys.argv.index('--') + 1:]; STAGE, GUN, OUT = A[0], A[1], A[2]; DO_R = (A[3] == '1') if len(A) > 3 else True
os.makedirs(OUT, exist_ok=True); bpy.ops.wm.open_mainfile(filepath=STAGE); sc = bpy.context.scene; ao = bpy.data.objects['Armature']; P = 'mixamorig:'
# ---------- パラメータ（調整つまみ） ----------
LEAN = math.radians(float(os.environ.get('LEAN', 32)))   # 体の前傾（Spine）
GS = float(os.environ.get('GS', .6))                   # 銃のスケール（元1.0m → GS m）
GPOS = Vector((float(os.environ.get('GX', -.10)), float(os.environ.get('GY', -.50)), float(os.environ.get('GZ', 1.22))))   # 銃の原点（ワールド）
YAW = math.radians(float(os.environ.get('YAW', 0))); PITCH = math.radians(float(os.environ.get('PITCH', 0)))
GRIP_R = Vector((0, .231, -.087)); GRIP_L = Vector((0, float(os.environ.get('GLY', -.159)), -.075))      # 銃ローカルの、ピストルグリップ／ハンドガード下（銃の画像から測った）
def head(n): return Vector(ao.data.bones[P + n].head_local)
B = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))     # ボーンのrest軸（列=ex,ey,ez）。全ボーン共通
def conj_local(R): return B.transposed() @ R @ B
def rot_between(a, b):
    a = a.normalized(); b = b.normalized(); q = a.rotation_difference(b); return q.to_matrix()
# 体の前傾：Spine を X軸まわりに回す（+X回転=前傾）
TW = math.radians(float(os.environ.get('TW', 0))); PROT = math.radians(float(os.environ.get('PROT', 0)))   # 胴ひねり(負=左肩が前)／鎖骨の前方突出
piv = head('Spine'); Rl = Matrix.Rotation(TW, 3, 'Z') @ Matrix.Rotation(LEAN, 3, 'X')
RCS = {1: Matrix.Rotation(-PROT, 3, 'Z'), -1: Matrix.Rotation(PROT, 3, 'Z')}
def lean_pt(p): return piv + Rl @ (p - piv)
# 銃の姿勢
Rg = Matrix.Rotation(YAW, 3, 'Z') @ Matrix.Rotation(PITCH, 3, 'X')
def gun_pt(lp): return GPOS + Rg @ (lp * GS)
rep = {}
rots = {}   # ボーン名 → ワールド回転 Δ（rest→pose）
rots['Spine'] = Rl; rots['Spine1'] = Rl; rots['Spine2'] = Rl   # 簡単のため前傾は3ボーンで同じ角度（=Spineのみ回し、子は相対0）
def solve_arm(sg, s, target_wrist, pole):
    Rc = RCS[s]; cp = lean_pt(head(sg + 'Shoulder')); S = cp + Rc @ (lean_pt(head(sg + 'Arm')) - cp); E0 = head(sg + 'ForeArm'); W0 = head(sg + 'Hand')
    S0 = head(sg + 'Arm'); L1 = (E0 - S0).length; L2 = (W0 - E0).length
    d = target_wrist - S; dist = min(d.length, L1 + L2 - 1e-4); dn = d.normalized()
    a = (L1 ** 2 - L2 ** 2 + dist ** 2) / (2 * dist); h = math.sqrt(max(L1 ** 2 - a ** 2, 0))
    pv = (pole - pole.dot(dn) * dn).normalized(); E = S + dn * a + pv * h; Wt = S + dn * dist
    # 上腕 Δ_up: 前傾後のrest方向 → 新方向
    rest_up = Rc @ Rl @ (E0 - S0); Du = rot_between(rest_up, E - S) @ Rc @ Rl; rots[sg + 'Shoulder'] = Rc @ Rl
    rest_fo = Du @ (W0 - E0); Df = rot_between(rest_fo, Wt - E) @ Du
    return S, E, Wt, Du, Df, (d.length - (L1 + L2))
for sg, s in (('Left', 1), ('Right', -1)):
    if sg == 'Right': wt = gun_pt(GRIP_R) + Vector((0, .04, .11))     # 手首はグリップの少し上
    else: wt = gun_pt(GRIP_L) + Vector((0, .12, -.02))               # 手首はハンドガードの少し後ろ（手は前向き）
    pole = Vector((s * .6, .6, -.8))
    S, E, Wt, Du, Df, over = solve_arm(sg, s, wt, pole); rep[sg + '_reach_over'] = round(over, 3)
    rots[sg + 'Arm'] = Du; rots[sg + 'ForeArm'] = Df
    # 手：右はグリップを握る向き（指が下〜やや後ろ）、左は前向き
    if sg == 'Right': dirh = Rg @ Vector((0, .3, -1))
    else: dirh = Rg @ Vector((0, -1, -.25))
    rest_h = Df @ ((head(sg + 'Hand')) * 0 + Vector((.019 * s, -.022, -.12)) * 2)   # 手の向き（rest: 手首→指先）をIK後の前腕に追従させた方向
    rots[sg + 'Hand'] = rot_between(rest_h, dirh) @ Df
    rep[sg + '_target_wrist'] = [round(x, 3) for x in wt]; rep[sg + '_shoulder_after_lean'] = [round(x, 3) for x in S]
PARENT = {'Spine': None, 'Spine1': 'Spine', 'Spine2': 'Spine1', 'LeftArm': None, 'RightArm': None, 'LeftForeArm': 'LeftArm', 'RightForeArm': 'RightArm', 'LeftHand': 'LeftForeArm', 'RightHand': 'RightForeArm'}
# 前傾は Spine のみ、Spine1/Spine2 は相対回転0（累積で Rl）にする。腕の親は Spine2（累積 Rl）なので、Arm の局所回転 = Rl^-1 Du
rots_local = {'Spine': Rl, 'Spine1': Matrix.Identity(3), 'Spine2': Matrix.Identity(3)}
for sg in ('Left', 'Right'):
    rots_local[sg + 'Shoulder'] = Rl.inverted() @ rots[sg + 'Shoulder']; rots_local[sg + 'Arm'] = rots[sg + 'Shoulder'].inverted() @ rots[sg + 'Arm']; rots_local[sg + 'ForeArm'] = rots[sg + 'Arm'].inverted() @ rots[sg + 'ForeArm']; rots_local[sg + 'Hand'] = rots[sg + 'ForeArm'].inverted() @ rots[sg + 'Hand']
for pb in ao.pose.bones: pb.rotation_mode = 'QUATERNION'; pb.rotation_quaternion = (1, 0, 0, 0)
def apply_pose():
    for n, R in rots_local.items(): ao.pose.bones[P + n].rotation_quaternion = conj_local(R).to_quaternion()
    bpy.context.view_layer.update()
apply_pose()
# 手の位置の検証（ポーズ後の手のボーン頭 = 手首）
for sg in ('Left', 'Right'):
    wp = (ao.matrix_world @ ao.pose.bones[P + sg + 'Hand'].head); rep[sg + '_wrist_after'] = [round(x, 3) for x in wp]
# ---------- 機関銃 ----------
bpy.ops.import_scene.gltf(filepath=GUN)
gun = [o for o in bpy.context.selected_objects if o.type == 'MESH'][0]; gun.name = 'machine_gun'
for o in list(bpy.data.objects):
    if o.type == 'EMPTY' and o.name != 'Armature' and o.children == (): bpy.data.objects.remove(o)
gun.parent = None; gun.matrix_world = Matrix.Translation(GPOS) @ Rg.to_4x4() @ Matrix.Diagonal((GS, GS, GS, 1))
for m in gun.data.materials:
    if m.use_nodes:
        for n in m.node_tree.nodes:
            if n.type == 'BSDF_PRINCIPLED': n.inputs['Metallic'].default_value = .3; n.inputs['Roughness'].default_value = .6
mw = gun.matrix_world.copy(); gun.parent = ao; gun.parent_type = 'BONE'; gun.parent_bone = P + 'RightHand'
bpy.context.view_layer.update(); pbm = ao.matrix_world @ ao.pose.bones[P + 'RightHand'].matrix
gun.matrix_parent_inverse = pbm.inverted(); gun.matrix_world = mw
# ---------- Aim_Pose アクション ----------
bpy.context.view_layer.objects.active = ao; bpy.ops.object.mode_set(mode='POSE')
act = bpy.data.actions.new('Aim_Pose'); ao.animation_data_create(); ao.animation_data.action = act
for pb in ao.pose.bones: pb.keyframe_insert('rotation_quaternion', frame=1)
bpy.ops.object.mode_set(mode='OBJECT')
json.dump(rep, open(os.path.join(OUT, 'aim_report.json'), 'w'), indent=1); print('AIM', json.dumps(rep))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'stageC_aim.blend'))
if DO_R:
    for m in bpy.data.materials:
        if m.use_nodes and m.name not in ('joint', 'inner'):
            for n in m.node_tree.nodes:
                if n.type == 'BSDF_PRINCIPLED' and not (m.users and gun.data.materials and m == gun.data.materials[0]): n.inputs['Metallic'].default_value = 0.0; n.inputs['Roughness'].default_value = .7
    cam = bpy.data.cameras.new('c'); cam.type = 'ORTHO'; cam.ortho_scale = 2.6; co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 12; sc.cycles.use_denoising = True; sc.render.resolution_x = 700; sc.render.resolution_y = 1000; sc.view_settings.view_transform = 'Standard'
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.8, .8, .82, 1); w.node_tree.nodes['Background'].inputs[1].default_value = 1.5
    views = {'front': ((0, -8, 1.1), (90, 0, 0)), 'right': ((-8, 0, 1.1), (90, 0, -90)), 'left': ((8, 0, 1.1), (90, 0, 90)), 'back': ((0, 8, 1.1), (90, 0, 180)), 'top': ((0, 0, 8), (0, 0, 0))}
    for vn, (l, r) in views.items():
        co.location = l; co.rotation_euler = [math.radians(a) for a in r]; sc.render.filepath = os.path.join(OUT, f'aim_{vn}.png'); bpy.ops.render.render(write_still=True)
# ---------- GLB書き出し ----------
for m in bpy.data.materials:
    if m.use_nodes and m.name == 'Material_0':   # TRELLISの元素材：metallicFactor省略(=1.0)で暗くなっていた → 非金属・粗め
        for n in m.node_tree.nodes:
            if n.type == 'BSDF_PRINCIPLED': n.inputs['Metallic'].default_value = 0.0; n.inputs['Roughness'].default_value = .8
EXP = dict(export_format='GLB', export_skins=True, export_image_format='JPEG', export_jpeg_quality=92)
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, 'player-robot-rigged-gun.glb'), export_animations=True, export_animation_mode='ACTIONS', export_rest_position_armature=False, export_current_frame=True, **EXP)
# 銃なし・Aポーズ（rest）
bpy.data.objects.remove(gun); ao.animation_data.action = None
for pb in ao.pose.bones: pb.rotation_quaternion = (1, 0, 0, 0)
bpy.context.view_layer.update()
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, 'player-robot-rigged.glb'), export_animations=False, **EXP)
print('EXPORTED')
