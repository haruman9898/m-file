"""握りの確認: 各手を、手ボーンの位置を狙って外側・下から撮る。Grip=1 / 0 を並べる。bpy python hand_closeup.py -- <stageC.blend> <out_prefix>"""
import bpy, sys, math
from mathutils import Vector
A = sys.argv[sys.argv.index('--') + 1:]; bpy.ops.wm.open_mainfile(filepath=A[0]); sc = bpy.context.scene; ao = bpy.data.objects['Armature']
for m in bpy.data.materials:
    if m.use_nodes and m.name == 'Material_0':
        for n in m.node_tree.nodes:
            if n.type == 'BSDF_PRINCIPLED': n.inputs['Metallic'].default_value = 0; n.inputs['Roughness'].default_value = .7
for o in bpy.data.objects:
    if o.type == 'MESH' and not o.name.startswith(('hand_', 'forearm_', 'machine_gun', 'jt_wrist')): o.hide_render = True
cam = bpy.data.cameras.new('c'); cam.lens = 85; co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
sc.render.engine = 'CYCLES'; sc.cycles.samples = 16; sc.cycles.use_denoising = True; sc.render.resolution_x = 560; sc.render.resolution_y = 560; sc.view_settings.view_transform = 'Standard'
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.8, .82, .85, 1); w.node_tree.nodes['Background'].inputs[1].default_value = 1.3
sun = bpy.data.objects.new('s', bpy.data.lights.new('s', 'SUN')); sun.data.energy = 3; sun.rotation_euler = (math.radians(40), 0, math.radians(-20)); sc.collection.objects.link(sun)
for sg, s in (('L', 1), ('R', -1)):
    hb = ao.matrix_world @ ao.pose.bones['mixamorig:' + ('Left' if s > 0 else 'Right') + 'Hand'].head; tgt = hb + Vector((0, 0, -.1))
    for an, off in (('out', Vector((s * .6, -.35, .15))), ('below', Vector((s * .15, -.4, -.5)))):
        for gv in (1.0, 0.0):
            sk = bpy.data.objects['hand_' + sg].data.shape_keys.key_blocks['Grip']; sk.value = gv
            co.location = tgt + off; co.rotation_euler = (tgt - co.location).to_track_quat('-Z', 'Y').to_euler()
            sc.render.filepath = f'{A[1]}_{sg}_{an}_g{int(gv)}.png'; bpy.ops.render.render(write_still=True)
