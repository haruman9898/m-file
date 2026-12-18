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
def _gun_bvh_local():
    Gi = root.matrix_world.inverted(); V = []; F = []
    for o in bpy.data.objects:
        if o.type == 'MESH' and o.parent == root:
            M = Gi @ o.matrix_world; off = len(V); V += [M @ v.co for v in o.data.vertices]
            o.data.calc_loop_triangles(); F += [tuple(off + i for i in t_.vertices) for t_ in o.data.loop_triangles]
    return BVHTree.FromPolygons(V, F)
GBL = _gun_bvh_local()
STRIDE = int(os.environ.get('STRIDE', 12)); CW = float(os.environ.get('CW', 6.0)); MARG = 0.003
SAMPLES = {s: [(bpy.data.objects[f'{k}_{s}'], [v.co.copy() for v in bpy.data.objects[f'{k}_{s}'].data.vertices][::STRIDE]) for k in ('hand', 'forearm')] for s in ('R', 'L')}
def coll_res(side):
    Gi = root.matrix_world.inverted(); out = []
    for o, pts in SAMPLES[side]:
        M = Gi @ o.matrix_world
        for co in pts:
            q = M @ co; loc, nor, idx, dist = GBL.find_nearest(q, 0.04)
            if loc is None: out.append(0.0); continue
            sd = (q - loc).dot(nor); out.append(CW * max(0.0, MARG - sd) if sd < MARG else 0.0)
    return np.array(out)
PW = float(os.environ.get('PW', 3.0)); ZW = float(os.environ.get('ZW', 0.15)); YW = float(os.environ.get('YW', 0.15))
def solve(side, tgt_pt, tgt_Z, tgt_Y, wY, emp, x0):
    E = bpy.data.objects[emp]; tp = np.array(tgt_pt); tz = np.array(tgt_Z); ty = np.array(tgt_Y)
    WL = 1.08; lim_lo = np.array([-2.6, -2.6, -2.6, 0.0, -WL, -WL, -WL]); lim_hi = np.array([2.6, 2.6, 2.6, 2.4, WL, WL, WL])
    def res(x):
        setpose(side, x); M = np.array(E.matrix_world)
        r = [PW * (M[:3, 3] - tp), ZW * (M[:3, 2] - tz)]
        if wY > 0: r.append(wY * YW * (M[:3, 1] - ty))
        r.append(0.06 * x[4:7]); r.append(coll_res(side))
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
    r = res(x); setpose(side, x); return x, float(np.linalg.norm(r[:3])) / PW, float(np.linalg.norm(r[3:6]))
import time
gp = G['grip_R_point']; sp = G['support_L_point']
torso = bpy.data.objects['torso']; torso.rotation_mode = 'XYZ'; head = bpy.data.objects['head']; head.rotation_mode = 'XYZ'
def set_gun(pos, yaw):
    root.matrix_world = Matrix.Translation(pos) @ Matrix.Rotation(yaw, 4, 'Z'); bpy.context.view_layer.update()
def do_arms(psi, yaw, p0, off, iters=3, nstart=2):
    torso.rotation_euler = (0, 0, psi); head.rotation_euler = (0, 0, -0.8 * psi); bpy.context.view_layer.update()
    pos = Vector(p0); set_gun(pos, yaw); xr0 = np.array([0.4, 0.2, 0.0, 1.1, 0, 0, 0]); best = None
    for it in range(iters):
        M = gp.matrix_world; tgt = M.translation - M.col[2].to_3d() * off     # 掌が押す向きの逆(銃の外側)へ off だけ離す
        best = None
        for s0 in range(nstart):
            rng = np.random.RandomState(s0); x0 = xr0 + rng.randn(7) * 0.3 * (s0 > 0)
            x, pe, ae = solve('R', tgt, M.col[2][:3], M.col[1][:3], 1.0, 'grip_R', x0)
            if best is None or pe + ae < best[1] + best[2]: best = (x, pe, ae)
        xr0 = best[0]; setpose('R', best[0])
        err = bpy.data.objects['grip_R'].matrix_world.translation - tgt
        if err.length < 0.002: break
        pos = pos + err; set_gun(pos, yaw)
    sp_ = sp.matrix_world; bestL = None
    for s0 in range(2):
        rng = np.random.RandomState(10 + s0); x0 = np.array([0.4, -0.3, 0.0, 1.2, 0, 0, 0]) + rng.randn(7) * 0.3 * (s0 > 0)
        x, pe, ae = solve('L', sp_.translation, sp_.col[2][:3], sp_.col[1][:3], 0.0, 'support_L', x0)
        if bestL is None or pe + ae < bestL[1] + bestL[2]: bestL = (x, pe, ae)
    setpose('L', bestL[0])
    M = gp.matrix_world; tgt = M.translation - M.col[2].to_3d() * off
    pe_r = (bpy.data.objects['grip_R'].matrix_world.translation - tgt).length
    return best, bestL, pos, pe_r
dg = None
def bvh_of(objs):
    V = []; F = []
    for o in objs:
        e = o.evaluated_get(dg); me = e.to_mesh(); M = e.matrix_world; off = len(V); V += [M @ v.co for v in me.vertices]
        me.calc_loop_triangles(); F += [tuple(off + i for i in t.vertices) for t in me.loop_triangles]; e.to_mesh_clear()
    return BVHTree.FromPolygons(V, F)
def inside(obj, tree, bmin=None, bmax=None):
    e = obj.evaluated_get(dg); me = e.to_mesh(); M = e.matrix_world; n = 0; dmax = 0.0
    for v in me.vertices:
        p = M @ v.co
        if bmin is not None and (p.x < bmin.x or p.y < bmin.y or p.z < bmin.z or p.x > bmax.x or p.y > bmax.y or p.z > bmax.z): continue
        loc, nor, idx, dist = tree.find_nearest(p, 0.03)
        if loc is not None and (p - loc).dot(nor) < -0.0005: n += 1; dmax = max(dmax, dist)
    e.to_mesh_clear(); return n, round(dmax * 1000, 1)
def penetration():
    global dg
    dg = bpy.context.evaluated_depsgraph_get()
    gun_meshes = [o for o in bpy.data.objects if o.type == 'MESH' and o.parent == root]
    gb = bvh_of(gun_meshes)
    pts = [o.matrix_world @ v.co for o in gun_meshes for v in o.data.vertices]
    bmin = Vector((min(p.x for p in pts) - 0.03, min(p.y for p in pts) - 0.03, min(p.z for p in pts) - 0.03)); bmax = Vector((max(p.x for p in pts) + 0.03, max(p.y for p in pts) + 0.03, max(p.z for p in pts) + 0.03))
    rep = {}
    for n in ('hand_R', 'hand_L', 'forearm_R', 'forearm_L', 'upperarm_R', 'upperarm_L', 'torso', 'head'):
        rep['inside_gun_' + n] = inside(bpy.data.objects[n], gb, bmin, bmax)
    robot_meshes = [bpy.data.objects[n] for n in ('torso', 'head', 'upperarm_R', 'upperarm_L')]
    rb = bvh_of(robot_meshes); n = 0; dm = 0.0
    for o in gun_meshes:
        e = o.evaluated_get(dg); me = e.to_mesh(); M = e.matrix_world
        for v in me.vertices:
            p = M @ v.co; loc, nor, idx, dist = rb.find_nearest(p, 0.03)
            if loc is not None and (p - loc).dot(nor) < -0.0005: n += 1; dm = max(dm, dist)
        e.to_mesh_clear()
    rep['gun_verts_inside_torso_head_upperarm'] = [n, round(dm * 1000, 1)]
    return rep
def score_pen(rep):
    s = 0
    for k, w in (('hand_R', 3), ('hand_L', 3), ('forearm_R', 2), ('forearm_L', 2), ('upperarm_R', 1.5), ('upperarm_L', 1.5), ('torso', 1), ('head', 1)): s += w * rep['inside_gun_' + k][0]
    return s + rep['gun_verts_inside_torso_head_upperarm'][0]
def wmax(x): return float(np.max(np.abs(x[4:7])))
def axis_err_deg():
    E = bpy.data.objects['grip_R'].matrix_world; M = gp.matrix_world
    f = lambda a, b: math.degrees(math.acos(max(-1, min(1, a.normalized().dot(b.normalized())))))
    return round(f(E.col[2].to_3d(), M.col[2].to_3d()), 1), round(f(E.col[1].to_3d(), M.col[1].to_3d()), 1)
if __name__ == '__main__' and 'QUICK' in os.environ:
    psi, yaw = [float(v) for v in os.environ['QUICK'].split(',')]
    off = float(os.environ.get('OFF', 0.0)); R_, L_, pos, pe_r = do_arms(math.radians(psi), math.radians(yaw), (-0.196, -0.384, 1.499), off, iters=3, nstart=2)
    print('QUICKPEN', penetration(), 'errR', round(pe_r * 1000, 1))
    dg = bpy.context.evaluated_depsgraph_get(); Gi = root.matrix_world.inverted()
    for nm in ('hand_R', 'forearm_R', 'hand_L'):
        o = bpy.data.objects[nm]; M = Gi @ o.matrix_world; pts = []
        for v in o.data.vertices:
            q = M @ v.co; loc, nor, idx, dist = GBL.find_nearest(q, 0.04)
            if loc is not None and (q - loc).dot(nor) < -0.0005: pts.append(q)
        if pts: print('INSIDE', nm, len(pts), 'min', [round(min(p[i] for p in pts), 3) for i in range(3)], 'max', [round(max(p[i] for p in pts), 3) for i in range(3)])
    print('HANDLOCAL grip_R in gun-local', [round(x, 3) for x in (Gi @ bpy.data.objects['grip_R'].matrix_world.translation)], 'hand_R center', [round(x, 3) for x in (Gi @ bpy.data.objects['hand_R'].matrix_world.translation)])
    print('QUICK', os.environ['QUICK'], 'ZW', ZW, 'YW', YW, 'wrist', [round(math.degrees(a), 1) for a in R_[0][4:7]], 'arm', [round(math.degrees(a), 1) for a in R_[0][:4]], 'axis err Z,Y deg', axis_err_deg(), 'errL', round(L_[1] * 1000, 1)); sys.exit()
if __name__ == '__main__':
    mode = sys.argv[sys.argv.index('--') + 2] if len(sys.argv) > sys.argv.index('--') + 2 else 'search'
    PSIS = [20, 10, 0, -15, -30, -40]; YAWS = [-10, 0, 10, 25]; PXS = [(-0.196, -0.384), (-0.25, -0.34), (-0.30, -0.30)]; OFFS = [0.0, 0.015]
    LIM = 1.2 * 0.9
    cands = []; t0 = time.time()
    for psi in PSIS:
        for yaw in YAWS:
            for (px, py) in PXS:
                for off in OFFS:
                    R_, L_, pos, pe_r = do_arms(math.radians(psi), math.radians(yaw), (px, py, 1.499), off, iters=2, nstart=1)
                    wm = wmax(R_[0]); wl = wmax(L_[0]); cost = pe_r * 50 + L_[1] * 50 + max(0, wm - LIM) * 5 + max(0, wl - LIM) * 2
                    cands.append((cost, psi, yaw, (px, py), off, wm, wl, pe_r, L_[1])); print(round(time.time() - t0), 'psi', psi, 'yaw', yaw, 'p', (px, py), 'off', off, 'wristR', round(math.degrees(wm), 1), 'wristL', round(math.degrees(wl), 1), 'errR', round(pe_r * 1000, 1), 'errL', round(L_[1] * 1000, 1), flush=True)
    cands.sort(key=lambda c: c[0])
    json.dump([list(map(lambda v: v if not isinstance(v, tuple) else list(v), c)) for c in cands[:40]], open(f'{B}/output/fit2_cands_{TAG}.json', 'w'))
    top = cands[:8]; res = []
    for c in top:
        cost, psi, yaw, (px, py), off, *_ = c
        R_, L_, pos, pe_r = do_arms(math.radians(psi), math.radians(yaw), (px, py, 1.499), off, iters=4, nstart=2)
        rep = penetration(); sc = score_pen(rep) + max(0, wmax(R_[0]) - LIM) * 200 + pe_r * 2000 + L_[1] * 2000
        res.append((sc, c, rep, R_[0], L_[0], pos, pe_r, L_[1])); print('PEN', psi, yaw, (px, py), off, 'score', round(sc, 1), rep, flush=True)
    res.sort(key=lambda r: r[0]); sc, c, rep, xr, xl, pos, pe_r, pe_l = res[0]
    _, psi, yaw, (px, py), off, *_ = c
    R_, L_, pos, pe_r = do_arms(math.radians(psi), math.radians(yaw), (px, py, 1.499), off, iters=4, nstart=2); rep = penetration()
    out = {'tag': TAG, 'torso_yaw_deg': psi, 'gun_yaw_deg': yaw, 'start_xy': [px, py], 'grip_offset_mm': off * 1000, 'gun_pos': [round(v, 3) for v in pos],
           'right_arm_angles_deg': [round(math.degrees(a), 1) for a in R_[0]], 'left_arm_angles_deg': [round(math.degrees(a), 1) for a in L_[0]],
           'right_wrist_max_deg': round(math.degrees(wmax(R_[0])), 1), 'wrist_limit_deg': 68.8, 'wrist_ratio': round(wmax(R_[0]) / 1.2, 3), 'left_wrist_max_deg': round(math.degrees(wmax(L_[0])), 1),
           'grip_R_err_mm': round(pe_r * 1000, 2), 'support_L_err_mm': round(L_[1] * 1000, 2), **rep,
           'hands_distance_m': round(float((bpy.data.objects['support_L'].matrix_world.translation - bpy.data.objects['grip_R'].matrix_world.translation).length), 3), 'all_top': [[round(r[0], 1), r[1][1], r[1][2], list(r[1][3]), r[1][4]] for r in res]}
    json.dump(out, open(f'{B}/output/fit2_{TAG}.json', 'w'), indent=1, ensure_ascii=False); print(json.dumps(out, ensure_ascii=False))
    bpy.ops.wm.save_as_mainfile(filepath=f'{B}/output/robot_fit2_{TAG}.blend')
