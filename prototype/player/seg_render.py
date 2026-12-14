"""stageA.blend のパーツを色分けして4方向を描画（分類の確認用）。実行: bpy python seg_render.py -- <stageA.blend> <out.png>"""
import bpy, sys, math, colorsys, os
A = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.open_mainfile(filepath=A[0]); sc = bpy.context.scene
objs = [o for o in bpy.data.objects if o.type == 'MESH']
for i, o in enumerate(sorted(objs, key=lambda o: o.name)):
    r, g, b = colorsys.hsv_to_rgb((i * 0.173) % 1, .7 if not o.name.startswith('jt_') else .15, .95 if not o.name.startswith('jt_') else .25)
    m = bpy.data.materials.new('c'); m.use_nodes = True; nt = m.node_tree
    for n in list(nt.nodes): nt.nodes.remove(n)
    e = nt.nodes.new('ShaderNodeEmission'); e.inputs[0].default_value = (r, g, b, 1); out = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(e.outputs[0], out.inputs[0])
    o.data.materials.clear(); o.data.materials.append(m)
cam = bpy.data.cameras.new('c'); cam.type = 'ORTHO'; cam.ortho_scale = 2.3; co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 1; sc.cycles.use_denoising = False
sc.render.resolution_x = 520; sc.render.resolution_y = 1000; sc.view_settings.view_transform = 'Standard'
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (1, 1, 1, 1)
views = {'front': ((0, -6, 1), (90, 0, 0)), 'right': ((-6, 0, 1), (90, 0, -90)), 'back': ((0, 6, 1), (90, 0, 180)), 'left': ((6, 0, 1), (90, 0, 90))}
for n, (l, r) in views.items():
    co.location = l; co.rotation_euler = [math.radians(a) for a in r]; sc.render.filepath = A[1] + f'_{n}.png'; bpy.ops.render.render(write_still=True)
