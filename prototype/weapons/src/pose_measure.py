"""bpyenv/bin/python pose_measure.py -- <pose.blend> <out.json> : verify3 貫通(0.03/0.04/0.06)・銃→腕・腕→胴・指の接触・届き・手首/肘角度・銃尻の隙間"""
import sys, json, math
sys.path.insert(0, '/home/user/m-file/prototype/weapons/src')
from pose_lib import *
from verify3 import verify3, inside, union_tree
A = sys.argv[sys.argv.index('--') + 1:]; BL, OUTJ = A[:2]
bpy.ops.wm.open_mainfile(filepath=BL); O = bpy.data.objects; dg = bpy.context.evaluated_depsgraph_get()
root = [o for o in O if o.type == 'EMPTY' and o.name.startswith('rifle')][0]
def desc(o): return [o] + [c for ch in o.children for c in desc(ch)]
gun = [o for o in desc(root) if o.type == 'MESH']; res = {'gun_parts': len(gun)}
for rad in (0.03, 0.04, 0.06):
    v = verify3(gun, rad); res[f'verify3_r{rad}'] = {'pen': {k: list(x) for k, x in v['pen'].items()}, 'gun_in_body': list(v['gun_in_body']), 'fingers_mm': v['fingers']}
GV = []
for o in gun: GV += eval_mesh(o, dg)[0]
res['gun_in_arm'] = {}
for nm in ('hand_R', 'hand_L', 'forearm_R', 'forearm_L', 'upperarm_R', 'upperarm_L'):
    t = union_tree([O[nm]], dg, 0.004); n, dm, idx = inside(GV, t, 0.04); res['gun_in_arm'][nm] = [n, dm]
# 腕 -> 胴 (腕の頂点が 胴+バックパック+骨盤 の内側)
tt = union_tree([O[n] for n in ('torso', 'backpack', 'pelvis')], dg, 0.005); res['arm_in_torso'] = {}
for nm in ('upperarm_R', 'upperarm_L', 'forearm_R', 'forearm_L', 'hand_R', 'hand_L'):
    V = eval_mesh(O[nm], dg)[0]; n, dm, idx = inside(V, tt, 0.04); res['arm_in_torso'][nm] = [n, dm]
# 手 <- 頭 ・ 上腕-前腕 など
res['head_in_arm'] = {}
hv = eval_mesh(O['head'], dg)[0]
for nm in ('upperarm_R', 'forearm_R', 'hand_R', 'upperarm_L', 'forearm_L', 'hand_L'):
    t = union_tree([O[nm]], dg, 0.004); n, dm, idx = inside(hv, t, 0.04); res['head_in_arm'][nm] = [n, dm]
# 銃尻の隙間(胴・バックパック・右上腕まで最短)
bt = union_tree([O[n] for n in ('torso', 'backpack', 'upperarm_R')], dg, 0.004); st = [o for o in gun if o.name.startswith('stock')][0]; SV = eval_mesh(st, dg)[0]
gap = 1e9
for p in SV:
    if p.y < root.matrix_world.translation.y - 1e9: pass
    loc, nor, k, dist = bt.find_nearest(p, 0.1)
    if loc is not None: gap = min(gap, dist if (p - loc).dot(nor) >= 0 else -dist)
res['butt_gap_mm'] = round(gap * 1000, 1)
# 届き・角度(フレームjson)
fr = json.load(open(BL.replace('.blend', '_frames.json'))); res['arms'] = {}
for s in 'RL':
    a = fr['arms'][s]; E = np.array(a['E']); Wt = np.array(a['W']); F = np.array(a['F']); Ru = np.array(a['Ru']); Rf = np.array(a['Rf'])
    fdir = (Wt - E) / np.linalg.norm(Wt - E); bend = math.degrees(math.acos(max(-1, min(1, float(fdir @ F[:, 1])))))
    Y = np.array((0, 0, -1.0)); Z = np.array((1.0, 0, 0)) if s == 'R' else np.array((-1.0, 0, 0)); X = np.cross(Y, Z); C = np.array([X, Y, Z]).T
    Rw = (Rf @ C).T @ F; ea, eb, ec = euler_xyz(Rw)
    Rrel = Ru.T @ Rf; ba, bb, bc = euler_xyz(Rrel)
    restbend = math.degrees(math.acos(float(((W0[s] - E0[s]) / np.linalg.norm(W0[s] - E0[s])) @ Y)))
    # 肩: 上腕の振り上げ(静止ベクトルからの角度)
    sh = math.degrees(math.acos(max(-1, min(1, float(((E - S0[s]) / np.linalg.norm(E - S0[s])) @ ((E0[s] - S0[s]) / L1))))))
    res['arms'][s] = dict(reach_residual_mm=round(a['res'] * 1000, 2), shoulder_to_wrist_m=round(a['dist'], 3), max_reach_m=round(L1 + L2, 3), elbow_flex_deg=round(-math.degrees(ba), 1), elbow_offaxis_deg=[round(math.degrees(bb), 1), round(math.degrees(bc), 1)],
                          wrist_bend_deg=round(bend, 1), wrist_rest_bend_deg=round(restbend, 1), wrist_flex_deg=round(math.degrees(ea), 1), wrist_dev_deg=round(math.degrees(ec), 1), wrist_twist_deg=round(math.degrees(eb), 1), upperarm_swing_from_rest_deg=round(sh, 1))
json.dump(res, open(OUTJ, 'w'), indent=1); print(json.dumps(res)[:3000])
