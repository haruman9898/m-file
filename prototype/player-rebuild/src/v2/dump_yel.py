import bpy, sys, numpy as np
A = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.open_mainfile(filepath=A[0]); d = {}
for o in bpy.data.objects:
    if o.type == 'MESH':
        me = o.data; y = np.zeros(len(me.vertices), bool)
        for p in me.polygons:
            if p.material_index in (5, 7):
                for i in p.vertices: y[i] = True
        d[o.name] = y
np.savez(A[1], **d)
