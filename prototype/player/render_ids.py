"""オブジェクトごとに違う単色で描き、飛び出している部品を特定する。bpy python render_ids.py -- <stageC.blend> <out_prefix>"""
import bpy, sys, math, colorsys, json
from mathutils import Vector
A = sys.argv[sys.argv.index('--') + 1:]; bpy.ops.wm.open_mainfile(filepath=A[0]); sc = bpy.context.scene
objs = sorted([o for o in bpy.data.objects if o.type == 'MESH'], key=lambda o: o.name); legend = {}
for i, o in enumerate(objs):
    c = colorsys.hsv_to_rgb((i * .618) % 1, .9, 1 if i % 2 else .7); m = bpy.data.materials.new('id%d' % i); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    e = nt.nodes.new('ShaderNodeEmission'); e.inputs[0].default_value = (*c, 1); out = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(e.outputs[0], out.inputs[0])
    o.data.materials.clear(); o.data.materials.append(m); legend[o.name] = [round(x * 255) for x in c]
cam = bpy.data.cameras.new('c'); cam.lens = 70; co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
sc.render.engine = 'CYCLES'; sc.cycles.samples = 1; sc.cycles.use_denoising = False; sc.render.resolution_x = 700; sc.render.resolution_y = 900; sc.view_settings.view_transform = 'Standard'
sc.render.filter_size = .01; sc.world = bpy.data.worlds.new('w'); sc.world.use_nodes = True; sc.world.node_tree.nodes['Background'].inputs[0].default_value = (1, 1, 1, 1)
tgt = Vector((0, -.2, 1.4))
for nm, loc in {'id_fr': (-3.2, -3.6, 1.9), 'id_top': (0, -.3, 6)}.items():
    co.location = loc; co.rotation_euler = (tgt - co.location).to_track_quat('-Z', 'Y').to_euler() if nm != 'id_top' else (0, 0, 0)
    sc.render.filepath = A[1] + f'_{nm}.png'; bpy.ops.render.render(write_still=True)
json.dump(legend, open(A[1] + '_legend.json', 'w'))
