"""bpyenv/bin/python pose_search.py -- <iters> <restarts> <seed> <out.json>
R14(剛体)にアサルトを構えさせる姿勢探索。胴座標系で: 銃(位置/向き)・胴(yaw/lean)・頭・両腕(IK+elbow swivel/roll)・手の枠(掌基準のずれ)。"""
import sys, time, json, math, os
sys.path.insert(0, '/home/user/m-file/prototype/weapons/src')
from pose_lib import *
A = sys.argv[sys.argv.index('--') + 1:]; ITER = int(A[0]); NR = int(A[1]); SEED = int(A[2]); OUT = A[3]
robot, gun = load_scene(); dg = bpy.context.evaluated_depsgraph_get(); rng = np.random.default_rng(SEED)
PA = json.load(open(f'{W}/output/palm_axes_assault.json'))
def trees(names, vox):
    t, V, F = union_vf([bpy.data.objects[n] for n in names], dg, vox); return t, V, F
TR = {}
for key, names, vox in (('torso', ['torso', 'backpack', 'pelvis'], 0.006), ('head', ['head'], 0.005), ('upR', ['upperarm_R'], 0.005), ('upL', ['upperarm_L'], 0.005), ('foR', ['forearm_R'], 0.005), ('foL', ['forearm_L'], 0.005)):
    t, V, F = trees(names, vox); TR[key] = dict(t=t, V=V, F=F, S=sample_area(V, F, (3000 if key in ('foR','foL') else 900) if key not in ('torso',) else 1800, rng), lo=V.min(0) - 0.03, hi=V.max(0) + 0.03)
gt, gV, gF = union_vf([o for o in gun if o.type == 'MESH'], dg, 0.003); GS = sample_area(gV, gF, 5000, rng); fm = gV[gF].mean(1)[:, 1] > 0.185; GB = sample_area(gV, gF[fm], 400, rng)
print('trees ok', {k: len(v['V']) for k, v in TR.items()}, 'gun', len(gV), len(GS), len(GB), flush=True)
HF = {}
for _s in 'RL': HF[_s] = hand_frame_design(_s, gt); print('palm surface', _s, HF[_s][0].round(4), 'ray h', HF[_s][2], flush=True)
def hand_frame(side): return HF[side][0], HF[side][1]
NAMES = ['bx', 'by', 'bz', 'gy', 'gp', 'gr', 'yaw', 'lean', 'hp', 'hy', 'phiR', 'phiL', 'ruR', 'ruL', 'rfR', 'rfL'] + [f'{s}{k}' for s in 'RL' for k in ('dpx', 'dpy', 'dpz', 'd1', 'd2', 'd3')]
LO = np.array([-0.42, -0.34, 1.52, -0.3, -0.6, -0.4, -1.3, -0.2, -0.3, -0.5, -2.5, -2.5, -1.2, -1.2, -1.2, -1.2] + [-0.015] * 3 + [-0.3] * 3 + [-0.015] * 3 + [-0.3] * 3)
HI = np.array([-0.10, -0.15, 1.80, 1.1, 0.6, 0.4, 0.3, 0.5, 0.4, 0.5, 2.5, 2.5, 1.2, 1.2, 1.2, 1.2] + [0.015] * 3 + [0.3] * 3 + [0.015] * 3 + [0.3] * 3)
def derive(x):
    d = dict(zip(NAMES, x)); Rgl = Rz(d['gy']) @ Rx(d['gp']) @ Ry(d['gr']); Rt = Rz(d['yaw']) @ Rx(d['lean']); bl = np.array((d['bx'], d['by'], d['bz']))
    Rhw = Rx(d['hp']) @ Rz(d['hy']); Rh = Rt.T @ Rhw; out = dict(Rgl=Rgl, Rt=Rt, bl=bl, Rh=Rh, arms={})
    for s, ph, ru, rf in (('R', 'phiR', 'ruR', 'rfR'), ('L', 'phiL', 'ruL', 'rfL')):
        palm0, A0 = hand_frame(s); dp = np.array([d[s + 'dpx'], d[s + 'dpy'], d[s + 'dpz']]); Ad = A0 @ Rx(d[s + 'd1']) @ Ry(d[s + 'd2']) @ Rz(d[s + 'd3'])
        Pg = palm0 + A0 @ dp; P = bl + Rgl @ (Pg - BUTT); Fw = Rgl @ Ad; Wt = P - Fw @ PO[s]
        Ru, Rf, E, res, dist = solve_ik(s, Wt, d[ph], d[ru], d[rf]); out['arms'][s] = dict(P=P, F=Fw, W=Wt, Ru=Ru, Rf=Rf, E=E, res=res, dist=dist, Pg=Pg, Ag=Ad)
    return out
def canon_C(s):
    Y = np.array((0, 0, -1.0)); Z = np.array((1.0, 0, 0)) if s == 'R' else np.array((-1.0, 0, 0)); X = np.cross(Y, Z); return np.array([X, Y, Z]).T
def part_T(o):
    T = {'torso': np.eye(4), 'head': about(HP0, o['Rh'])}
    for s in 'RL':
        a = o['arms'][s]; T['up' + s] = T4(a['Ru'], a['W'] * 0 + (a['E'] - a['Ru'] @ E0[s]) * 0 + (S0[s] - a['Ru'] @ S0[s])); T['fo' + s] = T4(a['Rf'], a['E'] - a['Rf'] @ E0[s])
    return T
def cost(x, detail=False):
    o = derive(x); d = dict(zip(NAMES, x)); c = 0.0; info = {}
    T = part_T(o); Rgl, bl = o['Rgl'], o['bl']
    # 届き
    for s in 'RL':
        a = o['arms'][s]; ex = max(0, a['dist'] - 0.965 * (L1 + L2)); c += 3e4 * ex ** 2 + 3e4 * a['res'] ** 2; info['dist' + s] = round(a['dist'], 3)
        # 肘: forearm rel upperarm
        Rrel = a['Ru'].T @ a['Rf']; ea, eb, ec = euler_xyz(Rrel); flex = -ea
        c += 2.0 * max(0, -0.1 - flex) ** 2 * 10 + 2.0 * max(0, flex - 2.4) ** 2 * 10 + 6 * max(0, abs(eb) - 0.5) ** 2 + 6 * max(0, abs(ec) - 0.5) ** 2
        info['flex' + s] = round(math.degrees(flex), 1)
        # 手首(ねじり/偏位/屈曲の上限)
        Cc = canon_C(s); Rw = (a['Rf'] @ Cc).T @ a['F']; wa, wb, wc = euler_xyz(Rw)
        c += 6 * max(0, abs(wb) - 0.6) ** 2 + 4 * max(0, abs(wc) - 0.7) ** 2 + 4 * max(0, abs(wa) - 1.0) ** 2; info['wtwist' + s] = round(math.degrees(wb), 1)
        fdir = (a['W'] - a['E']) / np.linalg.norm(a['W'] - a['E']); bend = math.degrees(math.acos(max(-1, min(1, float(fdir @ a['F'][:, 1]))))); c += 0.05 * max(0, bend - 65) ** 2 / 10; info['bend' + s] = round(bend, 1)
        for nm in ('dpx', 'dpy', 'dpz'): c += 20 * (d[s + nm] / 0.03) ** 2 * 0.01
        for nm in ('d1', 'd2', 'd3'): c += 0.4 * (d[s + nm] / 0.3) ** 2
    # 向き(銃をワールドで水平・前向き)
    Wg = o['Rt'] @ Rgl; mz = Wg @ np.array((0, -1.0, 0)); up = Wg @ np.array((0, 0, 1.0)); c += 8 * (np.sum((mz - (0, -1, 0)) ** 2) + np.sum((up - (0, 0, 1)) ** 2)); info['gun_yaw'] = round(math.degrees(math.atan2(mz[0], -mz[1])), 1); info['gun_pitch'] = round(math.degrees(math.asin(max(-1, min(1, mz[2])))), 1)
    c += 0.3 * abs(d['yaw']) + 0.5 * abs(d['hp']) + 0.5 * abs(d['hy'])
    # 銃 → 各パーツ(胴座標へ)
    Q = bl + (np.vstack([GS, GB]) - BUTT) @ Rgl.T; pen = 0.0; npen = 0
    for key in ('torso', 'head', 'upR', 'upL', 'foR', 'foL'):
        Ti = np.linalg.inv(T[key]); X = Q @ Ti[:3, :3].T + Ti[:3, 3]; t = TR[key]; m = np.all((X > t['lo']) & (X < t['hi']), axis=1)
        if m.any():
            n, dep = inside_np(X[m], t['t'], thr=-0.0010); npen += n; pen += float(np.sum(dep) * 1000)
            if n: info['gun_in_' + key] = (n, round(float(dep.max()) * 1000, 1))
    c += 0.4 * pen + 0.1 * npen
    # 体 → 銃(銃座標へ)
    for key in ('torso', 'head', 'upR', 'upL', 'foR', 'foL'):
        P = TR[key]['S'] @ T[key][:3, :3].T + T[key][:3, 3]; G = (P - bl) @ Rgl + BUTT; m = np.all((G > gV.min(0) - 0.02) & (G < gV.max(0) + 0.02), axis=1)
        if m.any():
            n, dep = inside_np(G[m], gt, thr=-0.0010); c += 0.6 * float(np.sum(dep) * 1000) + 0.2 * n
            if n: info['body_in_gun_' + key] = (n, round(float(dep.max()) * 1000, 1))
    # 掌ブロック → 銃
    for s in 'RL':
        a = o['arms'][s]; lo, hi = palm_box(s); C = box_samples(lo, hi); Pw = C @ a['F'].T + a['W']; G = (Pw - bl) @ Rgl + BUTT; n, dep = inside_np(G, gt)
        c += 0.08 * float(np.sum(dep) * 1000) + 0.02 * n
        if n: info['palm_in_gun_' + s] = (n, round(float(dep.max()) * 1000, 1))
    # 腕 ↔ 胴
    for key in ('upR', 'upL', 'foR', 'foL'):
        P = TR[key]['S'] @ T[key][:3, :3].T + T[key][:3, 3]; m = np.all((P > TR['torso']['lo']) & (P < TR['torso']['hi']), axis=1)
        if m.any():
            n, dep = inside_np(P[m], TR['torso']['t']); c += 0.03 * float(np.sum(dep) * 1000) + 0.01 * n
            if n: info['arm_in_torso_' + key] = (n, round(float(dep.max()) * 1000, 1))
    # 銃尻の接触(胴・右上腕・バックパックまでの最短距離)
    QB = bl + (GB - BUTT) @ Rgl.T; gap = 1e9
    for key in ('torso', 'upR'):
        Ti = np.linalg.inv(T[key]); X = QB @ Ti[:3, :3].T + Ti[:3, 3]
        for p in X[::3]:
            loc, nor, k, dist = TR[key]['t'].find_nearest(Vector(p), 0.08)
            if loc is not None: gap = min(gap, dist if (Vector(p) - loc).dot(nor) >= 0 else -dist)
    gap = min(gap, 0.08); info['butt_gap_mm'] = round(gap * 1000, 1); c += 4e3 * max(0, gap - 0.003) ** 2 * 10
    return (c, info, o) if detail else c
def clipx(x): return np.minimum(np.maximum(x, LO), HI)
x0 = np.zeros(len(NAMES)); init = dict(bx=-0.26, by=-0.24, bz=1.64, gy=0.84, gp=-0.2, gr=0.0, yaw=-0.84, lean=0.23, hp=0.0, hy=0.0, phiR=0.0, phiL=0.0)
for k, v in init.items(): x0[NAMES.index(k)] = v
if os.environ.get('INIT'): x0 = np.array(json.load(open(os.environ['INIT']))['x'])
best = None; t0 = time.time(); SC = (HI - LO)
for r in range(NR):
    x = clipx(x0 + (rng.normal(0, 0.12, len(x0)) * SC * (0.5 if r else 0))); c = cost(x); s = 0.15
    for it in range(ITER):
        y = x.copy(); k = rng.choice(len(x), size=rng.integers(1, 4), replace=False); y[k] += rng.normal(0, s, len(k)) * SC[k] * 0.3; y = clipx(y); cy = cost(y)
        if cy < c: x, c = y, cy
        if it % 100 == 99: s = max(0.03, s * 0.9)
        if it % 200 == 0: print(r, it, round(c, 3), round(time.time() - t0), flush=True)
    c, info, o = cost(x, True); print('RESTART', r, round(c, 3), info, flush=True)
    if best is None or c < best[0]: best = (c, x.copy(), info); json.dump(dict(x=list(x), names=NAMES, cost=c, info=info), open(OUT, 'w'), indent=1)
print('BEST', best[0], best[2])
