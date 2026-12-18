"""握りの設計探索(銃座標のみ): 手の枠(掌点P・向き)を振り、指が巻き付く度合いで評価。bpyenv/bin/python grip_design.py -- R|L <out.json>"""
import sys, json, math, itertools
sys.path.insert(0, '/home/user/m-file/prototype/weapons/src')
from pose_lib import *
A = sys.argv[sys.argv.index('--') + 1:]; SIDE = A[0]; OUTJ = A[1]
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=f'{W}/output/rifle_assault.glb'); bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
gt, gV, gF = union_vf([o for o in bpy.data.objects if o.type == 'MESH'], dg, 0.003); TRIG = np.array((0, -0.0495, 0.0132))
def sdf(p):
    loc, nor, k, dist = gt.find_nearest(Vector(p), 0.06)
    if loc is None: return 0.06
    return dist if (Vector(p) - loc).dot(nor) >= 0 else -dist
def flex_dir(a): return np.array((0, math.cos(a), math.sin(a)))
def chain(base, Ls, alphas):
    P = [np.array(base, float)]
    for L, a in zip(Ls, alphas): P.append(P[-1] + L * flex_dir(a))
    return P
def seg_pts(P, step=0.004):
    out = []
    for i in range(len(P) - 1):
        n = max(2, int(np.linalg.norm(P[i + 1] - P[i]) / step)); out += [P[i] + (P[i + 1] - P[i]) * k / n for k in range(n + 1)]
    return np.array(out)
def wd(Hw, C): return C @ Hw[:3, :3].T + Hw[:3, 3]
def worst(Hw, P, r): return min(sdf(p) for p in wd(Hw, seg_pts(P))) - r
FING = [('Index', 0.0295, (0.040, 0.029, 0.024), 0.0088), ('Middle', 0.0098, (0.044, 0.031, 0.026), 0.0088), ('Ring', -0.0098, (0.040, 0.029, 0.024), 0.0085), ('Pinky', -0.0295, (0.032, 0.023, 0.020), 0.0078)]
ts = 1 if SIDE == 'R' else -1; xc = 0.011 * ts
def evaluate(P, F):
    Hw = T4(F, P - F @ PO[SIDE]); lo, hi = palm_box(SIDE); pen = max(0, max(-sdf(p) for p in wd(Hw, box_samples(lo, hi, 6)))) * 1000
    if pen > 1.0: return None
    res = {}; score = 0
    for nm, xo, Ls, r in FING:
        base = np.array((xc + ts * xo, 0.106, 0.010)); tc = 0.0; ok = False
        if worst(Hw, chain(base, Ls, np.cumsum([0, 0, 0])), r) < -0.0004: res[nm] = -1; score -= 5; continue
        for t in np.arange(0.0, 1.5001, 0.04):
            if worst(Hw, chain(base, Ls, np.cumsum([t * 1.0, t * 0.95, t * 0.8])), r) < -0.0003: break
            tc = t
        res[nm] = round(float(tc), 2)
        if nm != 'Index': score += min(tc, 1.0) * 3
        elif SIDE == 'R':
            bd = 1.0
            for beta in (0.0, 0.3, -0.3, 0.6, -0.6):
                for rat in ((1.0, 0.95, 0.8), (0.5, 0.9, 0.9), (0.0, 1.0, 1.0), (0.3, 1.0, 0.7)):
                    for t in np.arange(0.2, 1.8001, 0.1):
                        P_ = chain(base, Ls, np.cumsum([t * q for q in rat]))
                        if beta: P_ = [base + Raxis((0, 1.0, 0), beta) @ (p - base) for p in P_]
                        if worst(Hw, P_, r) < -0.0003: continue
                        bd = min(bd, float(np.linalg.norm(wd(Hw, P_[-1:])[0] - TRIG)))
            res['idx_trig_mm'] = round(bd * 1000, 1); score += max(0, 0.08 - bd) * 60
    return pen, score, res, Hw
best = []
if SIDE == 'R':
    grid = itertools.product(np.arange(0.012, 0.062, 0.012), np.arange(-0.03, 0.021, 0.01), np.arange(-0.019, -0.0095, 0.0045), np.radians([-40, -25, -10, 5]), np.radians([-15, 0, 15]))
    u0 = np.array((0, -0.19, 0.9815))
    for py, pz, px, th, ph in grid:
        Z = Rx(th) @ Rz(ph) @ np.array((1.0, 0, 0)); X = Rx(th) @ u0; Y = np.cross(Z, X); Y /= np.linalg.norm(Y); X = np.cross(Y, Z); F = np.array([X, Y, Z]).T; P = np.array((px, py, pz))
        r = evaluate(P, F)
        if r: best.append((r[1] - r[0] * 0.5, P, F, r[0], r[2]))
else:
    grid = itertools.product(np.arange(-0.012, 0.036, 0.008), np.arange(-0.36, -0.24, 0.02), np.arange(0.0485, 0.0585, 0.005), np.radians([-30, -15, 0, 15, 30]), np.radians([-20, 0, 20]))
    for px, py, pz, th, ph in grid:
        Y = Rz(ph) @ Rx(th) @ np.array((-1.0, 0, 0)); Z = Rz(ph) @ Rx(th) @ np.array((0, 0, 1.0)); X = np.cross(Y, Z); F = np.array([X, Y, Z]).T; P = np.array((px, py, pz))
        r = evaluate(P, F)
        if r: best.append((r[1] - r[0] * 0.5, P, F, r[0], r[2]))
best.sort(key=lambda t: -t[0]); print(len(best))
for b in best[:8]: print(round(b[0], 2), b[1].round(4), b[2][:, 2].round(2), b[2][:, 1].round(2), round(b[3], 2), b[4], flush=True)
json.dump([dict(score=b[0], P=b[1].tolist(), F=b[2].tolist(), pen=b[3], t=b[4]) for b in best[:80]], open(OUTJ, 'w'), indent=1)
