import bpy, sys, numpy as np
A = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.open_mainfile(filepath=A[0]); d = {}
for o in bpy.data.objects:
    if o.type == 'MESH':
        M = np.array(o.matrix_world); v = np.array([tuple(x.co) for x in o.data.vertices]); d[o.name] = (np.c_[v, np.ones(len(v))] @ M.T)[:, :3]
np.savez(A[1], **d); print('dumped', len(d), sum(len(x) for x in d.values()))
