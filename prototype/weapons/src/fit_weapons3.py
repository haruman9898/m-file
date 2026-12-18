"""fit v3: 銃を右手に追従させ(グリップ点=手の grip_R + 微小オフセット)、腕・オフセット・胴ヨーを衝突込みで解く。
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
import time
SUFX = os.environ.get('SUF', '')
YAWT = float(os.environ.get('YAWT', 0)); PSI = float(os.environ.get('PSI', -20))
G = {n: bpy.data.objects[n] for n in ('grip_R_point', 'support_L_point', 'muzzle', 'optic')}
for n in ('upperarm_R', 'forearm_R', 'hand_R', 'upperarm_L', 'forearm_L', 'hand_L'):
    bpy.data.objects[n].rotation_mode = 'XYZ'; bpy.data.objects[n].rotation_euler = (0, 0, 0)
torso = bpy.data.objects['torso']; torso.rotation_mode = 'XYZ'; head = bpy.data.objects['head']; head.rotation_mode = 'XYZ'
def upd(): bpy.context.view_layer.update()
upd()
GP = G['grip_R_point']; SP = G['support_L_point']; Rinv = root.matrix_world.inverted()
P0 = Rinv @ GP.matrix_world; S0 = Rinv @ SP.matrix_world           # 銃ローカルでの grip_R_point / support_L_point
gun_objs = [o for o in bpy.data.objects if o.type == 'MESH' and o.parent == root]
def setpose(side, x):
    u, f, h = [bpy.data.objects[f'{k}_{side}'] for k in ('upperarm', 'forearm', 'hand')]
    u.rotation_euler = (x[0], x[1], x[2]); f.rotation_euler = (x[3], 0, 0); h.rotation_euler = (x[4], x[5], x[6])
# 銃ローカルの BVH
V = []; F = []
for o in gun_objs:
    M = Rinv @ o.matrix_world; off = len(V); V += [M @ v.co for v in o.data.vertices]; o.data.calc_loop_triangles(); F += [tuple(off + i for i in t.vertices) for t in o.data.loop_triangles]
GBL = BVHTree.FromPolygons(V, F); GV = [Vector(v) for v in V]
ymax = max(v.y for v in GV); BUTT = Vector((0, ymax, float(np.mean([v.z for v in GV if v.y > ymax - 0.02]))))
STR = 12; MARG = 0.003
SAMPLES = {s: [(bpy.data.objects[f'{k}_{s}'], [v.co.copy() for v in bpy.data.objects[f'{k}_{s}'].data.vertices][::st]) for k, st in (('hand', 4), ('forearm', 12))] for s in ('R', 'L')}
GUNS = GV[::6]
def torso_bvh():
    dg = bpy.context.evaluated_depsgraph_get(); V = []; F = []
    for n in ('torso', 'head'):
        e = bpy.data.objects[n].evaluated_get(dg); me = e.to_mesh(); M = e.matrix_world; off = len(V); V += [M @ v.co for v in me.vertices]
        me.calc_loop_triangles(); F += [tuple(off + i for i in t.vertices) for t in me.loop_triangles]; e.to_mesh_clear()
    return BVHTree.FromPolygons(V, F)
def gun_world(x):
    """x[:7]=右腕, x[7:10]=グリップ点のオフセット(手のgrip_R座標), x[10]=Z軸まわり回転"""
    setpose('R', x[:7]); upd(); H = bpy.data.objects['grip_R'].matrix_world
    Off = Matrix.Translation(Vector(x[7:10])) @ Matrix.Rotation(x[10], 4, 'Z')
    W = H @ Off @ P0.inverted(); root.matrix_world = W; upd(); return W
def coll(side, W, tb=None):
    Wi = W.inverted(); out = []
    for o, pts in SAMPLES[side]:
        M = Wi @ o.matrix_world
        for co in pts:
            q = M @ co; loc, nor, idx, dist = GBL.find_nearest(q, 0.04)
            out.append(CW * max(0.0, MARG - (q - loc).dot(nor)) if loc is not None else 0.0)
    if tb is not None:
        for q in GUNS:
            w = W @ q; loc, nor, idx, dist = tb.find_nearest(w, 0.04)
            out.append(CW * max(0.0, MARG - (w - loc).dot(nor)) if loc is not None else 0.0)
    return np.array(out)
CW = float(os.environ.get('CW', 6.0)); WL = 1.08; BW = float(os.environ.get('BW', 1.0))
LO = np.array([-2.6, -2.6, -2.6, 0.0, -WL, -WL, -WL, -0.06, -0.06, -0.06, -1.7]); HI = -LO; HI[3] = 2.4
def solve_R(psi_rad, yaw_rad, x0, tb, iters=60):
    ft = Vector((math.sin(yaw_rad), -math.cos(yaw_rad), 0)); Rz = Matrix.Rotation(psi_rad, 4, 'Z')
    def res(x):
        W = gun_world(x); f = W.to_3x3() @ Vector((0, -1, 0)); u = W.to_3x3() @ Vector((0, 0, 1))
        S = bpy.data.objects['upperarm_R'].matrix_world.translation; tgt = S + Rz.to_3x3() @ Vector((0.05, -0.13, -0.03)); B = W @ BUTT
        r = [4.0 * (f - ft), 2.0 * (u - Vector((0, 0, 1))), BW * (B - tgt), 0.06 * np.array(x[4:7]), 8.0 * np.array(x[7:10]), [0.05 * x[10]], coll('R', W, tb)]
        return np.concatenate([np.array(a, float) for a in r])
    x = np.array(x0, float); lam = 1e-2
    for it in range(iters):
        r0 = res(x); J = np.zeros((len(r0), len(x)))
        for i in range(len(x)):
            d = np.zeros(len(x)); d[i] = 1e-4; J[:, i] = (res(x + d) - r0) / 1e-4
        ok = False
        for _ in range(8):
            dx = -np.linalg.solve(J.T @ J + lam * np.eye(len(x)), J.T @ r0); xn = np.clip(x + dx, LO, HI)
            if (res(xn) ** 2).sum() < (r0 ** 2).sum(): x = xn; lam = max(lam / 3, 1e-6); ok = True; break
            lam *= 4
        if not ok: break
    r = res(x); return x, float((r ** 2).sum())
def solve_L(W, x0, iters=60):
    E = bpy.data.objects['support_L']; tp = np.array(W @ S0.translation); tz = np.array((W.to_3x3() @ S0.to_3x3().col[2]))
    lo = np.array([-2.6, -2.6, -2.6, 0.0, -WL, -WL, -WL]); hi = -lo; hi[3] = 2.4
    def res(x):
        setpose('L', x); upd(); M = np.array(E.matrix_world)
        return np.concatenate([3.0 * (M[:3, 3] - tp), 0.15 * (M[:3, 2] - tz), 0.06 * x[4:7], coll('L', W)])
    best = None
    for s0 in range(3):
        rng = np.random.RandomState(10 + s0); x = np.array(x0, float) + rng.randn(7) * 0.3 * (s0 > 0); lam = 1e-2
        for it in range(iters):
            r0 = res(x); J = np.zeros((len(r0), 7))
            for i in range(7):
                d = np.zeros(7); d[i] = 1e-4; J[:, i] = (res(x + d) - r0) / 1e-4
            ok = False
            for _ in range(8):
                dx = -np.linalg.solve(J.T @ J + lam * np.eye(7), J.T @ r0); xn = np.clip(x + dx, lo, hi)
                if (res(xn) ** 2).sum() < (r0 ** 2).sum(): x = xn; lam = max(lam / 3, 1e-6); ok = True; break
                lam *= 4
            if not ok: break
        r = res(x); c = float((r ** 2).sum())
        if best is None or c < best[1]: best = (x.copy(), c)
    setpose('L', best[0]); upd(); return best[0], best[1]
def fit(psi_deg, yaw_deg, nstart=3):
    global CW
    psi = math.radians(psi_deg); torso.rotation_euler = (0, 0, psi); head.rotation_euler = (0, 0, -0.8 * psi); upd(); tb = torso_bvh(); best = None
    for s0 in range(nstart):
        rng = np.random.RandomState(s0); x0 = np.concatenate([np.array([-1.5, -0.4, 0.0, 1.1, 0.5, 0.5, -0.5]) + rng.randn(7) * 0.35 * (s0 > 0), [0, 0, 0, (0.0, 1.5, -1.5)[s0 % 3]]])
        x = x0
        for cw in (0.0, 1.0, 3.0, 8.0, 16.0):
            CW = cw; x, c = solve_R(psi, math.radians(yaw_deg), x, tb, iters=40)
        if best is None or c < best[1]: best = (x, c)
    x = best[0]; CW = 16.0; W = gun_world(x); xl, cl = solve_L(W, np.array([-1.3, 0.1, 0.3, 0.6, 0, 0.3, 0]))
    return x, xl, best[1], cl, W, tb
DG = None
def bvh_of(objs):
    V = []; F = []
    for o in objs:
        e = o.evaluated_get(DG); me = e.to_mesh(); M = e.matrix_world; off = len(V); V += [M @ v.co for v in me.vertices]
        me.calc_loop_triangles(); F += [tuple(off + i for i in t.vertices) for t in me.loop_triangles]; e.to_mesh_clear()
    return BVHTree.FromPolygons(V, F)
def inside(obj, tree):
    e = obj.evaluated_get(DG); me = e.to_mesh(); M = e.matrix_world; n = 0; dmax = 0.0
    for v in me.vertices:
        p = M @ v.co; loc, nor, idx, dist = tree.find_nearest(p, 0.03)
        if loc is not None and (p - loc).dot(nor) < -0.0005: n += 1; dmax = max(dmax, dist)
    e.to_mesh_clear(); return n, round(dmax * 1000, 1)
def penetration():
    global DG
    DG = bpy.context.evaluated_depsgraph_get(); gb = bvh_of(gun_objs); rep = {}
    for n in ('hand_R', 'hand_L', 'forearm_R', 'forearm_L', 'upperarm_R', 'upperarm_L', 'torso', 'head'): rep['inside_gun_' + n] = inside(bpy.data.objects[n], gb)
    rb = bvh_of([bpy.data.objects[n] for n in ('torso', 'head', 'upperarm_R', 'upperarm_L')]); n = 0; dm = 0.0
    for o in gun_objs:
        e = o.evaluated_get(DG); me = e.to_mesh(); M = e.matrix_world
        for v in me.vertices:
            p = M @ v.co; loc, nor, idx, dist = rb.find_nearest(p, 0.03)
            if loc is not None and (p - loc).dot(nor) < -0.0005: n += 1; dm = max(dm, dist)
        e.to_mesh_clear()
    rep['gun_verts_inside_torso_head_upperarm'] = [n, round(dm * 1000, 1)]; return rep
def pen_score(rep):
    return sum(w * rep['inside_gun_' + k][0] for k, w in (('hand_R', 3), ('hand_L', 3), ('forearm_R', 2), ('forearm_L', 2), ('upperarm_R', 1.5), ('upperarm_L', 1.5), ('torso', 1), ('head', 1))) + rep['gun_verts_inside_torso_head_upperarm'][0]
if __name__ == '__main__':
    cfgs = [(p_, y_) for p_ in [float(v) for v in os.environ.get('PSIS', '-40,-25,-10,5,20').split(',')] for y_ in [float(v) for v in os.environ.get('YAWS', '0,12,25').split(',')]]
    res = []; t0 = time.time()
    for psi, yaw in cfgs:
        x, xl, c, cl, W, tb = fit(psi, yaw); rep = penetration(); sc = pen_score(rep)
        Hg = bpy.data.objects['grip_R'].matrix_world
        res.append((sc + c * 100 + 2000 * (cl ** 0.5) / 3, psi, yaw, x, xl, rep, c, cl)); print(round(time.time() - t0), 'psi', psi, 'yaw', yaw, 'cost', round(c, 3), 'costL', round(cl, 3), 'pen', sc, rep, flush=True)
    res.sort(key=lambda r: r[0]); fin = []
    for r in res[:3]:
        psi, yaw = r[1], r[2]; x, xl, c, cl, W, tb = fit(psi, yaw, nstart=7); rep = penetration()
        s2 = pen_score(rep) + 2000 * (cl ** 0.5) / 3 + c * 100; fin.append((s2, psi, yaw, x, xl, rep, c, cl)); print('FINAL', psi, yaw, round(s2, 1), rep, flush=True)
    fin.sort(key=lambda r: r[0]); sc, psi, yaw, x, xl, rep, c, cl = fin[0]
    x, xl, c, cl, W, tb = fit(psi, yaw, nstart=7); rep = penetration()
    gpw = GP.matrix_world; E = bpy.data.objects['grip_R'].matrix_world
    ang = lambda a, b: round(math.degrees(math.acos(max(-1, min(1, a.normalized().dot(b.normalized()))))), 1)
    f = W.to_3x3() @ Vector((0, -1, 0)); out = {'tag': TAG, 'torso_yaw_deg': psi, 'gun_target_yaw_deg': yaw, 'gun_forward_world': [round(v, 3) for v in f], 'gun_yaw_deg_actual': round(math.degrees(math.atan2(f.x, -f.y)), 1), 'gun_pitch_deg': round(math.degrees(math.asin(f.z)), 1),
        'gun_pos': [round(v, 3) for v in W.translation], 'right_arm_angles_deg': [round(math.degrees(a), 1) for a in x[:7]], 'grip_offset_mm_xyz': [round(v * 1000, 1) for v in x[7:10]], 'grip_roll_deg': round(math.degrees(x[10]), 1),
        'left_arm_angles_deg': [round(math.degrees(a), 1) for a in xl], 'right_wrist_max_deg': round(math.degrees(float(np.max(np.abs(x[4:7])))), 1), 'wrist_limit_deg': 68.8, 'wrist_ratio': round(float(np.max(np.abs(x[4:7]))) / 1.2, 3),
        'left_wrist_max_deg': round(math.degrees(float(np.max(np.abs(xl[4:7])))), 1), 'support_L_err_mm': round(float((bpy.data.objects['support_L'].matrix_world.translation - (W @ S0.translation)).length) * 1000, 1),
        'support_L_axis_err_deg': ang(bpy.data.objects['support_L'].matrix_world.col[2].to_3d(), W.to_3x3() @ S0.to_3x3().col[2]),
        'butt_to_shoulder_m': round(float(((W @ BUTT) - bpy.data.objects['upperarm_R'].matrix_world.translation).length), 3), **rep,
        'hands_distance_m': round(float((bpy.data.objects['support_L'].matrix_world.translation - bpy.data.objects['grip_R'].matrix_world.translation).length), 3), 'all': [[round(r[0], 1), r[1], r[2]] for r in res]}
    json.dump(out, open(f'{B}/output/fit3_{TAG}{SUFX}.json', 'w'), indent=1, ensure_ascii=False); print(json.dumps(out, ensure_ascii=False))
    bpy.ops.wm.save_as_mainfile(filepath=f'{B}/output/robot_fit3_{TAG}{SUFX}.blend')
