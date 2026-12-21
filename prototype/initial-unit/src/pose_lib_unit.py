"""[初期機体(variant_master)用コピー: S0/E0/W0 を原画の関節位置に変更。元は prototype/weapons/src/pose_lib.py(未変更)] R14 にアサルトを構えさせる: 共通部(読込・剛体FK・2リンクIK・木構造)。bpyenv/bin/python から import。座標は『胴の静止座標(=R14元ファイルのワールド)』を基準にする。"""
import bpy, numpy as np, json, math, sys, os
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
SRC = '/home/user/m-file/prototype/weapons/src'; W = '/home/user/m-file/prototype/weapons'
sys.path.insert(0, SRC)
from verify import eval_mesh
def Rx(a): c, s = math.cos(a), math.sin(a); return np.array(((1, 0, 0), (0, c, -s), (0, s, c)))
def Ry(a): c, s = math.cos(a), math.sin(a); return np.array(((c, 0, s), (0, 1, 0), (-s, 0, c)))
def Rz(a): c, s = math.cos(a), math.sin(a); return np.array(((c, -s, 0), (s, c, 0), (0, 0, 1)))
def Raxis(ax, a):
    ax = np.asarray(ax, float); ax = ax / np.linalg.norm(ax); K = np.array(((0, -ax[2], ax[1]), (ax[2], 0, -ax[0]), (-ax[1], ax[0], 0))); return np.eye(3) + math.sin(a) * K + (1 - math.cos(a)) * K @ K
def rot_between(a, b):
    a = a / np.linalg.norm(a); b = b / np.linalg.norm(b); v = np.cross(a, b); c = float(a @ b)
    if c < -0.999999: return Raxis(np.cross(a, (1, 0, 0) if abs(a[0]) < .9 else (0, 1, 0)), math.pi)
    K = np.array(((0, -v[2], v[1]), (v[2], 0, -v[0]), (-v[1], v[0], 0))); return np.eye(3) + K + K @ K / (1 + c)
def T4(R, t): M = np.eye(4); M[:3, :3] = R; M[:3, 3] = t; return M
def about(p, R): """点pまわりの回転 R (x -> p + R(x-p))""" ; return T4(R, np.asarray(p) - R @ np.asarray(p))
def mnp(M): return np.array([[M[i][j] for j in range(4)] for i in range(4)])
def tomat(M): return Matrix([list(r) for r in M])
S0 = {'R': np.array((-0.285, 0.07, 1.58)), 'L': np.array((0.285, 0.07, 1.58))}
E0 = {'R': np.array((-0.336, 0.0, 1.29)), 'L': np.array((0.336, 0.0, 1.29))}
W0 = {'R': np.array((-0.413, -0.05, 1.005)), 'L': np.array((0.413, -0.05, 1.005))}
HP0 = np.array((0.0, -0.02, 1.76)); TP0 = np.array((0.0, 0.0, 1.28))
L1 = float(np.linalg.norm(E0['R'] - S0['R'])); L2 = float(np.linalg.norm(W0['R'] - E0['R']))
BUTT = np.array((0, 0.2213, 0.078))
def union_vf(objs, dg, vox):
    V = []; F = []
    for o in objs:
        v, f = eval_mesh(o, dg); k = len(V); V += [tuple(p) for p in v]; F += [tuple(i + k for i in t) for t in f]
    me = bpy.data.meshes.new('_u'); me.from_pydata(V, [], F); me.update(); ob = bpy.data.objects.new('_u', me); bpy.context.scene.collection.objects.link(ob)
    md = ob.modifiers.new('r', 'REMESH'); md.mode = 'VOXEL'; md.voxel_size = vox; md.adaptivity = 0.0
    bpy.context.view_layer.update(); dg2 = bpy.context.evaluated_depsgraph_get(); v, f = eval_mesh(ob, dg2)
    t = BVHTree.FromPolygons(v, f); bpy.data.objects.remove(ob, do_unlink=True); bpy.data.meshes.remove(me)
    return t, np.array([tuple(p) for p in v]), np.array(f)
def sample_area(V, F, n, rng):
    A = V[F]; ar = np.linalg.norm(np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]), axis=1); p = ar / ar.sum(); k = rng.choice(len(F), n, p=p)
    u = rng.random((n, 2)); m = u.sum(1) > 1; u[m] = 1 - u[m]; a = A[k]; return a[:, 0] + u[:, :1] * (a[:, 1] - a[:, 0]) + u[:, 1:] * (a[:, 2] - a[:, 0])
def inside_np(P, tree, rad=0.03, thr=0.0005):
    """P: Nx3 numpy。 戻り: (内側点数, 深さ[m]の配列)"""
    d = []
    for p in P:
        loc, nor, k, dist = tree.find_nearest(Vector(p), rad)
        if loc is not None and (Vector(p) - loc).dot(nor) < -thr: d.append(dist)
    return len(d), np.array(d)
def load_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=f'{W}/output/r14_copy/player_robot_copy.glb')
    robot = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=f'{W}/output/rifle_assault.glb')
    gun = [o for o in bpy.data.objects if o not in robot]
    return robot, gun
def solve_ik(side, Wt, phi, rho_u, rho_f, S=None):
    """肩S(胴座標)、手首目標Wt。戻り: Ru, Rf(world回転), E, 残差, 距離"""
    S = S0[side] if S is None else S; d = float(np.linalg.norm(Wt - S)); dd = min(max(d, abs(L1 - L2) + 1e-3), L1 + L2 - 1e-4)
    a = (L1 ** 2 - L2 ** 2 + dd ** 2) / (2 * dd); h = math.sqrt(max(L1 ** 2 - a ** 2, 0)); dr = (Wt - S) / d
    ref = np.array((0.0, 0, -1)) if True else None; n1 = ref - (ref @ dr) * dr
    if np.linalg.norm(n1) < 1e-6: n1 = np.array((1.0, 0, 0)) - (dr[0]) * dr
    n1 /= np.linalg.norm(n1); n2 = np.cross(dr, n1)
    E = S + a * dr + h * (math.cos(phi) * n1 + math.sin(phi) * n2)
    Ru = rot_between(E0[side] - S0[side], E - S); Ru = Raxis(E - S, rho_u) @ Ru
    Wp = E + (dd - 0) * 0  # placeholder
    wv = (Wt - E) if d <= L1 + L2 - 1e-4 else (dd * dr - (E - S))
    Rf = rot_between(W0[side] - E0[side], wv); Rf = Raxis(wv, rho_f) @ Rf
    Wact = E + Rf @ (W0[side] - E0[side])
    return Ru, Rf, E, float(np.linalg.norm(Wact - Wt)), d
def euler_xyz(R):
    a = math.atan2(-R[1, 2], R[2, 2]); b = math.asin(max(-1, min(1, R[0, 2]))); c = math.atan2(-R[0, 1], R[0, 0]); return a, b, c

PO = {'R': np.array((0.015, 0.05, 0.02)), 'L': np.array((-0.015, 0.05, 0.02))}   # 手首ピボット→掌点(手の正準座標: X=母指側(右手+X/左手-X), Y=指先, Z=掌の外向き)
def palm_box(s):
    xs = (-0.034, 0.056) if s == 'R' else (-0.056, 0.034); return np.array((xs[0], 0.03, -0.035)), np.array((xs[1], 0.108, 0.022))
def box_samples(lo, hi, n=7):
    g = [np.linspace(lo[i], hi[i], n) for i in range(3)]; P = np.array([(x, y, z) for x in g[0] for y in g[1] for z in g[2] if (x in (g[0][0], g[0][-1])) or (y in (g[1][0], g[1][-1])) or (z in (g[2][0], g[2][-1]))]); return P

def hand_frame_surface(side, gt):
    q = json.load(open(f'{W}/output/palm_axes_assault.json'))['Right' if side == 'R' else 'Left']; palm = np.array(q['palm']); A = np.array([q['X'], q['Y'], q['Z']]).T
    z = A[:, 2]; hit = gt.ray_cast(Vector(palm - z * 0.03), Vector(z), 0.14); h = None
    if hit[0] is not None: h = float((np.array(hit[0]) - palm) @ z)
    return (palm + z * h if (h is not None and -0.03 < h < 0.1) else palm + z * 0.03), A, h

def hand_frame_design(side, gt=None):
    """src/grip_design.py で銃形状から探索した握りの枠(掌点P=掌表面, F列=X(母指側),Y(指先),Z(掌の外向き))"""
    q = json.load(open(f'{W}/output/grip_frames_assault.json'))[side]; return np.array(q['P']), np.array(q['F']), None
