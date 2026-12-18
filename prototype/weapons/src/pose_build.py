"""bpyenv/bin/python pose_build.py -- <params.json> <out_prefix>  : 探索結果から R14(コピー)+アサルト+握り手を組み立てて blend/glb を出力。"""
import sys, json, math, os
sys.path.insert(0, '/home/user/m-file/prototype/weapons/src')
from pose_lib import *
import bmesh
A = sys.argv[sys.argv.index('--') + 1:]; PJ = A[0]; OUTP = A[1]; PSI_FRAC = float(os.environ.get('PSI', 0.4))
# --- 探索側と同じ導出
import importlib.util
PAj = json.load(open(f'{W}/output/palm_axes_assault.json'))
P = json.load(open(PJ)); d = dict(zip(P['names'], P['x']))
for _s in 'RL':
    for _k, _v in zip(('dpx', 'dpy', 'dpz'), [float(v) for v in os.environ.get('DP' + _s, '0,0,0').split(',')]): d[_s + _k] = d[_s + _k] + _v
HF = {}
def hand_frame(side): return HF[side][0], HF[side][1]
Rgl = Rz(d['gy']) @ Rx(d['gp']) @ Ry(d['gr']); Rt = Rz(d['yaw']) @ Rx(d['lean']); bl = np.array((d['bx'], d['by'], d['bz'])); Rhw = Rx(d['hp']) @ Rz(d['hy']); Rh = Rt.T @ Rhw
robot, gun = load_scene(); bpy.context.view_layer.update(); _dg0 = bpy.context.evaluated_depsgraph_get()
_gt0, _, _ = union_vf([o for o in gun if o.type == 'MESH'], _dg0, 0.003)
for _s in 'RL': HF[_s] = hand_frame_design(_s, _gt0)
arms = {}
for s, ph, ru, rf in (('R', 'phiR', 'ruR', 'rfR'), ('L', 'phiL', 'ruL', 'rfL')):
    palm0, A0 = hand_frame(s); dp = np.array([d[s + 'dpx'], d[s + 'dpy'], d[s + 'dpz']]); Ad = A0 @ Rx(d[s + 'd1']) @ Ry(d[s + 'd2']) @ Rz(d[s + 'd3'])
    Pg = palm0 + A0 @ dp; Pp = bl + Rgl @ (Pg - BUTT); Fw = Rgl @ Ad; Wt = Pp - Fw @ PO[s]
    Ru, Rf, E, res, dist = solve_ik(s, Wt, d[ph], d[ru], d[rf]); arms[s] = dict(P=Pp, F=Fw, W=Wt, Ru=Ru, Rf=Rf, E=E, res=res, dist=dist, Pg=Pg, Ag=Ad)
psi = d['yaw'] * PSI_FRAC; Ttorso = about(TP0, Rt); Tpelv = about(np.zeros(3), Rz(psi))
O = bpy.data.objects
names = [o.name for o in robot]; M0 = {n: mnp(O[n].matrix_world) for n in names}; PAR = {n: (O[n].parent.name if O[n].parent else None) for n in names}
T = {}
for n in ('torso', 'backpack'): T[n] = Ttorso
T['head'] = Ttorso @ about(HP0, Rh)
for s in 'RL':
    a = arms[s]; T['upperarm_' + s] = Ttorso @ T4(a['Ru'], S0[s] - a['Ru'] @ S0[s]); T['forearm_' + s] = Ttorso @ T4(a['Rf'], a['E'] - a['Rf'] @ E0[s])
for n in names:
    if n not in T and not n.startswith(('grip', 'support', 'hand')): T[n] = Tpelv
for n in names: O[n].parent = None
for n in T: O[n].matrix_world = tomat(T[n] @ M0[n])
# --- 銃
gunroot = [o for o in gun if o.parent is None and o.type == 'EMPTY' and o.name.startswith('rifle')][0]
Tg = Ttorso @ T4(Rgl, bl - Rgl @ BUTT); gunM0 = {o.name: mnp(o.matrix_world) for o in gun}
gunroot.matrix_world = tomat(Tg @ gunM0[gunroot.name])
# --- 手(カフ=元の手の手首ブロック部分 + 掌 + 指)
CAN = {'R': np.array(((0, 0, 1), (-1, 0, 0), (0, -1, 0)), float).T if False else None}
def canon(s):
    Y = np.array((0, 0, -1.0)); Z = np.array((1.0, 0, 0)) if s == 'R' else np.array((-1.0, 0, 0)); X = np.cross(Y, Z); return np.array([X, Y, Z]).T
mat = {m.name: m for m in bpy.data.materials}
def cuff(s):
    o = O['hand_' + s]; me = o.data.copy(); Cr = canon(s); me.transform(tomat(T4(Cr.T, np.zeros(3)) @ T4(np.eye(3), -W0[s]) @ M0['hand_' + s]))
    bm = bmesh.new(); bm.from_mesh(me); dl = [f for f in bm.faces if f.calc_center_median().y > 0.06]; bmesh.ops.delete(bm, geom=dl, context='FACES'); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new('hand_' + s + '_new', me); bpy.context.scene.collection.objects.link(ob); return ob
hands = {}
for s in 'RL':
    ob = cuff(s); hands[s] = ob; a = arms[s]; ob.matrix_world = tomat(Ttorso @ T4(a['F'], a['W']))
exec(open(f'{SRC}/pose_hands.py').read()) if os.path.exists(f'{SRC}/pose_hands.py') else None
for s in 'RL':
    O['hand_' + s].name = 'hand_' + s + '_orig'
for s in 'RL': hands[s].name = 'hand_' + s
# 元の手と付属(grip_R/L, support_L)は退避: grip/support は新しい手へ付け替える
for n in ('grip_R', 'grip_L', 'support_L'):
    if n in O: o = O[n]; s = 'R' if n.endswith('R') else 'L'; Mw = tomat(Ttorso @ T4(arms[s]['F'], arms[s]['P'])) if n != 'support_L' else tomat(Ttorso @ T4(arms['L']['F'], arms['L']['P']))
    if n in O: O[n].matrix_world = Mw
# 階層を復元
for n in names:
    if n in ('hand_R', 'hand_L'): continue
    p = PAR[n]
    if p and p in ('hand_R', 'hand_L'): p = p + '_new'
    if p:
        if p in ('hand_R_new', 'hand_L_new'): p = p.replace('_new', '')
        O[n].parent = O[p]; O[n].matrix_parent_inverse = O[p].matrix_world.inverted()
for s in 'RL':
    h = hands[s]; mw = h.matrix_world.copy(); h.parent = O['forearm_' + s]; h.matrix_parent_inverse = O['forearm_' + s].matrix_world.inverted()
for o in gun:
    pass
for n in ('hand_R_orig', 'hand_L_orig'): bpy.data.objects.remove(O[n], do_unlink=True)
json.dump(dict(arms={s: {k: (v.tolist() if hasattr(v, 'tolist') else v) for k, v in arms[s].items()} for s in arms}, Ttorso=Ttorso.tolist(), Tpelv=Tpelv.tolist(), Tg=Tg.tolist(), psi=psi), open(OUTP + '_frames.json', 'w'))
bpy.ops.wm.save_as_mainfile(filepath=OUTP + '.blend')
if os.environ.get('GLB'): bpy.ops.export_scene.gltf(filepath=OUTP + '.glb', export_format='GLB', use_selection=False, export_apply=False)
json.dump(hand_rep, open(OUTP + '_hands.json', 'w'), indent=1, default=str)
print('saved', OUTP)
