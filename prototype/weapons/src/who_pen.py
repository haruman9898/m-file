import bpy, sys, numpy as np, collections
sys.path.insert(0, '/home/user/m-file/prototype/weapons/src')
from verify import eval_mesh
from mathutils.bvhtree import BVHTree
A = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.open_mainfile(filepath=A[0]); dg = bpy.context.evaluated_depsgraph_get()
gun = [o for o in bpy.data.objects if o.type == 'MESH' and o.parent and o.parent.name.startswith('rifle_')]
trees = {}
for o in gun:
    V, F = eval_mesh(o, dg); trees[o.name] = BVHTree.FromPolygons(V, F)
V, F = eval_mesh(bpy.data.objects[A[1]], dg); root = [o for o in bpy.data.objects if o.name.startswith('rifle_') and o.type == 'EMPTY'][0]; Mi = root.matrix_world.inverted()
cnt = collections.Counter()
for i, p in enumerate(V):
    best = None
    for n, t in trees.items():
        loc, nor, idx, dist = t.find_nearest(p, 0.04)
        if loc is not None and (best is None or dist < best[0]): best = (dist, n, (p - loc).dot(nor), loc)
    if best and best[2] < -0.0005:
        cnt[best[1]] += 1; print('PEN', best[1], round(best[0] * 1000, 1), [round(v / 1.1 if False else v, 3) for v in (Mi @ p)])
print('CNT', dict(cnt))
