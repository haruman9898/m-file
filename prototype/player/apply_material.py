"""焼いたテクスチャ(<prefix>_albedo.png / _mr.png)を Material_0 に適用し、joint/inner を金属調に調整する。
実行: bpyenv/bin/python apply_material.py -- <in.blend|in.glb> <prefix> <out.blend|out.glb> <robot|gun>
mr: G=roughness, B=metallic（glTF 標準の metallicRoughness 配置）。"""
import bpy, sys, os
A = sys.argv[sys.argv.index('--') + 1:]; SRC, PRE, DST, MODE = A[:4]
if SRC.endswith('.glb'): bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=SRC)
else: bpy.ops.wm.open_mainfile(filepath=SRC)
M0 = [m for m in bpy.data.materials if m.name.startswith('Material_0')][0]; nt = M0.node_tree; nodes, links = nt.nodes, nt.links
for n in list(nodes):
    if n.type not in ('BSDF_PRINCIPLED', 'OUTPUT_MATERIAL'): nodes.remove(n)
pb = [n for n in nodes if n.type == 'BSDF_PRINCIPLED'][0]
def img(path, cs):
    n = nodes.new('ShaderNodeTexImage'); im = bpy.data.images.load(path); im.colorspace_settings.name = cs; im.pack(); n.image = im; return n
alb = img(PRE + '_albedo.png', 'sRGB'); mr = img(PRE + '_mr.png', 'Non-Color')
sep = nodes.new('ShaderNodeSeparateColor'); links.new(mr.outputs['Color'], sep.inputs['Color'])
for l in list(pb.inputs['Base Color'].links): links.remove(l)
links.new(alb.outputs['Color'], pb.inputs['Base Color']); links.new(sep.outputs['Green'], pb.inputs['Roughness']); links.new(sep.outputs['Blue'], pb.inputs['Metallic'])
def tune(name, col, met, rough):
    m = bpy.data.materials.get(name)
    if m and m.use_nodes:
        b = [n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'][0]; b.inputs['Base Color'].default_value = col; b.inputs['Metallic'].default_value = met; b.inputs['Roughness'].default_value = rough
if MODE == 'robot':
    tune('joint', (.09, .095, .10, 1), .88, .42); tune('inner', (.03, .031, .034, 1), .45, .62)
if DST.endswith('.glb'):
    bpy.ops.export_scene.gltf(filepath=DST, export_format='GLB', export_image_format='JPEG', export_jpeg_quality=92)
else: bpy.ops.wm.save_as_mainfile(filepath=DST)
print('APPLIED', DST)
