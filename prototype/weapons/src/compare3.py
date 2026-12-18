"""3丁並べ(機関銃/アサルト/スナイパー)。右手グリップ点を原点に揃え、縦に並べて右側面から撮る。bpyenv/bin/python compare3.py -- <out.png> <json>"""
import bpy, sys, os, json, math
from mathutils import Vector, Matrix
A = sys.argv[sys.argv.index('--') + 1:]; OUT, JS = A[0], A[1]; B = '/home/user/m-file/prototype/weapons'
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath='/home/user/m-file/prototype/player/out18/player-robot-rigged-gun.glb')
mg = bpy.data.objects['machine_gun']
for o in list(bpy.data.objects):
    if o is not mg and o.type != 'MESH': bpy.data.objects.remove(o, do_unlink=True)
for o in list(bpy.data.objects):
    if o is not mg: bpy.data.objects.remove(o, do_unlink=True)
mg.parent = None; PR = Vector((-0.196, -0.384, 1.499))
pts = [mg.matrix_world @ v.co for v in mg.data.vertices]; sl = [p for p in pts if p.y < -1.30]; zb = sum(p.z for p in sl) / len(sl); xb = sum(p.x for p in sl) / len(sl)
info = {'machine_gun': {'muzzle_axis_height_from_grip_m': round(zb - PR.z, 3), 'muzzle_x_from_grip_m': round(xb - PR.x, 3), 'length_m': 1.121, 'muzzle_y_from_grip_m': round(-1.336 - PR.y, 3), 'butt_y_from_grip_m': round(-0.215 - PR.y, 3)}}
mg.matrix_world = Matrix.Translation(-PR) @ mg.matrix_world
ROWS = {'machine_gun': 0.0, 'assault': -0.45, 'sniper': -0.95}
def put(tag, dz):
    with bpy.data.libraries.load(f'{B}/output/rifle_{tag}.blend') as (s, d): d.objects = list(s.objects)
    root = None
    for o in d.objects:
        bpy.context.scene.collection.objects.link(o)
        if o.name == f'rifle_{tag}': root = o
    GP = bpy.data.objects['grip_R_point']; Gi = GP.matrix_world.copy()
    root.matrix_world = Matrix.Translation((0, 0, dz)) @ Gi.inverted() if False else Matrix.Translation(Vector((0, 0, dz)) - GP.matrix_world.translation)
    bpy.context.view_layer.update(); mz = bpy.data.objects['muzzle']; op = bpy.data.objects['optic']; sup = bpy.data.objects['support_L_point']
    info[tag] = {'muzzle_axis_height_from_grip_m': round(mz.matrix_world.translation.z - dz, 3), 'optic_axis_height_from_grip_m': round(op.matrix_world.translation.z - dz, 3), 'muzzle_y_from_grip_m': round(mz.matrix_world.translation.y, 3),
                 'support_L_forward_of_grip_m': round(-sup.matrix_world.translation.y, 3), 'support_L_height_from_grip_m': round(sup.matrix_world.translation.z - dz, 3)}
    for o in list(bpy.data.objects):   # 名前衝突を避けるため次の銃のエンプティを消す
        if o.type == 'EMPTY' and o.name != f'rifle_{tag}': o.name = f'{tag}_{o.name}'
put('assault', ROWS['assault']); put('sniper', ROWS['sniper'])
mg.location.z += 0.0
# 目印: グリップ原点の小球
for tag, dz in ROWS.items():
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.012, location=(0, 0, dz)); bpy.context.object.name = f'mark_{tag}'
sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 14; sc.cycles.device = 'CPU'; sc.render.resolution_x = 1800; sc.render.resolution_y = 1000
sc.view_settings.view_transform = 'Standard'
w = bpy.data.worlds.new('w'); w.use_nodes = True; w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.86, 0.86, 0.86, 1); sc.world = w
for n, rot in (('k', (0.9, 0.2, 0.4)), ('f', (1.1, 0, -2.2))):
    ld = bpy.data.lights.new(n, 'SUN'); ld.energy = 3 if n == 'k' else 1; lo = bpy.data.objects.new(n, ld); sc.collection.objects.link(lo); lo.rotation_euler = rot
mats = {}
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.type = 'ORTHO'; cam.data.ortho_scale = 2.5
cam.location = (-3, -0.30, -0.40); cam.rotation_euler = (math.radians(90), 0, math.radians(-90))   # 右(-X側)から。画面右=+Y(後ろ)... 
sc.render.filepath = OUT; bpy.ops.render.render(write_still=True)
json.dump(info, open(JS, 'w'), indent=1); print(json.dumps(info))
