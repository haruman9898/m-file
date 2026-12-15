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

# --- 関節・隙間AO：joint/inner を使うオブジェクトの頂点にAO(色属性 'AO')を焼き、ベースカラーに乗算する（GLBでは COLOR_0）
if MODE == 'robot':
    import random
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get(); allv, allf, off = [], [], 0
    for o in bpy.data.objects:
        if o.type == 'MESH':
            ev = o.evaluated_get(dg); me = ev.to_mesh(); allv += [o.matrix_world @ v.co for v in me.vertices]; allf += [tuple(off + i for i in p.vertices) for p in me.polygons]; off += len(me.vertices); ev.to_mesh_clear()
    tree = BVHTree.FromPolygons(allv, allf); random.seed(5); D = float(os.environ.get('AOD', .12)); N = 20
    for o in bpy.data.objects:
        if o.type != 'MESH' or not any(s.material and s.material.name in ('joint', 'inner') for s in o.material_slots): continue
        me = o.data; mw = o.matrix_world; nm = mw.to_3x3().inverted_safe().transposed(); ca = me.color_attributes.new('AO', 'FLOAT_COLOR', 'POINT')
        for v in me.vertices:
            p = mw @ v.co; n = (nm @ v.normal).normalized(); occ = 0
            t = n.cross(Vector((0, 0, 1)) if abs(n.z) < .9 else Vector((1, 0, 0))).normalized(); b = n.cross(t)
            for _ in range(N):
                r1, r2 = random.random(), random.random(); import math as _m; sx = _m.sqrt(r1); a = 2 * _m.pi * r2
                d = (t * (sx * _m.cos(a)) + b * (sx * _m.sin(a)) + n * _m.sqrt(max(0, 1 - r1))).normalized()
                if tree.ray_cast(p + n * .002, d, D)[0] is not None: occ += 1
            k = max(.12, 1 - 1.15 * occ / N); ca.data[v.index].color = (k, k, k, 1)
    for nm_ in ('joint', 'inner'):
        m = bpy.data.materials.get(nm_)
        if not m: continue
        mt = m.node_tree; pbs = [n for n in mt.nodes if n.type == 'BSDF_PRINCIPLED'][0]
        att = mt.nodes.new('ShaderNodeVertexColor'); att.layer_name = 'AO'; mix = mt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'; mix.inputs['Factor'].default_value = 1.0
        mix.inputs['A'].default_value = tuple(pbs.inputs['Base Color'].default_value); mt.links.new(att.outputs['Color'], mix.inputs['B']); mt.links.new(mix.outputs['Result'], pbs.inputs['Base Color'])
if DST.endswith('.glb'):
    bpy.ops.export_scene.gltf(filepath=DST, export_format='GLB', export_image_format='JPEG', export_jpeg_quality=92)
else: bpy.ops.wm.save_as_mainfile(filepath=DST)
print('APPLIED', DST)
