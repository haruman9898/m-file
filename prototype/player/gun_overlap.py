"""銃と各パーツの実交差（BVH overlap の面ペア数）を数える。 bpy python gun_overlap.py -- <stageC.blend>"""
import bpy, sys, json
from mathutils.bvhtree import BVHTree
bpy.ops.wm.open_mainfile(filepath=sys.argv[sys.argv.index('--') + 1]); dg = bpy.context.evaluated_depsgraph_get()
def tree(o):
    ev = o.evaluated_get(dg); me = ev.to_mesh(); me.transform(ev.matrix_world); t = BVHTree.FromPolygons([v.co[:] for v in me.vertices], [p.vertices[:] for p in me.polygons]); n = len(me.polygons); ev.to_mesh_clear(); return t, n
g, gn = tree(bpy.data.objects['machine_gun']); out = {}
for nm in ('forearm_L', 'forearm_R', 'upperarm_L', 'upperarm_R', 'torso', 'head', 'backpack', 'hand_L', 'hand_R', 'jt_wrist_L', 'jt_wrist_R', 'ring_elbow_L_0', 'ring_elbow_R_0'):
    if nm not in bpy.data.objects: continue
    t, n = tree(bpy.data.objects[nm]); out[nm] = len(set(p[0] for p in t.overlap(g)))
print('OVERLAP', json.dumps(out))
