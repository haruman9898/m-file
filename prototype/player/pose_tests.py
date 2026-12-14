"""骨入れ後の破綻確認: 腕を上げた姿勢・脚を前後に開いた姿勢などを描画する。実行: bpy python pose_tests.py -- <stageB_rigged.blend> <out_prefix>"""
import bpy, sys, math
A = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.open_mainfile(filepath=A[0]); sc = bpy.context.scene; ao = bpy.data.objects['Armature']; P = 'mixamorig:'
for m in bpy.data.materials:
    if m.use_nodes:
        for n in m.node_tree.nodes:
            if n.type == 'BSDF_PRINCIPLED' and m.name not in ('joint', 'inner'): n.inputs['Metallic'].default_value = 0.0; n.inputs['Roughness'].default_value = .7
cam = bpy.data.cameras.new('c'); cam.type = 'ORTHO'; cam.ortho_scale = 2.6; co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 8; sc.cycles.use_denoising = True
sc.render.resolution_x = 520; sc.render.resolution_y = 1000; sc.view_settings.view_transform = 'Standard'
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.8, .8, .82, 1); w.node_tree.nodes['Background'].inputs[1].default_value = 1.5
views = {'front': ((0, -8, 1.1), (90, 0, 0)), 'right': ((-8, 0, 1.1), (90, 0, -90)), 'back': ((0, 8, 1.1), (90, 0, 180))}
def pose(rots):
    for pb in ao.pose.bones: pb.rotation_mode = 'XYZ'; pb.rotation_euler = (0, 0, 0)
    for k, (x, y, z) in rots.items(): ao.pose.bones[P + k].rotation_euler = tuple(math.radians(a) for a in (x, y, z))
    bpy.context.view_layer.update()
POSES = {
  'rest': {},
  'arms_up': {'LeftArm': (0, 0, 150), 'RightArm': (0, 0, -150)},
  'arms_fwd': {'LeftArm': (-90, 0, 0), 'RightArm': (-90, 0, 0), 'LeftForeArm': (-60, 0, 0), 'RightForeArm': (-60, 0, 0)},
  'legs_split': {'LeftUpLeg': (-45, 0, 0), 'RightUpLeg': (40, 0, 0), 'LeftLeg': (10, 0, 0), 'RightLeg': (35, 0, 0)},
  'crouch': {'LeftUpLeg': (-70, 0, 0), 'RightUpLeg': (-70, 0, 0), 'LeftLeg': (90, 0, 0), 'RightLeg': (90, 0, 0), 'Spine': (15, 0, 0)},
  'twist': {'Spine': (0, 35, 0), 'Spine2': (0, 25, 0), 'Head': (0, 30, 0)},
}
for pn, rots in POSES.items():
    pose(rots)
    for vn, (l, r) in views.items():
        co.location = l; co.rotation_euler = [math.radians(a) for a in r]; sc.render.filepath = f'{A[1]}_{pn}_{vn}.png'; bpy.ops.render.render(write_still=True)
