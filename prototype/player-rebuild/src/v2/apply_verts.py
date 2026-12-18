import bpy, sys, numpy as np
from mathutils import Matrix
A = sys.argv[sys.argv.index('--') + 1:]   # in.blend verts.npz out_dir
bpy.ops.wm.open_mainfile(filepath=A[0]); D = np.load(A[1])
for o in bpy.data.objects:
    if o.type == 'MESH' and o.name in D.files:
        Mi = np.array(o.matrix_world.inverted()); p = D[o.name]; loc = (np.c_[p, np.ones(len(p))] @ Mi.T)[:, :3]
        o.data.vertices.foreach_set('co', loc.ravel()); o.data.update()
import os
os.makedirs(A[2], exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(os.path.join(A[2], 'player_robot_v2.blend')))
bpy.ops.export_scene.gltf(filepath=os.path.abspath(os.path.join(A[2], 'player_robot_v2.glb')), export_format='GLB', export_apply=True, export_animations=False, export_yup=True)
print('SAVED')
