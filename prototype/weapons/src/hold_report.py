"""最良解をBlenderのリグに適用し、実メッシュで貫通/接触を測り、blendを保存する。bpyenv/bin/python hold_report.py -- <tag> <sol.json> <out_suffix>"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from holdfit import *
from verify import verify
from verify3 import verify3
A = sys.argv[sys.argv.index('--') + 1:]; TAG, SOL = A[0], A[1]; SUF = A[2] if len(A) > 2 else ''
H = Hold(TAG, prune=False); x = np.array(json.load(open(SOL))['x']); c, rep = H.evaluate(x, True)
apply_to_blender(H.rig, H.rots)
Rg, pg = H.gun_world(x); M = np.eye(4); M[:3, :3] = Rg; M[:3, 3] = pg; H.root.matrix_world = Matrix(M.tolist()); bpy.context.view_layer.update()
gun = list(H.gunobjs.values()); v = verify3(gun, 0.04); v_old = verify(gun)
out = {'tag': TAG, 'cost': c, 'x': x.tolist(), 'names': NAMES, 'sim_report': rep, 'blender_verify': v, 'blender_verify_old_combinedBVH': v_old, 'gun_pos': pg.tolist(), 'gun_yaw_deg': round(math.degrees(x[3]), 1), 'gun_pitch_deg': round(math.degrees(x[4]), 1), 'torso_twist_deg': round(math.degrees(x[5]), 1),
       'wrist_deg_R': rep['info']['Right']['wrist_deg'], 'wrist_deg_L': rep['info']['Left']['wrist_deg'], 'reach_over_R_mm': round(rep['info']['Right']['over'] * 1000, 1), 'reach_over_L_mm': round(rep['info']['Left']['over'] * 1000, 1),
       'butt_gap_mm': round(rep['butt_gap'] * 1000, 1), 'butt_world': [round(float(a), 3) for a in rep['butt']], 'finger_gap_sim_mm': rep['gaps'], 'curl': rep['curl'],
       'palm_local_R': (H.pR0 + x[10:13]).tolist(), 'palm_local_L': (H.pL0 + x[18:21]).tolist(), 'hit_part': rep['hit'], 'parts': H.gpart}
json.dump(out, open(f'{W}/output/hold_report_{TAG}{SUF}.json', 'w'), indent=1, default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o))
bpy.ops.wm.save_as_mainfile(filepath=f'{W}/output/hold_{TAG}{SUF}.blend')
print(json.dumps({k: out[k] for k in ('cost', 'blender_verify', 'wrist_deg_R', 'wrist_deg_L', 'reach_over_R_mm', 'reach_over_L_mm', 'butt_gap_mm', 'gun_yaw_deg', 'torso_twist_deg')}, default=str))
