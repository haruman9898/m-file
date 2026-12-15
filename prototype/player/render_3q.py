"""3/4 ビューのレンダリング。bpy python render_3q.py -- <stageC.blend> <out_prefix>"""
import bpy, sys, math
from mathutils import Vector
A = sys.argv[sys.argv.index('--') + 1:]; bpy.ops.wm.open_mainfile(filepath=A[0]); sc = bpy.context.scene
for m in bpy.data.materials:
    if m.use_nodes and m.name == 'Material_0':
        for n in m.node_tree.nodes:
            if n.type == 'BSDF_PRINCIPLED': n.inputs['Metallic'].default_value = 0; n.inputs['Roughness'].default_value = .7
import os
if os.environ.get('ISO'):
    for o in bpy.data.objects:
        if o.type == 'MESH' and not (o.name.startswith(('hand_', 'forearm_', 'machine_gun', 'jt_wrist'))): o.hide_render = True
cam = bpy.data.cameras.new('c'); cam.lens = 70; co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
sc.render.engine = 'CYCLES'; sc.cycles.samples = 24; sc.cycles.use_denoising = True; sc.render.resolution_x = 700; sc.render.resolution_y = 1000; sc.view_settings.view_transform = 'Standard'
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.75, .78, .82, 1); w.node_tree.nodes['Background'].inputs[1].default_value = 1.4
sun = bpy.data.objects.new('s', bpy.data.lights.new('s', 'SUN')); sun.data.energy = 3; sun.rotation_euler = (math.radians(50), 0, math.radians(-30)); sc.collection.objects.link(sun)
import os
CL = os.environ.get('CLOSE') == '1'; CL2 = os.environ.get('CLOSE') == '2'
tgt = Vector((-.1, -.35, 1.55)) if CL else Vector((0, -.2, 1.15))
if CL2: tgt = Vector((-.25, -.3, 1.6)); cam.lens = 110; sc.render.resolution_y = 700
VW = {'h_l': (1.2, -1.1), 'h_r': (-1.2, -1.1), 'h_f': (-.2, -1.5)} if CL2 else {'close_l': (1.3, -1.5), 'close_r': (-1.3, -1.5), 'close_top': (.01, -.2)} if CL else {'3q_fl': (4.2, -4.8), '3q_fr': (-4.2, -4.8)}
for nm, (dx, dy) in VW.items():
    co.location = (dx, dy, 1.9) if CL2 else ((dx, dy, 1.75 if nm != 'close_top' else 3.2) if CL else (dx, dy, 1.5)); d = tgt - co.location; co.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = A[1] + f'_{nm}.png'; bpy.ops.render.render(write_still=True)
