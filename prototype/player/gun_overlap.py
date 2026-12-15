"""銃と各パーツの実交差（BVH overlap の面ペア数）を数える。 bpy python gun_overlap.py -- <stageC.blend>"""
import bpy, sys, json
from mathutils.bvhtree import BVHTree
bpy.ops.wm.open_mainfile(filepath=sys.argv[sys.argv.index('--') + 1]); dg = bpy.context.evaluated_depsgraph_get()
def tree(o):
    ev = o.evaluated_get(dg); me = ev.to_mesh(); me.transform(ev.matrix_world); t = BVHTree.FromPolygons([v.co[:] for v in me.vertices], [p.vertices[:] for p in me.polygons]); n = len(me.polygons); ev.to_mesh_clear(); return t, n
g, gn = tree(bpy.data.objects['machine_gun']); out = {}; GO = bpy.data.objects['machine_gun']
import mathutils
_ev = GO.evaluated_get(dg); _me = _ev.to_mesh(); _inv = _ev.matrix_world.inverted()
def bin_of(fi):
    c = _inv @ (_ev.matrix_world @ _me.polygons[fi].center); y, z = c.y, c.z
    if y > .29: return 'stock'
    if .19 < y <= .29 and z < -.04: return 'pistolgrip'
    if abs(y) <= .15 or (y > .15): return 'receiver_ammo'
    return 'handguard_barrel'
for nm in ('forearm_L', 'forearm_R', 'upperarm_L', 'upperarm_R', 'torso', 'head', 'backpack', 'hand_L', 'hand_R', 'jt_wrist_L', 'jt_wrist_R', 'ring_elbow_L_0', 'ring_elbow_R_0'):
    if nm not in bpy.data.objects: continue
    t, n = tree(bpy.data.objects[nm]); fs = set(p[1] for p in t.overlap(g)); b = {}
    for fi in fs: k = bin_of(fi); b[k] = b.get(k, 0) + 1
    out[nm] = b
def mind(nm):
    ev = bpy.data.objects[nm].evaluated_get(dg); me = ev.to_mesh(); best = 9.0
    for v in me.vertices:
        loc, n_, i_, d_ = g.find_nearest(ev.matrix_world @ v.co, 1.0)
        if d_ is not None and d_ < best: best = d_
    ev.to_mesh_clear(); return round(best, 4)
out['_mind_hand_L'] = mind('hand_L'); out['_mind_hand_R'] = mind('hand_R')
import numpy as np
ev_h = bpy.data.objects['head'].evaluated_get(dg); hv = np.array([(ev_h.matrix_world @ v.co)[:] for v in ev_h.to_mesh().vertices]); hv = hv[hv[:, 2] < hv[:, 2].max() - .14]   # アンテナ除外
hc = (hv.min(0) + hv.max(0)) / 2
lv = np.array([(v.co)[:] for v in _me.vertices]); opt = lv[(lv[:, 2] > .11) & (np.abs(lv[:, 1]) < .12)]   # 光学サイト（銃ローカル）
oc = np.array((_ev.matrix_world @ mathutils.Vector(opt.mean(0)))[:]) if len(opt) else None
ax = np.array(_ev.matrix_world.col[0][:3]); ax = ax / np.linalg.norm(ax)
out['_sight_lateral'] = round(float((oc - hc) @ ax), 3) if oc is not None else None
out['_sight_dz'] = round(float(hc[2] - oc[2]), 3) if oc is not None else None
print('OVERLAP', json.dumps(out))
