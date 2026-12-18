"""MG の複製を grip 原点に移し、grip_R_point/support_L_point の空を付けて別名GLBに出力(元GLBは触らない)。bpyenv/bin/python mg_ref.py"""
import bpy, math
from mathutils import Matrix, Vector
W = '/home/user/m-file/prototype/weapons'
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=f'{W}/rig/player-robot-rigged-gun.glb')
mg = bpy.data.objects['machine_gun']
for o in list(bpy.data.objects):
    if o is not mg: bpy.data.objects.remove(o, do_unlink=True)
mg.parent = None
PR = Vector((-0.204, -0.368, 1.502)); PL = Vector((-0.022, -0.692, 1.502))   # mg_baseline のポーズの手のひら点(centers.py)
mg.matrix_world = Matrix.Translation(-PR) @ mg.matrix_world
root = bpy.data.objects.new('machine_gun_ref', None); bpy.context.scene.collection.objects.link(root); mg.parent = root
def emp(n, loc, cols):
    e = bpy.data.objects.new(n, None); e.empty_display_type = 'ARROWS'; e.empty_display_size = 0.03; bpy.context.scene.collection.objects.link(e)
    e.matrix_world = Matrix(((cols[0][0], cols[1][0], cols[2][0], loc[0]), (cols[0][1], cols[1][1], cols[2][1], loc[1]), (cols[0][2], cols[1][2], cols[2][2], loc[2]), (0, 0, 0, 1))); e.parent = root
import json
ax = json.load(open(f'{W}/output/palm_axes_mg.json'))
emp('align_ref_R', (0, 0, 0), [(1, 0, 0), (0, 1, 0), (0, 0, 1)])            # 整列の基準点(MG の掌点)
emp('align_ref_L', tuple(PL - PR), [(1, 0, 0), (0, 1, 0), (0, 0, 1)])
emp('grip_R_point', tuple(ax['Right']['palm']), [ax['Right']['X'], ax['Right']['Y'], ax['Right']['Z']])      # 実際の掌位置(Z=掌から外向き、Y=指先)
emp('support_L_point', tuple(ax['Left']['palm']), [ax['Left']['X'], ax['Left']['Y'], ax['Left']['Z']])
bpy.ops.wm.save_as_mainfile(filepath=f'{W}/output/machine_gun_ref.blend')
bpy.ops.export_scene.gltf(filepath=f'{W}/output/machine_gun_ref.glb', export_format='GLB', export_apply=True, export_animations=False, export_yup=True)
print('MGREF', tuple(PL - PR))
