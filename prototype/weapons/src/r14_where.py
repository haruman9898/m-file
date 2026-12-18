import bpy, sys
sys.path.insert(0, '/home/user/m-file/prototype/weapons/src')
from verify3 import union_tree, inside
from verify import eval_mesh
from mathutils import Matrix
W = '/home/user/m-file/prototype/weapons'
bpy.ops.import_scene.gltf(filepath=f'{W}/output/r14_copy/player_robot_copy.glb'); robot = set(bpy.data.objects); gr = bpy.data.objects['grip_R']
bpy.ops.import_scene.gltf(filepath=f'{W}/output/rifle_assault.glb'); new = [o for o in bpy.data.objects if o not in robot]
root = [o for o in new if o.parent is None and o.type == 'EMPTY'][0]; gp = [o for o in new if o.name.startswith('grip_R_point')][0]; bpy.context.view_layer.update()
root.matrix_world = Matrix.Translation(gr.matrix_world.translation - (root.matrix_world.inverted() @ gp.matrix_world).translation); bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get(); t = union_tree([bpy.data.objects['forearm_R']], dg, 0.004); Mi = root.matrix_world.inverted()
import collections; c = collections.Counter(); pts = []
for o in [o for o in new if o.type == 'MESH']:
    V, F = eval_mesh(o, dg); n, dm, idx = inside(V, t, 0.04)
    if n: c[o.name] = n; pts += [Mi @ V[i] for i in idx]
print('WH', dict(c), [round(min(p[i] for p in pts), 3) for i in range(3)], [round(max(p[i] for p in pts), 3) for i in range(3)])
