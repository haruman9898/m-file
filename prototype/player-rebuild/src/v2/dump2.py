import bpy, sys, bmesh, numpy as np
A = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.open_mainfile(filepath=A[0]); d = {}
for o in bpy.data.objects:
    if o.type == 'MESH':
        me = o.data; me.calc_loop_triangles()
        M = np.array(o.matrix_world); v = np.array([tuple(x.co) for x in me.vertices]); d[o.name] = (np.c_[v, np.ones(len(v))] @ M.T)[:, :3]
        arm = np.zeros(len(v), bool); non = np.zeros(len(v), bool)
        for p in me.polygons:
            a = p.material_index in (0, 1)
            for i in p.vertices:
                if a: arm[i] = True
                else: non[i] = True
        d[o.name + '__arm'] = arm & ~non; bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.triangulate(bm, faces=bm.faces[:]); d[o.name + '__tri'] = np.array([[v.index for v in f.verts] for f in bm.faces]); bm.free()
np.savez(A[1], **d); print('dumped', len(d))
