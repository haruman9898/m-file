import os
"""構え探索の本体。bpyenv/bin/python holdfit.py -- <tag> <seconds> <seed> [init.json]"""
import sys, os, math, json, time, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rigfit import *
W = '/home/user/m-file/prototype/weapons'
FING = ('Index', 'Middle', 'Ring', 'Pinky', 'Thumb')
ANG = {'Index': (72, 53, 22), 'Middle': (72, 53, 22), 'Ring': (72, 53, 22), 'Pinky': (72, 53, 22), 'Thumb': (25, 30, 20)}
def surf_samples(verts, tris, W_, spacing, rng, cap=40000):
    """三角形面積に比例して面上の点・法線(・スキン重み)をサンプルする"""
    a, b, c = verts[tris[:, 0]], verts[tris[:, 1]], verts[tris[:, 2]]; nrm = np.cross(b - a, c - a); area = 0.5 * np.linalg.norm(nrm, axis=1); nn = nrm / np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
    cnt = np.minimum(np.ceil(area / spacing ** 2).astype(int), 400); cnt = np.maximum(cnt, 1)
    if cnt.sum() > cap: cnt = np.maximum(1, (cnt * cap / cnt.sum()).astype(int))
    ti = np.repeat(np.arange(len(tris)), cnt); u = rng.random((len(ti), 2)); f = u.sum(1) > 1; u[f] = 1 - u[f]
    pts = a[ti] + (b[ti] - a[ti]) * u[:, :1] + (c[ti] - a[ti]) * u[:, 1:]
    out = [pts, nn[ti], ti]
    if W_ is not None:
        w = W_[tris[ti, 0]] * (1 - u.sum(1, keepdims=True)) + W_[tris[ti, 1]] * u[:, :1] + W_[tris[ti, 2]] * u[:, 1:]; out.append(w)
    return out
def nearest(Pq, Sp, Sn, crop=0.05):
    if len(Pq) == 0: return np.zeros(0), np.zeros(0), np.zeros(0, int)
    lo = Pq.min(0) - crop; hi = Pq.max(0) + crop; m = np.all((Sp >= lo) & (Sp <= hi), axis=1); idx = np.nonzero(m)[0]
    if len(idx) == 0: return np.full(len(Pq), 9.0), np.ones(len(Pq)), np.full(len(Pq), -1)
    S = Sp[idx]; s2 = (S * S).sum(1); d = np.empty(len(Pq)); j = np.empty(len(Pq), int)
    for s0 in range(0, len(Pq), 400):
        q = Pq[s0:s0 + 400]; D = (q * q).sum(1)[:, None] + s2[None, :] - 2.0 * (q @ S.T); jj = D.argmin(1); j[s0:s0 + 400] = jj; d[s0:s0 + 400] = np.sqrt(np.maximum(D[np.arange(len(q)), jj], 0))
    k = idx[j]; sd = ((Pq - Sp[k]) * Sn[k]).sum(1); return d, sd, k
class Hold:
    def __init__(self, tag, rigglb=f'{W}/rig/player-robot-rigged.glb', gunblend=None, prune=True):
        self.tag = tag; rng = np.random.default_rng(1); self.rig = rig = Rig(rigglb, prune); self.rng = rng
        # 銃 (別ファイルから読み込み、メッシュはローカル座標)
        gb = gunblend or f'{W}/output/rifle_{tag}.blend'
        with bpy.data.libraries.load(gb) as (src, dst): dst.objects = list(src.objects)
        self.gunobjs = {}; self.empt = {}; self.root = None
        for o in dst.objects:
            if o is None: continue
            bpy.context.scene.collection.objects.link(o)
            if o.type == 'MESH': self.gunobjs[o.name] = o
            elif o.type == 'EMPTY': self.empt[o.name] = o
        bpy.context.view_layer.update()
        self.root = [o for o in bpy.data.objects if o.name.startswith('rifle_')][0]
        Gs = []; Gn = []; Gp = []; names = list(self.gunobjs); self.gpart = names
        for pi, n in enumerate(names):
            o = self.gunobjs[n]; M = np.array(self.root.matrix_world.inverted() @ o.matrix_world); co = np.array([tuple(v.co) for v in o.data.vertices]) @ M[:3, :3].T + M[:3, 3]
            o.data.calc_loop_triangles(); tr = np.array([t.vertices[:] for t in o.data.loop_triangles]); pts, nn, ti = surf_samples(co, tr, None, 0.006, rng, cap=2500)[:3]
            nn = nn @ M[:3, :3].T * 1.0; Gs.append(pts); Gn.append(nn); Gp.append(np.full(len(pts), pi))
        self.GS = np.vstack(Gs); self.GN = np.vstack(Gn); self.GP = np.concatenate(Gp)
        if os.environ.get('UNION', '1') == '1':   # R4: 全部品の和集合をボクセルリメッシュした閉曲面からサンプル(重なり部品の内部面で内外が狂うのを避ける)
            VV = []; FF = []
            for n in names:
                o = self.gunobjs[n]; M = np.array(self.root.matrix_world.inverted() @ o.matrix_world); co = np.array([tuple(v.co) for v in o.data.vertices]) @ M[:3, :3].T + M[:3, 3]
                o.data.calc_loop_triangles(); k = len(VV); VV += [tuple(p) for p in co]; FF += [tuple(i + k for i in t.vertices) for t in o.data.loop_triangles]
            me = bpy.data.meshes.new('_u'); me.from_pydata(VV, [], FF); me.update(); ob = bpy.data.objects.new('_u', me); bpy.context.scene.collection.objects.link(ob)
            md = ob.modifiers.new('r', 'REMESH'); md.mode = 'VOXEL'; md.voxel_size = 0.0025; md.adaptivity = 0.0; bpy.context.view_layer.update()
            ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()); em = ev.to_mesh(); uv = np.array([tuple(v.co) for v in em.vertices]); em.calc_loop_triangles(); ut = np.array([t.vertices[:] for t in em.loop_triangles]); ev.to_mesh_clear()
            bpy.data.objects.remove(ob, do_unlink=True)
            a_, b_, c_ = uv[ut[:, 0]], uv[ut[:, 1]], uv[ut[:, 2]]; nr_ = np.cross(b_ - a_, c_ - a_); ar_ = 0.5 * np.linalg.norm(nr_, axis=1); nsm = int(min(6000, ar_.sum() / float(os.environ.get('SPAC', 0.007)) ** 2))
            ti = rng.choice(len(ut), nsm, p=ar_ / ar_.sum()); u_ = rng.random((nsm, 2)); f_ = u_.sum(1) > 1; u_[f_] = 1 - u_[f_]
            pts = a_[ti] + (b_[ti] - a_[ti]) * u_[:, :1] + (c_[ti] - a_[ti]) * u_[:, 1:]; nn = nr_[ti] / np.maximum(np.linalg.norm(nr_[ti], axis=1, keepdims=True), 1e-12)
            d_, sd_, kk = nearest(pts, self.GS, self.GN, 0.05); lab = np.where(kk >= 0, self.GP[np.maximum(kk, 0)], 0)
            self.GS_old = (self.GS, self.GN, self.GP); self.GS = pts; self.GN = nn; self.GP = lab
        self.trig_part = names.index('trigger') if 'trigger' in names else -1
        # 銃上の目標点(ローカル)
        def loc(nm): return np.array((self.root.matrix_world.inverted() @ self.empt[nm].matrix_world).translation)
        self.pR0 = loc('align_ref_R'); self.pL0 = loc('align_ref_L'); self.pL0 = self.pL0.copy(); self.pL0[1] = float(os.environ.get('SUPY', self.pL0[1])); self.muz = loc('muzzle'); self.opt = loc('optic')
        self.butt = np.array((0, self.GS[:, 1].max(), float(self.GS[self.GS[:, 1] > self.GS[:, 1].max() - 0.02][:, 2].mean())))
        # 体: トルソー/バックパック/頭のサンプル
        self.body = {}
        for n in ('torso', 'backpack', 'head', 'upperarm_R', 'upperarm_L'):
            m = rig.mesh[n]; pts, nn, ti, w = surf_samples(m['co'], m['tris'], m['W'], 0.01, rng, cap=9000); self.body[n] = (pts, nn, w)
        self.fv = {}
        for sd_ in ('Right', 'Left'):
            ho = 'hand_R' if sd_ == 'Right' else 'hand_L'; Wm = rig.mesh[ho]['W']; ix = {g: [rig.idx[sd_ + 'Hand' + g + str(i)] for i in (1, 2, 3)] for g in FING}
            d = {}
            for g in FING: tot = Wm[:, ix[g]].sum(1); d[g] = np.nonzero(tot > 0.5)[0]
            self.fv[sd_] = d
        self.rest_palm = {s: rig.head[rig.idx[s + 'Hand']] + 0.5 * (rig.head[rig.idx[s + 'HandMiddle1']] - rig.head[rig.idx[s + 'Hand']]) for s in ('Right', 'Left')}
        self.LIM = float(os.environ.get('LIMF', 0.9)) * 1.2
    # --------------------------------------------------------------
    def gun_world(self, x):
        Rg = Rz(x[3]) @ Rx(x[4]); return Rg, self.pg_cur
    def pose(self, x):
        """x → rots(absolute), 補助情報"""
        rig = self.rig; Rl = Rz(x[5]) @ Rx(x[6]); info = {}
        rots = {'Spine': Rl, 'Spine1': Rl, 'Spine2': Rl, 'Neck': Rz(x[8]) @ Rx(x[9]), 'Head': Rz(x[8]) @ Rx(x[9])}
        rots['RightShoulder'] = Rz(x[7]) @ Rl; rots['LeftShoulder'] = Rz(-x[7]) @ Rl
        R0, pos0 = rig.fk(rots)
        # 銃尻: 胸の装甲面を前から(+Y方向へ)レイ → 右肩の高さ + STZ に、面から STG 手前
        pts, nn, w = self.body['torso']; T0 = pos0 - np.einsum('bij,bj->bi', R0, rig.head); bw = np.einsum('vb,bij->vij', w, R0); P2 = np.einsum('vij,vj->vi', bw, pts) + w @ T0
        Sz = pos0[rig.idx['RightArm']][2] + x[2]; m = (np.abs(P2[:, 0] - x[0]) < 0.025) & (np.abs(P2[:, 2] - Sz) < 0.025)
        yh = P2[m, 1].min() if m.any() else pos0[rig.idx['RightArm']][1] - 0.2
        btgt = np.array((x[0], yh - x[1], Sz)); Rg = Rz(x[3]) @ Rx(x[4]); self.pg_cur = pg = btgt - Rg @ self.butt
        for side, o in (('Right', 10), ('Left', 18)):
            base = self.pR0 if side == 'Right' else self.pL0
            cg = pg + Rg @ (base + np.asarray(x[o:o + 3]))                       # 掌の目標(世界)
            canon = Rx(-math.pi / 2) if side == 'Right' else Ry(math.pi / 2)
            Rh = Rg @ canon @ (Rx(x[o + 3]) @ Ry(x[o + 4]) @ Rz(x[o + 5]))
            Wt = cg - Rh @ (self.rest_palm[side] - rig.head[rig.idx[side + 'Hand']])
            iS = rig.idx[side + 'Arm']; S = pos0[iS]; S0 = rig.head[iS]; E0 = rig.head[rig.idx[side + 'ForeArm']]; W0 = rig.head[rig.idx[side + 'Hand']]
            L1 = np.linalg.norm(E0 - S0); L2 = np.linalg.norm(W0 - E0); d = Wt - S; dist = np.linalg.norm(d); dd = min(dist, L1 + L2 - 1e-4); dn = d / dist
            a = (L1 ** 2 - L2 ** 2 + dd ** 2) / (2 * dd); h = math.sqrt(max(L1 ** 2 - a ** 2, 0)); pole = np.array((0, 0, -1.0)); pv = pole - pole @ dn * dn; pv /= np.linalg.norm(pv)
            pv = Raxis(dn, x[o + 6]) @ pv; Ee = S + dn * a + pv * h; Wt2 = S + dn * dd
            Rsh = rots[side + 'Shoulder']; Du = rot_between(Rsh @ (E0 - S0), Ee - S) @ Rsh; Df = rot_between(Du @ (W0 - E0), Wt2 - Ee) @ Du; Df = Raxis(Wt2 - Ee, x[o + 7]) @ Df
            rots[side + 'Arm'] = Du; rots[side + 'ForeArm'] = Df; rots[side + 'Hand'] = Rh
            rel = Df.T @ Rh; ang = np.array(rel_euler(rel)); info[side] = dict(over=dist - (L1 + L2), wrist=ang, cg=cg, Rh=Rh, Wt=Wt, shoulder=S)
        return rots, info
    def finger_chain(self, side, g, rots, c):
        rig = self.rig; Rh = rots[side + 'Hand']; sg = -1 if side == 'Right' else 1; cum = 0; out = {}
        for i in (1, 2, 3):
            cum += ANG[g][i - 1] * c; out[side + 'Hand' + g + str(i)] = Rh @ Ry(sg * math.radians(cum))
        return out
    def close_fingers(self, side, rots, fixed=None, margin=0.0012):
        rig = self.rig; ho = 'hand_R' if side == 'Right' else 'hand_L'; Rg, pg = self.gun_world(self.x); GSw = self.GSw; GNw = self.GNw
        cs = {}; gaps = {}; hit = {}
        ctr = self.info_cur[side]['cg']; mk = np.linalg.norm(GSw - ctr, axis=1) < 0.25; GSl = GSw[mk]; GNl = GNw[mk]; GPl = self.GP[mk]
        for g in FING:
            vi = self.fv[side][g]
            if len(vi) == 0: continue
            vi = vi[::3]
            def gap(c):
                r2 = dict(rots); r2.update(self.finger_chain(side, g, rots, c)); R, pos = rig.fk(r2); P_ = rig.skin(ho, R, pos, vi)
                d, sd, k = nearest(P_, GSl, GNl, 0.06); gg = np.where(sd < 0, -d, d); j = gg.argmin(); return gg[j], (GPl[k[j]] if k[j] >= 0 else -1)
            g0, p0 = gap(0.0)
            if g0 <= margin: cs[g] = 0.0; gaps[g] = g0; hit[g] = int(p0); continue
            lo, hi = 0.0, None
            for c in np.arange(0.2, 1.41, 0.2):
                gc, pc = gap(c)
                if gc <= margin: hi = c; break
                lo = c
            if hi is None: cs[g] = 1.4; gaps[g] = gc; hit[g] = int(pc); continue
            for _ in range(3):
                mid = 0.5 * (lo + hi); gm, pm = gap(mid)
                if gm <= margin: hi = mid
                else: lo = mid
            gf, pf = gap(lo); cs[g] = lo; gaps[g] = gf; hit[g] = int(pf)    # 接触の手前(貫通なし側)で止める
        for g, c in cs.items(): rots.update(self.finger_chain(side, g, rots, c))
        return cs, gaps, hit
    def evaluate(self, x, full=False):
        self.x = x = np.asarray(x, float); rots, info = self.pose(x); rig = self.rig; Rg, pg = self.gun_world(x)
        self.GSw = self.GS @ Rg.T + pg; self.GNw = self.GN @ Rg.T
        cost = 0.0; rep = {'sides': {}}
        for side in ('Right', 'Left'):
            i = info[side]; cost += 2500 * max(0, i["over"] - 0.001); cost += 30 * np.sum(np.maximum(0, np.abs(i['wrist']) - self.LIM) ** 2) * 10
        self.info_cur = info; cs = {}; gaps = {}; hit = {}
        for side in ('Right', 'Left'):
            c_, g_, h_ = self.close_fingers(side, rots); cs[side] = c_; gaps[side] = g_; hit[side] = h_
        R, pos = rig.fk(rots); self.R, self.pos, self.rots = R, pos, rots
        # 接触
        for side in ('Right', 'Left'):
            for g, v in gaps[side].items():
                tgt = 0.004 if g != 'Thumb' else 0.010
                if side == 'Right' and g == 'Pinky': tgt = float(os.environ.get('PINT', 0.012))
                if g == 'Thumb' and 'THT' in os.environ: tgt = float(os.environ['THT'])
                w = 160 if g != 'Thumb' else float(os.environ.get('THW', 50))
                cost += w * max(0, v - tgt) + 400 * max(0, -v - 0.001)
        if self.trig_part >= 0: cost += 40 * (0 if hit['Right'].get('Index', -1) == self.trig_part else 1)
        # 貫通: 手・前腕・上腕・頭 vs 銃
        pen = {}
        for nm in (('hand_R', 'hand_L', 'forearm_R', 'forearm_L', 'upperarm_R', 'upperarm_L', 'head', 'torso') if full else ('hand_R', 'hand_L', 'forearm_R', 'forearm_L', 'upperarm_R', 'upperarm_L')):
            P_ = rig.skin(nm, R, pos); st = 2 if nm in ('torso', 'head') else (1 if full or not nm.startswith(('upper', 'fore')) else 2)
            d, sd, k = nearest(P_[::st], self.GSw, self.GNw, 0.08); ins = (sd < -0.0004) & (d < 0.08); pen[nm] = (int(ins.sum() * st), float(d[ins].max()) if ins.any() else 0.0)
            w = (2200 if nm.startswith('hand') else 1500) * float(os.environ.get('PENW', 1))
            cost += w * float(np.sum(np.where(ins, d, 0))) / max(1, st) * st * 0.1 + (6 if nm.startswith('hand') else 3) * ins.sum() * st / 10
        rep['pen'] = pen
        # 銃(サンプル)が胴・頭に入る / 銃尻の位置
        bp = pg + Rg @ self.butt; sub = np.nonzero(self.GS[:, 1] > self.butt[1] - 0.30)[0][::2]; Ps = self.GSw[sub]; bd = {}
        for n in ('torso', 'backpack', 'head', 'upperarm_R', 'upperarm_L'):
            pts, nn, w = self.body[n]; Bm = rig.mesh[n]['W']; Rr = np.einsum('vb,bij->vij', w, R); T = pos - np.einsum('bij,bj->bi', R, rig.head)
            wp = np.einsum('vij,vj->vi', Rr, pts) + w @ T if False else None
            bw = np.einsum('vb,bij->vij', w, R); P2 = np.einsum('vij,vj->vi', bw, pts) + w @ T; N2 = np.einsum('vij,vj->vi', bw, nn)
            d, sd, k = nearest(Ps, P2, N2, 0.04); ins = (sd < -0.001) & (d < 0.04); bd[n] = (int(ins.sum()) * 2, float(d[ins].max()) if ins.any() else 0.0); cost += 600 * float(os.environ.get('GBW', 1)) * float(np.sum(np.where(ins, d, 0))) * 0.5
            if n == 'torso':
                d1, sd1, k1 = nearest(bp[None, :], P2, N2, 0.2); gapb = float(sd1[0]) if d1[0] < 0.2 else 0.2; rep['butt_gap'] = gapb; rep['butt'] = bp
                cost += 250 * float(os.environ.get('GAPW', 1)) * abs(gapb - 0.004) if gapb > 0.012 or gapb < 0 else 0
        rep['gun_in_body'] = bd
        # 銃尻の高さ・左右(右肩のくぼみ)
        S_R = info['Right']['shoulder']; cost += 40 * max(0, abs(bp[2] - (S_R[2] - 0.06)) - 0.07) + 40 * max(0, abs(bp[0] + 0.17) - 0.07)
        # 向き: 銃は前を向く(ヨー±20度、ピッチ±6度)
        cost += 15 * max(0, abs(x[3]) - 0.35) + 30 * max(0, abs(x[4]) - 0.1)
        rep.update(dict(info={s: dict(over=float(info[s]['over']), wrist_deg=[round(math.degrees(a), 1) for a in info[s]['wrist']]) for s in info}, curl={s: {g: round(float(c), 2) for g, c in cs[s].items()} for s in cs}, gaps={s: {g: round(float(v) * 1000, 1) for g, v in gaps[s].items()} for s in gaps}, hit=hit))
        self.last = rep
        return cost if not full else (cost, rep)
def rel_euler(M):
    """XYZ オイラー(行列 = Rx(a) Ry(b) Rz(c))"""
    b = math.asin(max(-1, min(1, M[0, 2]))); 
    if abs(math.cos(b)) > 1e-6: a = math.atan2(-M[1, 2], M[2, 2]); c = math.atan2(-M[0, 1], M[0, 0])
    else: a = math.atan2(M[2, 1], M[1, 1]); c = 0.0
    return a, b, c
NAMES = ['gx', 'gy', 'gz', 'yaw', 'pitch', 'TW', 'LEAN', 'PROT', 'HY', 'HP'] + [f'R{k}' for k in ('cx', 'cy', 'cz', 'e1', 'e2', 'e3', 'sw', 'tw')] + [f'L{k}' for k in ('cx', 'cy', 'cz', 'e1', 'e2', 'e3', 'sw', 'tw')]
LO = np.array([-0.35, -0.03, -0.2, -0.5, -0.2, -1.0, -0.1, -0.1, -0.5, -0.2] + [-0.08, -0.08, -0.08, -1.2, -1.2, -1.2, -1.5, -1.2] * 2)
HI = np.array([-0.02, 0.08, 0.12, 0.5, 0.2, 0.0, 0.3, 0.3, 0.5, 0.5] + [0.08, 0.08, 0.08, 1.2, 1.2, 1.2, 1.5, 1.2] * 2)
if 'LYHI' in os.environ: HI[19] = float(os.environ['LYHI'])
STEP = np.array([0.02, 0.008, 0.02, 0.05, 0.03, 0.06, 0.04, 0.03, 0.06, 0.05] + [0.008, 0.008, 0.008, 0.12, 0.12, 0.12, 0.2, 0.12] * 2)
def climb(H, x0, seconds, seed, log=None):
    rng = random.Random(seed); best = np.array(x0, float); bc = H.evaluate(best); t0 = time.time(); it = 0; sc = 1.0
    while time.time() - t0 < seconds:
        it += 1; x = best.copy(); k = rng.choice([1, 2, 3, 4, 6]); 
        for j in rng.sample(range(len(x)), k): x[j] += rng.gauss(0, 1) * STEP[j] * sc
        x = np.clip(x, LO, HI); c = H.evaluate(x)
        if c < bc: best, bc = x, c
        if it % 60 == 0:
            sc = max(0.25, sc * 0.93) if it % 120 else sc
            if log: print(round(time.time() - t0), it, round(bc, 2), flush=True)
    return best, bc
