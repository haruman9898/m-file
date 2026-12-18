import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from holdfit import *
A = sys.argv[sys.argv.index('--') + 1:]; TAG, SOL = A[0], A[1]
for pr in (False, True):
    H = Hold(TAG, prune=pr); x = np.array(json.load(open(SOL))['x']); c, rep = H.evaluate(x, True)
    print('PRUNE', pr, 'sim pen', {k: v for k, v in rep['pen'].items() if v[0]})
    if pr: continue
    apply_to_blender(H.rig, H.rots); bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    for nm in ('hand_L', 'hand_R', 'forearm_L'):
        o = bpy.data.objects[nm]; e = o.evaluated_get(dg); me = e.to_mesh(); B = np.array([tuple(e.matrix_world @ v.co) for v in me.vertices]); e.to_mesh_clear()
        S = H.rig.skin(nm, H.R, H.pos); print(nm, 'maxerr mm', round(float(np.abs(B - S).max()) * 1000, 3), len(B), len(S))
