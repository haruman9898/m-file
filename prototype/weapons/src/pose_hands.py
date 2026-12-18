# pose_build.py から exec される: 握り手(掌ブロック+指+親指)を銃に接触するまで閉じて作る。変数: arms, hands, O, Ttorso, gun, mat, bmesh, bpy, np ほか
import time as _t
bpy.context.view_layer.update(); _dg = bpy.context.evaluated_depsgraph_get()
_gt, _gV, _gF = union_vf([o for o in gun if o.type == 'MESH'], _dg, 0.003)
TRIG = np.array(O['trigger_point'].matrix_world.translation)
def sdf(p):
    loc, nor, k, dist = _gt.find_nearest(Vector(p), 0.06)
    if loc is None: return 0.06
    return dist if (Vector(p) - loc).dot(nor) >= 0 else -dist
def chain(base, dirs_fn, Ls, alphas):
    """base(canonical) から各節の端点を返す。dirs_fn(alpha)->単位方向"""
    P = [np.array(base, float)]
    for L, a in zip(Ls, alphas): P.append(P[-1] + L * dirs_fn(a))
    return P
def flex_dir(a): return np.array((0, math.cos(a), math.sin(a)))
def seg_pts(P, step=0.003):
    out = []
    for i in range(len(P) - 1):
        n = max(2, int(np.linalg.norm(P[i + 1] - P[i]) / step)); out += [P[i] + (P[i + 1] - P[i]) * k / n for k in range(n + 1)]
    return np.array(out)
def world(Hw, C): return C @ Hw[:3, :3].T + Hw[:3, 3]
RAT = (1.0, 0.95, 0.8)
def alphas_of(t, rat=RAT): a = np.cumsum([t * r for r in rat]); return a
def collides(Hw, P, r, tol=0.0003, margin=0.0):
    W_ = world(Hw, seg_pts(P)); worst = min(sdf(p) for p in W_) - r; return worst < -tol + margin, worst
FING = [('Index', 0.0295, (0.040, 0.029, 0.024), 0.0088), ('Middle', 0.0098, (0.044, 0.031, 0.026), 0.0088), ('Ring', -0.0098, (0.040, 0.029, 0.024), 0.0085), ('Pinky', -0.0295, (0.032, 0.023, 0.020), 0.0078)]
hand_rep = {}
def add_cyl(bm, p0, p1, r, mi, gi, dl, seg=10):
    p0 = np.asarray(p0); p1 = np.asarray(p1); dv = p1 - p0; L = float(np.linalg.norm(dv))
    if L < 1e-6: return
    R = rot_between(np.array((0, 0, 1.0)), dv); M = T4(R, (p0 + p1) / 2)
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=L, matrix=tomat(M)); vs = res['verts']
    for v in vs:
        v[dl][gi] = 1.0
        for f in v.link_faces: f.material_index = mi
def add_sph(bm, p, r, mi, gi, dl):
    res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r, matrix=tomat(T4(np.eye(3), np.asarray(p)))); vs = res['verts']
    for v in vs:
        v[dl][gi] = 1.0
        for f in v.link_faces: f.material_index = mi
def add_box(bm, lo, hi, mi, gi, dl):
    c = (np.asarray(lo) + np.asarray(hi)) / 2; sz = np.asarray(hi) - np.asarray(lo)
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=tomat(T4(np.diag(sz), c))); vs = res['verts']
    for v in vs:
        v[dl][gi] = 1.0
        for f in v.link_faces: f.material_index = mi
for s in 'RL':
    ob = hands[s]; a = arms[s]; Hw = mnp(Ttorso) @ T4(a['F'], a['W']); ts = 1 if s == 'R' else -1; side = 'Right' if s == 'R' else 'Left'
    xc = 0.011 * ts; lo, hi = palm_box(s); rep = {}
    # --- palm 貫通(掌ブロック表面サンプル): 深さ
    pb = world(Hw, box_samples(lo, hi, 9)); pd = [-sdf(p) for p in pb]; rep['palm_pen_max_mm'] = round(max(0, max(pd)) * 1000, 1)
    fingers = {}
    for nm, xo, Ls, r in FING:
        base = np.array((xc + ts * xo, 0.106, 0.010)); best = None; fl = []
        tgrid = np.arange(0.0, 1.5001, 0.02); ok_prev = True; tc = None
        for t in tgrid:
            P = chain(base, flex_dir, Ls, alphas_of(t)); col, w = collides(Hw, P, r)
            if col: tc = t - 0.02 if t > 0 else 0.0; break
            tc = t
        # 指ごとに: 先端が掌側へ巻き込みすぎない上限
        t_use = max(tc, 0.0); P = chain(base, flex_dir, Ls, alphas_of(t_use)); col, w = collides(Hw, P, r)
        fingers[nm] = dict(t=round(float(t_use), 3), gap_mm=round(w * 1000, 2), base=base, Ls=Ls, r=r, collided_free=bool(tc >= 1.4999), P=P)
    # 人差し指: トリガーへ(先端が TRIG に最も近い非衝突の t)
    if s == 'R':
        nm, xo, Ls, r = FING[0]; base = fingers['Index']['base']; best = None
        for beta in (0.0, 0.2, 0.4, -0.2, -0.4, 0.6, -0.6):
          fd = (lambda a, b=beta: Raxis((0, 1.0, 0), b) @ flex_dir(a))
          for rat in ((1.0, 0.95, 0.8), (0.7, 1.0, 1.0), (0.5, 0.9, 0.9), (1.0, 0.5, 0.3), (0.3, 1.0, 0.7), (0.0, 1.0, 1.0)):
            for t in np.arange(0.0, 1.8001, 0.04):
                P = chain(base, fd, Ls, alphas_of(t, rat)); col, w = collides(Hw, P, r)
                if col: continue
                tip = world(Hw, P[-1:])[0]; dd = float(np.linalg.norm(tip - TRIG))
                if best is None or dd < best[0]: best = (dd, t, rat, w, P, beta)
        if best is None: best = (1.0, 0.0, RAT, -0.01, fingers['Index']['P'], 0.0)
        dd, t, rat, w, P, beta = best; fingers['Index'].update(t=round(float(t), 3), gap_mm=round(w * 1000, 2), P=P, rat=rat, beta=beta, trig_dist_mm=round(dd * 1000, 1)); rep['index_to_trigger_mm'] = round(dd * 1000, 1)
    # 親指: 根元から外向き前方へ、掌側へ巻く
    th_root = np.array((xc + ts * 0.062, 0.040, 0.000)); d0 = np.array((ts * 0.45, 0.80, 0.25)); d0 /= np.linalg.norm(d0); ax = np.cross(d0, np.array((0, 0, 1.0))); ax /= np.linalg.norm(ax)
    def th_chain(t, rat=(1.0, 0.9, 0.7), Ls=(0.036, 0.030, 0.026)):
        P = [th_root]; ang = 0.0
        for L, rr in zip(Ls, rat): ang += t * rr; P.append(P[-1] + L * (Raxis(ax, ang) @ d0))
        return P
    tcb = 0.0
    for t in np.arange(0.0, 1.5001, 0.02):
        col, w = collides(Hw, th_chain(t), 0.0095)
        if col: break
        tcb = t
    P = th_chain(tcb); col, w = collides(Hw, P, 0.0095); fingers['Thumb'] = dict(t=round(float(tcb), 3), gap_mm=round(w * 1000, 2), P=P, r=0.0095, base=th_root)
    # --- メッシュ追加
    me = ob.data; bm = bmesh.new(); bm.from_mesh(me); dl = bm.verts.layers.deform.verify()
    gidx = {}
    for nm in ('Index', 'Middle', 'Ring', 'Pinky', 'Thumb'): gidx[nm] = ob.vertex_groups.new(name=f'mixamorig:{side}Hand{nm}1').index
    gpalm = ob.vertex_groups.new(name=f'mixamorig:{side}Hand').index
    add_box(bm, lo, hi, 2, gpalm, dl); add_box(bm, (lo[0] + ts * 0.004 if ts > 0 else lo[0] + 0.004, 0.036, -0.043), (hi[0] - 0.004 if ts > 0 else hi[0] - 0.004, 0.100, -0.034), 1, gpalm, dl)
    for nm, f in fingers.items():
        P = f['P']; r = f['r']; gi = gidx[nm]
        for i in range(len(P) - 1): add_cyl(bm, P[i], P[i + 1], r, 3, gi, dl)
        for i in range(len(P)): add_sph(bm, P[i], r * (1.02 if i < len(P) - 1 else 0.92), 2 if i < len(P) - 1 else 3, gi, dl)
    bm.to_mesh(me); bm.free()
    for nm, f in fingers.items(): hand_rep[s + '_' + nm] = {k: v for k, v in f.items() if k in ('t', 'gap_mm', 'trig_dist_mm', 'collided_free', 'rat', 'beta')}
    hand_rep[s + '_palm'] = rep
print('HANDS', json.dumps(hand_rep, default=str))
