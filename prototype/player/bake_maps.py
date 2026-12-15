"""Cycles ベイク：AO・エッジ(角)・ダスト(下部/上向き面)マップをアトラスUVに焼く。
実行: bpyenv/bin/python bake_maps.py -- <入力 .blend か .glb> <出力プレフィックス> [解像度=2048] [サンプル=24]
出力: <prefix>_ao.png / _edge.png / _dust.png（Non-Color, 白=1）。入力ファイルは変更しない。
Material_0 を使う面だけが対象（inner/joint 面はスキップ）。"""
import bpy, sys, os
A = sys.argv[sys.argv.index('--') + 1:]; SRC, PRE = A[0], A[1]; RES = int(A[2]) if len(A) > 2 else 2048; SAMP = int(A[3]) if len(A) > 3 else 24
if SRC.endswith('.glb'):
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=SRC)
else:
    bpy.ops.wm.open_mainfile(filepath=SRC)
sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = SAMP; sc.cycles.use_denoising = False
if sc.world is None: sc.world = bpy.data.worlds.new('w')
sc.world.light_settings.distance = float(os.environ.get('AODIST', .22))
sc.render.bake.margin = 6; sc.render.bake.use_clear = True
M0 = bpy.data.materials['Material_0']
objs = [o for o in bpy.data.objects if o.type == 'MESH' and any(s.material == M0 for s in o.material_slots)]
for o in bpy.data.objects: o.hide_render = False
bpy.ops.object.select_all(action='DESELECT')
for o in objs: o.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
nt = M0.node_tree; nodes, links = nt.nodes, nt.links
out = [n for n in nodes if n.type == 'OUTPUT_MATERIAL'][0]
orig_surface = out.inputs['Surface'].links[0].from_socket if out.inputs['Surface'].links else None
_oi = [n.image for n in nodes if n.type == 'TEX_IMAGE' and n.image][0]; _oi.filepath_raw = f'{PRE}_orig.png'; _oi.file_format = 'PNG'; _oi.save()
img_node = nodes.new('ShaderNodeTexImage'); img_node.name = 'BAKE_IMG'
def new_img(name):
    im = bpy.data.images.new(name, RES, RES, alpha=False); im.colorspace_settings.name = 'Non-Color'; return im
def activate(im): img_node.image = im; nodes.active = img_node; [setattr(n, 'select', n.name == img_node.name) for n in nodes]
def save(im, suffix):
    im.filepath_raw = f'{PRE}_{suffix}.png'; im.file_format = 'PNG'; im.save()
def emit_from(socket_fn):
    em = nodes.new('ShaderNodeEmission'); socket_fn(em); links.new(em.outputs['Emission'], out.inputs['Surface']); return em
# --- AO
im = new_img('bk_ao'); activate(im); bpy.ops.object.bake(type='AO'); save(im, 'ao')
# --- Edge（Bevel ノードの法線と幾何法線のずれ）
geo = nodes.new('ShaderNodeNewGeometry'); bev = nodes.new('ShaderNodeBevel'); bev.samples = 10; bev.inputs['Radius'].default_value = float(os.environ.get('BEVR', .007))
dot = nodes.new('ShaderNodeVectorMath'); dot.operation = 'DOT_PRODUCT'; links.new(bev.outputs['Normal'], dot.inputs[0]); links.new(geo.outputs['Normal'], dot.inputs[1])
sub = nodes.new('ShaderNodeMath'); sub.operation = 'SUBTRACT'; sub.inputs[0].default_value = 1.0; links.new(dot.outputs['Value'], sub.inputs[1])
mul = nodes.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.use_clamp = True; mul.inputs[1].default_value = float(os.environ.get('EDGEK', 28.0)); links.new(sub.outputs[0], mul.inputs[0])
em = nodes.new('ShaderNodeEmission'); links.new(mul.outputs[0], em.inputs['Color']); links.new(em.outputs['Emission'], out.inputs['Surface'])
im = new_img('bk_edge'); activate(im); bpy.ops.object.bake(type='EMIT'); save(im, 'edge')
# --- Dust（低い位置＋上向き面＋ノイズ）
sep = nodes.new('ShaderNodeSeparateXYZ'); links.new(geo.outputs['Position'], sep.inputs[0])
sepn = nodes.new('ShaderNodeSeparateXYZ'); links.new(geo.outputs['Normal'], sepn.inputs[0])
DZ0, DZ1 = float(os.environ.get('DZ0', 0.0)), float(os.environ.get('DZ1', 1.1))
mr = nodes.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = DZ0; mr.inputs['From Max'].default_value = DZ1; mr.inputs['To Min'].default_value = 1.0; mr.inputs['To Max'].default_value = 0.0; mr.clamp = True; links.new(sep.outputs['Z'], mr.inputs['Value'])
low = nodes.new('ShaderNodeMath'); low.operation = 'POWER'; low.inputs[1].default_value = 1.6; links.new(mr.outputs['Result'], low.inputs[0])
up = nodes.new('ShaderNodeMath'); up.operation = 'MULTIPLY_ADD'; up.use_clamp = True; up.inputs[1].default_value = .7; up.inputs[2].default_value = .3; links.new(sepn.outputs['Z'], up.inputs[0])
nz = nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 22.0; nz.inputs['Detail'].default_value = 6.0; links.new(geo.outputs['Position'], nz.inputs['Vector'])
nzm = nodes.new('ShaderNodeMath'); nzm.operation = 'MULTIPLY_ADD'; nzm.inputs[1].default_value = 1.4; nzm.inputs[2].default_value = .3; links.new(nz.outputs['Fac'], nzm.inputs[0])
m1 = nodes.new('ShaderNodeMath'); m1.operation = 'MULTIPLY'; links.new(low.outputs[0], m1.inputs[0]); links.new(up.outputs[0], m1.inputs[1])
m2 = nodes.new('ShaderNodeMath'); m2.operation = 'MULTIPLY'; m2.use_clamp = True; links.new(m1.outputs[0], m2.inputs[0]); links.new(nzm.outputs[0], m2.inputs[1])
em2 = nodes.new('ShaderNodeEmission'); links.new(m2.outputs[0], em2.inputs['Color']); links.new(em2.outputs['Emission'], out.inputs['Surface'])
im = new_img('bk_dust'); activate(im); bpy.ops.object.bake(type='EMIT'); save(im, 'dust')
print('BAKED', PRE)
