"""構え姿勢v2：右肩にストックを当て、胴をひねった（ブレード）射撃姿勢。腕脚は解析IK、手は Grip シェイプキーで握り込み。銃は RightHand ボーンの子にする。
実行: bpyenv/bin/python aim_pose2.py -- <stageB_rigged.blend> <machine-gun.glb> <出力dir> [render 0/1]
出力: player-robot-rigged.glb（銃なし・Aポーズ）、player-robot-rigged-gun.glb（銃つき・Aim_Poseアクション）、aim renders、aim_report.json"""
import bpy, sys, os, math, json
import numpy as np
from mathutils import Vector, Matrix, Quaternion
A = sys.argv[sys.argv.index('--') + 1:]; STAGE, GUN, OUT = A[0], A[1], A[2]; DO_R = (A[3] == '1') if len(A) > 3 else True
os.makedirs(OUT, exist_ok=True); bpy.ops.wm.open_mainfile(filepath=STAGE); sc = bpy.context.scene; ao = bpy.data.objects['Armature']; P = 'mixamorig:'

def E(k, d): return float(os.environ.get(k, d))
LEAN = math.radians(E('LEAN', 12)); TW = math.radians(E('TW', -35)); HY = math.radians(E('HY', -12)); PROT = math.radians(E('PROT', 15))
GS = E('GS', .75); GLY = E('GLY', -.159); STO = Vector((E('SX', .02), E('SY', -.08), E('SZ', .09)))   # ストック端と右肩のオフセット
HEADP = math.radians(E('HEADP', 18)); HEADY = math.radians(E('HEADY', 0)); HEADR = math.radians(E('HEADR', -8)); DROP = E('DROP', .07); FW = E('FW', .2); FB = E('FB', .08)
CURL = math.radians(E('CURL', 100)); KZ = E('KZ', 1.03); RPOLE = Vector((E('RPX', -1), E('RPY', .2), E('RPZ', .5))); LPOLE = Vector((E('LPX', .3), E('LPY', .2), E('LPZ', -1)))
YAW = math.radians(E('YAW', 0)); PITCH = math.radians(E('PITCH', 0))
GRIP_R = Vector((E('RGX', 0), .231, E('RGZ', -.087))); GRIP_L = Vector((0, GLY, E('LGZ', -.075)))
def head(n): return Vector(ao.data.bones[P + n].head_local)
B = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))
def conj_local(R): return B.transposed() @ R @ B
def rot_between(a, b): return a.normalized().rotation_difference(b.normalized()).to_matrix()
def Rz(a): return Matrix.Rotation(a, 3, 'Z')
def Rx(a): return Matrix.Rotation(a, 3, 'X')
JTS = E('JTS', 1.0)
if JTS != 1.0:
    for _o in bpy.data.objects:
        if _o.type == 'MESH' and (_o.name.startswith('jt_elbow') or _o.name.startswith('jt_wrist')):
            _vs = _o.data.vertices; _c = sum((v.co for v in _vs), Vector()) / len(_vs)
            for v in _vs: v.co = _c + (v.co - _c) * JTS
rep = {}; rots = {}; ACHW = {}
Rhip = Rz(HY); Hoff = Vector((0, 0, -DROP)); hh = head('Hips')
def hp(p): return hh + Rhip @ (p - hh) + Hoff              # Hips が運ぶ点
piv = head('Spine') + Hoff; Rl = Rz(TW) @ Rx(LEAN)
def lean_pt(p): return piv + Rl @ ((p + Hoff) - piv) if False else piv + Rl @ (p - head('Spine'))
RCS = {1: Rz(-PROT), -1: Rz(PROT)}
def arm_root(sg, s):
    cp = lean_pt(head(sg + 'Shoulder')); return cp + RCS[s] @ (lean_pt(head(sg + 'Arm')) - cp)
SR = arm_root('Right', -1); SL = arm_root('Left', 1)
Rg = Rz(YAW) @ Rx(PITCH)
# ストック端：首と肩当ての間のくぼみ（x≈-0.14、鎖骨の高さ）。胸の装甲面にレイを当て、1cm手前に止める
from mathutils.bvhtree import BVHTree
_t = bpy.data.objects['torso']; _bt = BVHTree.FromPolygons([v.co[:] for v in _t.data.vertices], [p.vertices[:] for p in _t.data.polygons])
SXC, SZC = E('STX', -.14), SR.z + E('STZ', .06)
_o = head('Spine') + Rl.inverted() @ (Vector((SXC, -1.5, SZC)) - piv); _d = Rl.inverted() @ Vector((0, 1, 0))
_h = _bt.ray_cast(_o, _d)
_hit_w = piv + Rl @ (_h[0] - head('Spine')) if _h[0] is not None else Vector((SXC, SR.y, SZC))
STOCK = Vector((SXC, _hit_w.y - E('STG', .012), SZC)); rep['stock_ray_hit'] = _h[0] is not None
GPOS = STOCK - Rg @ Vector((0, .5 * GS, 0))
def gun_pt(lp): return GPOS + Rg @ (lp * GS)
rep['stock_end'] = [round(x, 3) for x in (GPOS + Rg @ Vector((0, .5 * GS, 0)))]; rep['right_shoulder'] = [round(x, 3) for x in SR]
def two_bone(S, E0, W0, target, pole, base_R, base_S0):
    L1 = (E0 - base_S0).length; L2 = (W0 - E0).length
    d = target - S; dist = min(d.length, L1 + L2 - 1e-4); dn = d.normalized()
    a = (L1 ** 2 - L2 ** 2 + dist ** 2) / (2 * dist); h = math.sqrt(max(L1 ** 2 - a ** 2, 0))
    pv = (pole - pole.dot(dn) * dn).normalized(); Ee = S + dn * a + pv * h; Wt = S + dn * dist
    Du = rot_between(base_R @ (E0 - base_S0), Ee - S) @ base_R
    Df = rot_between(Du @ (W0 - E0), Wt - Ee) @ Du
    return Du, Df, d.length - (L1 + L2), Ee
# ---------- 手の向き（指方向＋手のひら法線の2ベクトル） ----------
def hand_frame(f, n):
    f = f.normalized(); n = (n - n.dot(f) * f).normalized(); return Matrix((f, n, f.cross(n))).transposed()
PALM = {}
for sg, s in (('Left', 1), ('Right', -1)):
    f0 = Vector((.019 * s, -.022, -.12)).normalized(); n0 = Vector((-s, 0, 0)); PALM[s] = (f0, n0, hand_frame(f0, n0))
def hand_target(sg, s):
    if sg == 'Right' and E('RHN', 0): f = Rg @ Vector((E('RHFX', 0), E('RHFY', .15), -1)); n = Rg @ Vector((0, -1, 0)); gp = gun_pt(GRIP_R)   # ピストルグリップを手のひらで後ろから握る(手のひらが前方を向く)
    elif sg == 'Right': f = Rg @ Vector((0, E('RFY', .3), -1)); n = Rg @ Vector((1, -E('RNY', .3), E('RNZ', 0))); gp = gun_pt(GRIP_R)
    elif E('LMODE', 0) == 1: f = Rg @ Vector((0, -E('LFY', .4), -1)); n = Rg @ Vector((-1, 0, 0)); gp = gun_pt(Vector((E('LSX', .1), GLY, E('LGZ', -.03))))
    else: f = Rg @ Vector((0, -.8, -.6)); n = Rg @ Vector((.0, 0, 1)); gp = gun_pt(GRIP_L)
    f0, n0, M0 = PALM[s]; Mt = hand_frame(f, n); R = Mt @ M0.inverted()
    wrist = gp - R @ (f0 * E('PALMF', .10) + n0 * (E('PALMNR', E('PALMN', .03)) if sg == 'Right' else E('PALMN', .03)))
    return R, wrist
for sg, s in (('Left', 1), ('Right', -1)):
    Rc = RCS[s]; S = SL if s > 0 else SR; S0 = head(sg + 'Arm'); E0 = head(sg + 'ForeArm'); W0 = head(sg + 'Hand')
    Rh, wt = hand_target(sg, s); pole = LPOLE if s > 0 else RPOLE
    Du, Df, over, Ee = two_bone(S, E0, W0, wt, Vector((pole.x * (1 if s > 0 else 1), pole.y, pole.z)), Rc @ Rl, S0)
    _L1 = (E0 - S0).length; _L2 = (W0 - E0).length; _d = wt - S; ACHW[sg] = S + _d.normalized() * min(_d.length, _L1 + _L2 - 1e-4)   # 実際に届く手首位置(IKの切り詰め後)
    rots[sg + 'Shoulder'] = Rc @ Rl; rots[sg + 'Arm'] = Du; rots[sg + 'ForeArm'] = Df; rots[sg + 'Hand'] = Rh
    rep[sg + '_reach_over'] = round(over, 3); rep[sg + '_elbow'] = [round(x, 3) for x in Ee]; rep[sg + '_shoulder_z'] = round(S.z, 3); rep[sg + '_spine_xy'] = [round(x, 3) for x in lean_pt(head('Spine'))[:2]]; rep[sg + '_palm_target'] = [round(x, 3) for x in (gun_pt(GRIP_R) if sg == 'Right' else gun_pt(GRIP_L))]; rep[sg + '_wrist_target'] = [round(x, 3) for x in wt]
# ---------- 脚：足を前後にずらし、膝を曲げる（足は水平に保つ） ----------
for sg, s in (('Left', 1), ('Right', -1)):
    S0 = head(sg + 'UpLeg'); S = hp(S0); E0 = head(sg + 'Leg'); W0 = head(sg + 'Foot')
    tgt = Vector((W0.x * 1.0 + s * .02, W0.y + (-FW if s > 0 else FB), W0.z)); 
    Du, Df, over, Ee = two_bone(S, E0, W0, tgt, Vector((0, -1, 0)), Rhip, S0)
    rots[sg + 'UpLeg'] = Du; rots[sg + 'Leg'] = Df; rots[sg + 'Foot'] = Rhip; rep[sg + '_leg_over'] = round(over, 3)
FINGS = E('FINGS', 0)
if FINGS:   # 5本指：握る指(中・薬・小)と親指は手の局所Y軸まわりの曲げ(Gripと同じ軸)。右人差し指は FING=2 で引き金へ
    _A = [float(x) for x in os.environ.get('GA', '70,75,45').split(',')]; _T = [float(x) for x in os.environ.get('TA', '25,30,20').split(',')]; _AR = [float(x) for x in os.environ.get('GAR', os.environ.get('GA', '70,75,45')).split(',')]
    for sg, sgn in (('Left', 1), ('Right', -1)):
        Rh = rots[sg + 'Hand']
        for nm in ('Index', 'Middle', 'Ring', 'Pinky', 'Thumb'):
            if sg == 'Right' and nm == 'Index' and E('FING', 0) == 2: continue
            cum = 0
            for i in (1, 2, 3):
                cum += (_T if nm == 'Thumb' else (_AR if sg == 'Right' else _A))[i - 1]
                rots[sg + 'Hand' + nm + str(i)] = Rh @ Matrix.Rotation(sgn * math.radians(cum), 3, 'Y')
FING = E('FING', 0)
if FING:   # 右手の人差し指：引き金はマガジン/グリップに阻まれて届かないので、写真と同じ「指を伸ばして銃の側面に沿わせる」伸展ポーズ。
    # 指の向きを銃座標で直接指定(FDX:内向き, FDZ:上下, -Y=前方)。FB2/FB3: 第2/第3関節の追加曲げ[deg, 銃のX軸まわり。正=上へ]。
    if FING == 2:   # 引き金に指の腹を掛ける：手の局所Y軸まわりの曲げ(3節) + X軸まわりの振り(PHI)を格子探索
        Rh, wt = hand_target('Right', -1); wt = ACHW['Right']; W0 = head('RightHand'); J = [head('RightHandIndex%d' % i) for i in (1, 2, 3)]
        seg = [J[1] - J[0], J[2] - J[1], (J[2] - J[1]).normalized() * .030]; T = gun_pt(Vector((E('TRX', -.01) - E('TRO', .022), E('TRY', .2), E('TRZ', -.09)))); base = wt + Rh @ (J[0] - W0); best = None
        def Ry(a): return Matrix.Rotation(a, 3, 'Y')
        _fx = 'FA1' in os.environ
        for ph in ([int(E('FPH', 0))] if _fx else range(-90, 91, 10)):
            Rp = Matrix.Rotation(math.radians(ph), 3, 'X')
            for a1 in ([int(E('FA1', 0))] if _fx else range(0, int(E('FAMAX', 120)) + 1, 5)):
                for a2 in ([int(E('FA2', 0))] if _fx else range(0, 101, 5)):
                    for a3 in ([int(E('FA3', 0))] if _fx else range(0, 81, 5)):
                        c1 = -math.radians(a1); c2 = c1 - math.radians(a2); c3 = c2 - math.radians(a3)
                        tip = base + Rh @ Rp @ (Ry(c1) @ seg[0] + Ry(c2) @ seg[1] + Ry(c3) @ seg[2]); cost = (tip - T).length + 2e-4 * (a1 + a2 + a3) + 1e-4 * abs(ph)
                        if best is None or cost < best[0]: best = (cost, ph, a1, a2, a3, tip)
        _, ph, a1, a2, a3, tip = best; Rp = Matrix.Rotation(math.radians(ph), 3, 'X')
        for i, c in ((1, -math.radians(a1)), (2, -math.radians(a1 + a2)), (3, -math.radians(a1 + a2 + a3))): rots['RightHandIndex%d' % i] = Rh @ Rp @ Ry(c)
        rep['trigger_finger'] = [ph, a1, a2, a3]; rep['trigger_tip_err_m'] = round((tip - T).length, 4); rep['base_gun'] = [round(x, 3) for x in (Rg.inverted() @ (base - GPOS) / GS)]; TRIG_L = Rg.inverted() @ (tip - GPOS) / GS; TRIG_D = (Rg.inverted() @ (Rh @ Rp @ Ry(-math.radians(a1 + a2 + a3)) @ seg[2])).normalized(); rep['trigger_pad_gun'] = [round(x, 3) for x in TRIG_L]
    else:
      Rh, wt = hand_target('Right', -1); Dt = Rg @ Vector((E('FDX', .12), -1, E('FDZ', -.12))).normalized(); d0 = (head('RightHandIndex2') - head('RightHandIndex1')).normalized()
      Rb = rot_between(Rh @ d0, Dt) @ Rh; ax = Rg @ Vector((1, 0, 0))
      rots['RightHandIndex1'] = Rb
      rots['RightHandIndex2'] = Matrix.Rotation(math.radians(E('FB2', 0)), 3, ax) @ Rb
      rots['RightHandIndex3'] = Matrix.Rotation(math.radians(E('FB2', 0) + E('FB3', 0)), 3, ax) @ Rb
rots['Hips'] = Rhip; rots['Spine'] = Rl; rots['Spine1'] = Rl; rots['Spine2'] = Rl
rots['Neck'] = Rz(HEADY) @ Rx(HEADP) @ Matrix.Rotation(HEADR, 3, 'Y'); rots['Head'] = rots['Neck']
PAR = {'RightHandIndex1': 'RightHand', 'RightHandIndex2': 'RightHandIndex1', 'RightHandIndex3': 'RightHandIndex2', 'Hips': None, 'Spine': 'Hips', 'Spine1': 'Spine', 'Spine2': 'Spine1', 'Neck': 'Spine2', 'Head': 'Neck'}
for sg in ('Left', 'Right'):
    for nm in ('Index', 'Middle', 'Ring', 'Pinky', 'Thumb'):
        for i in (1, 2, 3): PAR[sg + 'Hand' + nm + str(i)] = sg + 'Hand' if i == 1 else sg + 'Hand' + nm + str(i - 1)
for sg in ('Left', 'Right'):
    PAR.update({sg + 'Shoulder': 'Spine2', sg + 'Arm': sg + 'Shoulder', sg + 'ForeArm': sg + 'Arm', sg + 'Hand': sg + 'ForeArm', sg + 'UpLeg': 'Hips', sg + 'Leg': sg + 'UpLeg', sg + 'Foot': sg + 'Leg'})
for pb in ao.pose.bones: pb.rotation_mode = 'QUATERNION'; pb.rotation_quaternion = (1, 0, 0, 0)
def apply_pose():
    for n, R in rots.items():
        par = PAR.get(n); Rp = rots[par] if par else Matrix.Identity(3); ao.pose.bones[P + n].rotation_quaternion = conj_local(Rp.inverted() @ R).to_quaternion()
    ao.pose.bones[P + 'Hips'].location = (0, DROP * -1, 0)     # ボーンのローカルY=ワールドZ
    bpy.context.view_layer.update()
apply_pose()
# ---------- Grip シェイプキー（指を握り込む）。手のひら側へ、指先ほど大きく曲げる ----------
for sg, s in ([] if E('FINGS', 0) else (('L', 1), ('R', -1))):
    o = bpy.data.objects['hand_' + sg]; vs = [v.co.copy() for v in o.data.vertices]
    lo = min(v.z for v in vs); near = [v for v in vs if abs(v.z - KZ) < .02] or vs; K = sum(near, Vector()) / len(near); K.z = KZ
    o.shape_key_add(name='Basis'); gk = o.shape_key_add(name='Grip')
    _fi = {vg.index for vg in o.vertex_groups if 'Index' in vg.name}; _skip = {v.index for v in o.data.vertices if any(g.group in _fi for g in v.groups)}
    for i, v in enumerate(vs):
        if i in _skip: continue
        d = max(0.0, KZ - v.z); t = min(1.0, d / .07); w = t * t * (3 - 2 * t)
        ang = CURL * w * s * 1.0
        if d > 0: gk.data[i].co = K + Matrix.Rotation(ang, 3, 'Y') @ (v - K)
    gk.value = 1.0
bpy.context.view_layer.update()
# ---------- 機関銃 ----------
bpy.ops.import_scene.gltf(filepath=GUN)
gun = [o for o in bpy.context.selected_objects if o.type == 'MESH'][0]; gun.name = 'machine_gun'
for o in list(bpy.data.objects):
    if o.type == 'EMPTY' and o.name != 'Armature' and o.children == (): bpy.data.objects.remove(o)
if E('DELUNDER', 0):   # バレル下に伸びていた板状部品(二脚・ガスチューブ等の下側パーツ)を除去：バレルより下(zmax<.03)で前部(ymin<-.27)の独立パーツ
    import bmesh
    _bm = bmesh.new(); _bm.from_mesh(gun.data); _seen = set(); _del = []
    for f in _bm.faces:
        if f.index in _seen: continue
        st = [f]; _seen.add(f.index); fs = []
        while st:
            c = st.pop(); fs.append(c)
            for e in c.edges:
                for nb in e.link_faces:
                    if nb.index not in _seen: _seen.add(nb.index); st.append(nb)
        vs = {v for f in fs for v in f.verts}
        if max(v.co.z for v in vs) < .03 and min(v.co.y for v in vs) < -.27 and max(v.co.x for v in vs) < .05: _del += fs
    _y0, _y1 = E('EY0', -.22), E('EY1', -.32)   # 引き伸ばし区間をまたぐ下側の長い面(ハンドガード下面〜マガジン下を結ぶ三角形)も除去
    for f in _bm.faces:
        ys = [v.co.y for v in f.verts]
        if max(ys) > _y0 and min(ys) < _y1 + .02 and f.calc_center_median().z < .03 and f not in _del: _del.append(f)
    bmesh.ops.delete(_bm, geom=_del, context='FACES'); _bm.to_mesh(gun.data); _bm.free(); rep['deleted_under_faces'] = len(_del)
SCOPE = E('SCOPE', 1.0); MAGS = E('MAGS', 1.0)   # スコープ・箱型マガジンの拡大(箱型/スコープを読みやすく)
if SCOPE != 1.0 or MAGS != 1.0:
    _vs = gun.data.vertices
    _sc = [v for v in _vs if v.co.z > .09 and -.12 < v.co.y < .15 and abs(v.co.x) < .13]
    _mg = [v for v in _vs if v.co.z < -.07 and -.105 < v.co.y < .15 and abs(v.co.x) > .0 and v.co.z > -.17]
    if SCOPE != 1.0 and _sc:
        c = sum((v.co for v in _sc), Vector()) / len(_sc); c.z = .09
        for v in _sc: v.co = c + (v.co - c) * SCOPE
    if MAGS != 1.0 and _mg:
        c = Vector((0, max(v.co.y for v in _mg), -.07))   # 後端上辺を基点に拡大＝前と下へだけ膨らむ（ピストルグリップ側へ出さない）
        for v in _mg: v.co = Vector((c.x + (v.co.x - c.x) * MAGS, c.y + (v.co.y - c.y) * (1 + (MAGS - 1) * .6), c.z + (v.co.z - c.z) * MAGS))
EXT = E('EXT', 0.0); EY0 = E('EY0', -.22); EY1 = E('EY1', -.32)   # 左手より前(-Y側)の区間だけ引き伸ばし、先端側をEXTだけ前へ
if EXT:
    for v in gun.data.vertices:
        t = min(1.0, max(0.0, (EY0 - v.co.y) / (EY0 - EY1))); t = t * t * (3 - 2 * t); v.co.y -= EXT * t
    BARR = E('BARR', 1.0)   # 延長後の先端側(バレル・マズル)の断面を太くする
    if BARR != 1.0:
        for v in gun.data.vertices:
            if v.co.y < EY1 - EXT + .02: v.co.x = .005 + (v.co.x - .005) * BARR; v.co.z = .03 + (v.co.z - .03) * BARR
    gun.data.update()

HG = E('HG', 0.0)   # 1: 延長区間にハンドガード(スロット付き四角チューブ＋トップレール)を追加
if HG:
    import bmesh
    def _mat(n, c, met, rough):
        m = bpy.data.materials.new(n); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
        b.inputs['Base Color'].default_value = c; b.inputs['Metallic'].default_value = met; b.inputs['Roughness'].default_value = rough; return m
    gun.data.materials.append(_mat('hg_metal', (.035, .037, .04, 1), .8, .42)); gun.data.materials.append(_mat('hg_dark', (.015, .015, .017, 1), .6, .5))
    i_m, i_d = len(gun.data.materials) - 2, len(gun.data.materials) - 1
    y0 = E('HGY0', -.27); y1 = max(y0 - E('HGL', .5), -(.5 + EXT) + E('HGM', .14)); cx, cz, w, h = .005, .03, E('HGW', .06), E('HGH', .055)   # 半幅/半高
    bm = bmesh.new()
    def box(x0, x1, ya, yb, z0, z1, mi, bev=0.0):
        r = bmesh.ops.create_cube(bm, size=1.0); vs = r['verts']
        for v in vs: v.co = ((x0 + x1) / 2 + v.co.x * (x1 - x0), (ya + yb) / 2 + v.co.y * (yb - ya), (z0 + z1) / 2 + v.co.z * (z1 - z0))
        fs = list({f for v in vs for f in v.link_faces})
        for f in fs: f.material_index = mi
        if bev:
            ed = list({e for f in fs for e in f.edges}); bmesh.ops.bevel(bm, geom=ed, offset=bev, segments=1, affect='EDGES')
            for f in bm.faces:
                if all(v in vs or True for v in f.verts) and f.material_index == 0 and False: pass
        return vs
    box(cx - w, cx + w, y1, y0, cz - h, cz + h, i_m, .008)                       # 本体
    box(cx - .025, cx + .025, y1, y0, cz + h, cz + h + .012, i_m)                   # トップレール
    n = int(abs(y1 - y0) / .03)
    for k in range(n): ya = y0 - .012 - k * .03; box(cx - .021, cx + .021, ya - .012, ya, cz + h + .011, cz + h + .016, i_d)   # レールの溝
    for k in range(int(abs(y1 - y0) / .05) - 1):                                  # 側面スロット(両側＋下面)
        ya = y0 - .02 - k * .05
        for sx in (-1, 1): box(cx + sx * (w - .002) - (0 if sx > 0 else .004), cx + sx * (w + .002) + (.004 if sx > 0 else 0), ya - .032, ya, cz - .022, cz + .022, i_d)
        box(cx - .018, cx + .018, ya - .032, ya, cz - h - .004, cz - h + .002, i_d)
    if E('FG', 0):   # 縦型フォアグリップ（左手が握る）。位置は左手の把持点(LSX, GLY, LGZ)に合わせる
        fx, fy, fz = E('LSX', .02), GLY, E('LGZ', -.1); zt = cz - h + .01; zb = fz - .05
        r = bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=.028, radius2=.03, depth=zt - zb)
        for v in r['verts']: v.co = (fx + v.co.x, fy + v.co.y, (zt + zb) / 2 + v.co.z)
        for f in {f for v in r['verts'] for f in v.link_faces}: f.material_index = i_m
        for k in range(4):   # 滑り止めリング
            zz = zb + .018 + k * .026
            rr = bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=.0325, radius2=.0325, depth=.008)
            for v in rr['verts']: v.co = (fx + v.co.x, fy + v.co.y, zz + v.co.z)
            for f in {f for v in rr['verts'] for f in v.link_faces}: f.material_index = i_d
        box(fx - .04, fx + .04, fy - .05, fy + .05, cz - h - .006, cz - h + .012, i_m, .006)   # 取付ベース
        box(fx - .03, fx + .03, fy - .03, fy + .03, zb - .012, zb, i_m, .006)                    # 下端キャップ
    # 銃口側の端面キャップ(バレルを通す)と先端リング
    box(cx - w - .005, cx + w + .005, y1 - .014, y1, cz - h - .005, cz + h + .005, i_m, .004)
    me = bpy.data.meshes.new('hg'); bm.to_mesh(me); bm.free()
    old = bpy.data.objects.new('hg_tmp', me); bpy.context.collection.objects.link(old); bpy.ops.object.select_all(action='DESELECT'); old.select_set(True); gun.select_set(True); bpy.context.view_layer.objects.active = gun; bpy.ops.object.join()
    gun.data.update()
if FING == 2 and E('TRIG', 1):   # 引き金パドル＋支持アーム(銃の外側に張り出した機械式トリガー)。指の腹が当たる位置に置く
    import bmesh
    _bm = bmesh.new(); _bm.from_mesh(gun.data); P0 = Vector(TRIG_L) + TRIG_D * .012
    _bm.faces.ensure_lookup_table(); _ul = _bm.loops.layers.uv.active; _uv0 = _bm.faces[len(_bm.faces) // 2].loops[0][_ul].uv.copy() if _ul else None
    def _cube(c, sx, sy, sz):
        r = bmesh.ops.create_cube(_bm, size=1.0); vs = r['verts']
        if _ul:
            for f in {f for v in vs for f in v.link_faces}:
                for l in f.loops: l[_ul].uv = _uv0
        for v in vs: v.co = Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz)) + c
    T0 = Vector((E('TRX', .01), E('TRY', .18), E('TRZ', -.075))); zr = -.03; zb = T0.z - .035; yf = E('GYF', .155); yb = E('GYB', .205)     # 受け側下面(zr)〜下端(zb)、ガード前端=マガジン後面、後端=グリップ前面
    _cube(Vector((T0.x, T0.y, (zr + zb) / 2 + .01)), .012, .012, abs(zr - zb) - .02)                                   # 引き金ブレード(受けから吊り下がる)
    _cube(Vector((T0.x, yf, (zr + zb) / 2)), .014, .010, abs(zr - zb)); _cube(Vector((T0.x, yb, (zr + zb) / 2)), .014, .010, abs(zr - zb)); _cube(Vector((T0.x, (yf + yb) / 2, zb)), .014, abs(yb - yf) + .01, .010)   # ガード
    _bm.to_mesh(gun.data); _bm.free(); gun.data.update(); rep['trigger_added'] = [round(x, 3) for x in P0]
gun.parent = None; gun.matrix_world = Matrix.Translation(GPOS) @ Rg.to_4x4() @ Matrix.Diagonal((GS, GS, GS, 1))
KEEPMAT = E('KEEPMAT', 0)
for m in ([] if KEEPMAT else gun.data.materials):
    if m and m.use_nodes:
        for n in m.node_tree.nodes:
            if n.type == 'BSDF_PRINCIPLED': n.inputs['Metallic'].default_value = .3; n.inputs['Roughness'].default_value = .6
mw = gun.matrix_world.copy(); gun.parent = ao; gun.parent_type = 'BONE'; gun.parent_bone = P + 'RightHand'
bpy.context.view_layer.update(); pbm = ao.matrix_world @ ao.pose.bones[P + 'RightHand'].matrix
gun.matrix_parent_inverse = pbm.inverted(); gun.matrix_world = mw
from mathutils.bvhtree import BVHTree
_gv = gun.evaluated_get(bpy.context.evaluated_depsgraph_get()); _gm = _gv.to_mesh(); _gm.transform(_gv.matrix_world)
_gt = BVHTree.FromPolygons([v.co[:] for v in _gm.vertices], [p.vertices[:] for p in _gm.polygons]); _gv.to_mesh_clear()
for _sg in ('Left', 'Right'):
    _loc, _n, _i, _d = _gt.find_nearest(Vector(rep[_sg + '_palm_target'])); rep[_sg + '_palm_to_gun_surface_m'] = round(_d, 3)
if E('DIST', 0):   # 指(第2/3節)から銃表面までの最短距離[m]を実測(評価用)
    _dg = bpy.context.evaluated_depsgraph_get(); rep['dist'] = {}
    for _sd in ('R', 'L'):
        _o = bpy.data.objects['hand_' + _sd]; _e = _o.evaluated_get(_dg); _m = _e.to_mesh(); _m.transform(_e.matrix_world)
        for _fn in ('Index', 'Middle', 'Ring', 'Pinky', 'Thumb'):
            _ids = [v.index for v in _o.data.vertices for gg in v.groups if _o.vertex_groups[gg.group].name.endswith(_fn + '3') or _o.vertex_groups[gg.group].name.endswith(_fn + '2')]
            if _ids: rep['dist'][_sd + _fn] = round(min(_gt.find_nearest(_m.vertices[i].co)[3] for i in _ids), 4)
        _e.to_mesh_clear()
# ---------- Aim_Pose アクション ----------
bpy.context.view_layer.objects.active = ao; bpy.ops.object.mode_set(mode='POSE')
act = bpy.data.actions.new('Aim_Pose'); ao.animation_data_create(); ao.animation_data.action = act
for pb in ao.pose.bones: pb.keyframe_insert('rotation_quaternion', frame=1)
ao.pose.bones[P + 'Hips'].keyframe_insert('location', frame=1)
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
    if (not KEEPMAT) and m.use_nodes and m.name == 'Material_0':   # TRELLISの元素材：metallicFactor省略(=1.0)で暗くなっていた → 非金属・粗め
        for n in m.node_tree.nodes:
            if n.type == 'BSDF_PRINCIPLED': n.inputs['Metallic'].default_value = 0.0; n.inputs['Roughness'].default_value = .8
EXP = dict(export_format='GLB', export_skins=True, export_image_format='JPEG', export_jpeg_quality=92)
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, 'player-robot-rigged-gun.glb'), export_animations=True, export_animation_mode='ACTIONS', export_rest_position_armature=False, export_current_frame=True, **EXP)
# 銃なし・Aポーズ（rest）
bpy.data.objects.remove(gun); ao.animation_data.action = None
for sg in 'LR':
    if bpy.data.objects['hand_' + sg].data.shape_keys: bpy.data.objects['hand_' + sg].data.shape_keys.key_blocks['Grip'].value = 0.0
for pb in ao.pose.bones: pb.rotation_quaternion = (1, 0, 0, 0)
ao.pose.bones[P + 'Hips'].location = (0, 0, 0)
bpy.context.view_layer.update()
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, 'player-robot-rigged.glb'), export_animations=False, **EXP)
print('EXPORTED')
