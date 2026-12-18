"""ロボットのコピーに銃を持たせる簡易フィット。bpyenv/bin/python fit_weapons.py -- <gun tag: assault|sniper>
右腕: 肩(3)+肘(1)+手首(3) を数値最小化して grip_R を grip_R_point に(位置+Z/Y軸)。左腕: support_L を support_L_point に(位置+Z軸)。
output/player_robot.blend は読むだけ。結果は output/robot_fit_<tag>.blend / fit_<tag>.json。"""
import bpy, sys, os, json, math, numpy as np
from mathutils import Vector, Matrix, Euler
from mathutils.bvhtree import BVHTree
TAG = sys.argv[sys.argv.index('--') + 1]; B = '/home/user/m-file/prototype/weapons'
bpy.ops.wm.open_mainfile(filepath='/home/user/m-file/prototype/player-rebuild/output/player_robot.blend')
with bpy.data.libraries.load(f'{B}/output/rifle_{TAG}.blend') as (src, dst):
    dst.objects = list(src.objects)
root = None
for o in dst.objects:
    if o is not None:
        bpy.context.scene.collection.objects.link(o)
        if o.name == f'rifle_{TAG}': root = o
# 目標: 右グリップ位置・向き(3丁共通)。基準は既存の機関銃の右手中心(-0.196,-0.384,1.499)、ヨー8度
P_R = Vector((-0.196, -0.384, 1.499)); YAW = math.radians(8)
Tg = Matrix.Translation(P_R) @ Matrix.Rotation(YAW, 4, 'Z'); root.matrix_world = Tg; bpy.context.view_layer.update()
G = {n: bpy.data.objects[n] for n in ('grip_R_point', 'support_L_point', 'muzzle', 'optic')}
def rot_obj(n): return bpy.data.objects[n]
for n in ('upperarm_R', 'forearm_R', 'hand_R', 'upperarm_L', 'forearm_L', 'hand_L'):
    rot_obj(n).rotation_mode = 'XYZ'; rot_obj(n).rotation_euler = (0, 0, 0)
bpy.context.view_layer.update()
def setpose(side, x):
    u, f, h = [rot_obj(f'{k}_{side}') for k in ('upperarm', 'forearm', 'hand')]
    u.rotation_euler = (x[0], x[1], x[2]); f.rotation_euler = (x[3], 0, 0); h.rotation_euler = (x[4], x[5], x[6]); bpy.context.view_layer.update()
def solve(side, tgt_pt, tgt_Z, tgt_Y, wY, emp, x0):
    E = bpy.data.objects[emp]; tp = np.array(tgt_pt); tz = np.array(tgt_Z); ty = np.array(tgt_Y)
    lim_lo = np.array([-2.6, -2.6, -2.6, 0.0, -1.2, -1.2, -1.2]); lim_hi = np.array([2.6, 2.6, 2.6, 2.4, 1.2, 1.2, 1.2])
    def res(x):
        setpose(side, x); M = np.array(E.matrix_world)
        r = [M[:3, 3] - tp, 0.15 * (M[:3, 2] - tz)]
        if wY > 0: r.append(wY * 0.15 * (M[:3, 1] - ty))
        return np.concatenate(r)
    x = np.array(x0, float); lam = 1e-2
    for it in range(80):
        r0 = res(x); J = np.zeros((len(r0), 7))
        for i in range(7):
            d = np.zeros(7); d[i] = 1e-4; J[:, i] = (res(x + d) - r0) / 1e-4
        for _ in range(8):
            A = J.T @ J + lam * np.eye(7); dx = -np.linalg.solve(A, J.T @ r0); xn = np.clip(x + dx, lim_lo, lim_hi)
            if (res(xn) ** 2).sum() < (r0 ** 2).sum(): x = xn; lam = max(lam / 3, 1e-6); break
            lam *= 4
        else: break
    r = res(x); setpose(side, x); return x, float(np.linalg.norm(r[:3])), float(np.linalg.norm(r[3:6]))
gp = G['grip_R_point'].matrix_world; sp = G['support_L_point'].matrix_world
torso = bpy.data.objects['torso']; torso.rotation_mode = 'XYZ'; head = bpy.data.objects['head']; head.rotation_mode = 'XYZ'
def set_gun(pos, yaw):
    root.matrix_world = Matrix.Translation(pos) @ Matrix.Rotation(yaw, 4, 'Z'); bpy.context.view_layer.update()
def do_arms(psi, yaw):
    torso.rotation_euler = (0, 0, psi); head.rotation_euler = (0, 0, -0.8 * psi); bpy.context.view_layer.update()
    pos = Vector(P_R); set_gun(pos, yaw); xr0 = np.array([0.4, 0.2, 0.0, 1.1, 0, 0, 0])
    for it in range(4):   # 右手を主とし、届かない分だけ銃を右手へ寄せる
        gp_ = G['grip_R_point'].matrix_world
        best = None
        for s0 in range(2):
            rng = np.random.RandomState(s0); x0 = xr0 + rng.randn(7) * 0.3 * (s0 > 0)
            x, pe, ae = solve('R', gp_.translation, gp_.col[2][:3], gp_.col[1][:3], 1.0, 'grip_R', x0)
            if best is None or pe + ae < best[1] + best[2]: best = (x, pe, ae)
        xr0 = best[0]; setpose('R', best[0])
        err = bpy.data.objects['grip_R'].matrix_world.translation - gp_.translation
        if err.length < 0.002: break
        pos = pos + err * 1.0; set_gun(pos, yaw)
    sp_ = G['support_L_point'].matrix_world; bestL = None
    for s0 in range(3):
        rng = np.random.RandomState(10 + s0); x0 = np.array([0.4, -0.3, 0.0, 1.2, 0, 0, 0]) + rng.randn(7) * 0.3 * (s0 > 0)
        x, pe, ae = solve('L', sp_.translation, sp_.col[2][:3], sp_.col[1][:3], 0.0, 'support_L', x0)
        if bestL is None or pe + ae < bestL[1] + bestL[2]: bestL = (x, pe, ae)
    setpose('L', bestL[0]); gp_ = G['grip_R_point'].matrix_world
    pe_r = (bpy.data.objects['grip_R'].matrix_world.translation - gp_.translation).length
    return best, bestL, pos, pe_r
cands = []
for deg in (-10, -25, -40):
    for yawd in (10, 25):
        R_, L_, pos, pe_r = do_arms(math.radians(deg), math.radians(yawd))
        # 銃の位置が胴体に近すぎないか(銃のストック後端を胴体の前面 y>-0.30 に入れない評価は後で貫通数で確認)
        cands.append((pe_r + L_[1] + 0.02 * (R_[2] + L_[2]) + 0.0 * abs(deg), deg, yawd, R_, L_, pos, pe_r))
        print('psi', deg, 'yaw', yawd, 'errR mm', round(pe_r * 1000, 1), 'errL mm', round(L_[1] * 1000, 1), 'gunpos', [round(v, 3) for v in pos], flush=True)
cands.sort(key=lambda c: c[0]); _, PSI, YAWD, (xr, _, ae_r), (xl, pe_l, ae_l), POS, pe_r = cands[0]
do_arms(math.radians(PSI), math.radians(YAWD)); setpose('R', xr); setpose('L', xl)
# 貫通検査(手の頂点が銃メッシュの内側にあるか/腕・胴との重なり)
dg = bpy.context.evaluated_depsgraph_get()
gun_meshes = [o for o in bpy.data.objects if o.type == 'MESH' and o.parent == root]
def bvh_of(objs):
    V = []; F = []
    for o in objs:
        e = o.evaluated_get(dg); me = e.to_mesh(); M = e.matrix_world; off = len(V); V += [M @ v.co for v in me.vertices]
        me.calc_loop_triangles(); F += [tuple(off + i for i in t.vertices) for t in me.loop_triangles]; e.to_mesh_clear()
    return BVHTree.FromPolygons(V, F)
gb = bvh_of(gun_meshes)
def inside(obj, tree):
    e = obj.evaluated_get(dg); me = e.to_mesh(); M = e.matrix_world; n = 0; dmax = 0.0
    for v in me.vertices:
        p = M @ v.co; loc, nor, idx, dist = tree.find_nearest(p, 0.02)
        if loc is not None and (p - loc).dot(nor) < -0.0005:
            n += 1; dmax = max(dmax, dist)
    e.to_mesh_clear(); return n, round(dmax * 1000, 1)
rep = {'tag': TAG, 'torso_yaw_deg': PSI, 'gun_yaw_deg': YAWD, 'gun_pos': [round(v, 3) for v in POS], 'right_arm_angles_deg': [round(math.degrees(a), 1) for a in xr], 'left_arm_angles_deg': [round(math.degrees(a), 1) for a in xl],
       'grip_R_err_pos_mm': round(pe_r * 1000, 2), 'grip_R_err_axis': round(ae_r, 3), 'support_L_err_pos_mm': round(pe_l * 1000, 2), 'support_L_err_axis': round(ae_l, 3)}
for n in ('hand_R', 'hand_L', 'forearm_R', 'forearm_L', 'upperarm_R', 'upperarm_L', 'torso', 'head'):
    rep['inside_gun_' + n] = inside(bpy.data.objects[n], gb)
# 銃の貫通は「頂点数, 最大深さmm」。指の先端(手メッシュ)と、銃の頂点がロボット内にあるか
robot_meshes = [o for o in bpy.data.objects if o.type == 'MESH' and o.parent != root and o not in gun_meshes and o.name in ('torso', 'head')]
rb = bvh_of(robot_meshes); n = 0; dm = 0.0
for o in gun_meshes:
    e = o.evaluated_get(dg); me = e.to_mesh(); M = e.matrix_world
    for v in me.vertices:
        p = M @ v.co; loc, nor, idx, dist = rb.find_nearest(p, 0.02)
        if loc is not None and (p - loc).dot(nor) < -0.0005: n += 1; dm = max(dm, dist)
    e.to_mesh_clear()
rep['gun_verts_inside_torso_head'] = [n, round(dm * 1000, 1)]
rep['grip_R_world'] = [round(x, 3) for x in bpy.data.objects['grip_R'].matrix_world.translation]; rep['support_L_world'] = [round(x, 3) for x in bpy.data.objects['support_L'].matrix_world.translation]
rep['hands_distance_m'] = round(float((bpy.data.objects['support_L'].matrix_world.translation - bpy.data.objects['grip_R'].matrix_world.translation).length), 3)
json.dump(rep, open(f'{B}/output/fit_{TAG}.json', 'w'), indent=1, ensure_ascii=False); print(json.dumps(rep, ensure_ascii=False))
bpy.ops.wm.save_as_mainfile(filepath=f'{B}/output/robot_fit_{TAG}.blend')
