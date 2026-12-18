import bpy, sys, collections
sys.path.insert(0, '/home/user/m-file/prototype/weapons/src')
from verify3 import *
A = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.open_mainfile(filepath=A[0]); dg = bpy.context.evaluated_depsgraph_get()
gun = [o for o in bpy.data.objects if o.type == 'MESH' and o.parent and o.parent.name.startswith('rifle_')]
bt = union_tree([bpy.data.objects[n] for n in ('torso', 'head', 'upperarm_R', 'upperarm_L')], dg, 0.004); root = gun[0].parent; Mi = root.matrix_world.inverted()
c = collections.Counter()
for o in gun:
    V, F = eval_mesh(o, dg); n, dm, idx = inside(V, bt)
    if n: print('GB', o.name, n, dm, [round(x, 3) for x in (Mi @ V[idx[0]])]); 
for o in gun:
    V, F = eval_mesh(o, dg); n, dm, idx = inside(V, bt)
    for i in idx[:400:20]: print('GBV', o.name, [round(x, 3) for x in (Mi @ V[i])])
