import bpy, sys
sys.path.insert(0, '/home/user/m-file/prototype/weapons/src')
from verify3 import *
A = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.open_mainfile(filepath=A[0]); dg = bpy.context.evaluated_depsgraph_get()
gun = [o for o in bpy.data.objects if o.type == 'MESH' and o.parent and o.parent.name.startswith('rifle_')]
gt = union_tree(gun, dg); root = gun[0].parent; Mi = root.matrix_world.inverted()
for nm in A[1:]:
    V, F = eval_mesh(bpy.data.objects[nm], dg); n, dm, idx = inside(V, gt)
    for i in idx: print('P3', nm, [round(c, 3) for c in (Mi @ V[i])])
