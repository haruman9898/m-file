"""リグ付き3Dモデルを、ゲーム視点でスプライトシート（色＋法線）に描く（B方式）。
実行: bpyenv/bin/python militia_sprites.py -- <blend> <outdir> [cell=384] [elev=33] [scale=3.06] [nframes=12] [dirs=0,1,2,3,4]
出力: sheet.png（横=コマ, 縦=向き）, sheet_n.png（カメラ空間の法線＝板の接空間そのまま）, 個別 d{d}_f{k}.png"""
import bpy, sys, math, os
from mathutils import Vector
A = sys.argv[sys.argv.index('--')+1:]; BLEND, OUT = A[0], A[1]
CELL = int(A[2]) if len(A) > 2 else 384; ELEV = float(A[3]) if len(A) > 3 else 33.0; SCALE = float(A[4]) if len(A) > 4 else 3.06
NF = int(A[5]) if len(A) > 5 else 12; DIRS = [int(x) for x in (A[6] if len(A) > 6 else '0,1,2,3,4').split(',')]
FOOT = float(os.environ.get('FOOTFR', '0.742'))        # 足元が画像の上から何割の所か
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=BLEND)
sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = int(os.environ.get('SAMPLES', '24')); sc.cycles.use_denoising = False
sc.render.film_transparent = True; sc.render.resolution_x = CELL; sc.render.resolution_y = CELL; sc.render.resolution_percentage = 100
sc.view_settings.view_transform = 'Standard'
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; bg = w.node_tree.nodes['Background']; bg.inputs[0].default_value = tuple(float(x) for x in os.environ.get('AMBC', '0.20,0.28,0.5').split(',')) + (1,); bg.inputs[1].default_value = float(os.environ.get('AMB', '0.7'))
rig = bpy.data.objects.new('camrig', None); sc.collection.objects.link(rig)
def light(kind, loc, energy, col, size=None):
    d = bpy.data.lights.new('l', kind); d.energy = energy; d.color = col
    if size: d.size = size
    o = bpy.data.objects.new('l', d); sc.collection.objects.link(o); o.parent = rig; o.location = loc
    o.rotation_euler = (Vector((0, 0, 0.9)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
light('SUN', (-3, -2, 6), float(os.environ.get('SUN', '2.6')), (0.9, 0.93, 1.0)); light('AREA', (3.5, 2.5, 1.6), float(os.environ.get('RIM', '220')), (1.0, 0.6, 0.3), 2.5)
c = bpy.data.cameras.new('c'); c.type = 'ORTHO'; c.ortho_scale = SCALE
co = bpy.data.objects.new('c', c); sc.collection.objects.link(co); sc.camera = co; co.parent = rig
D = 10.0; e = math.radians(ELEV)
# 足元（地面）が画像の上から FOOT の位置に来るよう、注視点の高さをずらす（カメラの縦方向は cos(仰角) で縮む）
tz = (FOOT - 0.5) * SCALE / math.cos(e)
co.location = (0, -D * math.cos(e), tz + D * math.sin(e)); co.rotation_euler = (Vector((0, 0, tz)) - co.location).to_track_quat('-Z', 'Y').to_euler()
fr0 = sc.frame_start; N = sc.frame_end - sc.frame_start      # ループ：最後のコマ＝最初のコマなので除く
frames = [fr0 + int(round(k * N / NF)) for k in range(NF)]
def render_pass(tag, normal):
    for d in DIRS:
        rig.rotation_euler = (0, 0, -math.radians(45 * d))
        for k, f in enumerate(frames):
            sc.frame_set(f); sc.render.filepath = os.path.join(OUT, f'{tag}d{d}_f{k}.png'); bpy.ops.render.render(write_still=True)
render_pass('', False)
# 法線パス：全マテリアルをカメラ空間の法線を出力する発光に差し替える
vl = bpy.context.view_layer; m = bpy.data.materials.new('nrm'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
g = nt.nodes.new('ShaderNodeNewGeometry'); vt = nt.nodes.new('ShaderNodeVectorTransform'); vt.vector_type = 'NORMAL'; vt.convert_from = 'WORLD'; vt.convert_to = 'CAMERA'
mp = nt.nodes.new('ShaderNodeVectorMath'); mp.operation = 'MULTIPLY_ADD'; mp.inputs[1].default_value = (0.5, 0.5, 0.5); mp.inputs[2].default_value = (0.5, 0.5, 0.5)
em = nt.nodes.new('ShaderNodeEmission'); out = nt.nodes.new('ShaderNodeOutputMaterial')
nt.links.new(g.outputs['Normal'], vt.inputs[0]); nt.links.new(vt.outputs[0], mp.inputs[0]); nt.links.new(mp.outputs[0], em.inputs[0]); nt.links.new(em.outputs[0], out.inputs[0])
vl.material_override = m; sc.cycles.samples = 4
render_pass('n_', True)
from PIL import Image
for tag, nm in (('', 'sheet.png'), ('n_', 'sheet_n.png')):
    sheet = Image.new('RGBA', (CELL * NF, CELL * len(DIRS)))
    for r, d in enumerate(DIRS):
        for k in range(NF): sheet.paste(Image.open(os.path.join(OUT, f'{tag}d{d}_f{k}.png')).convert('RGBA'), (k * CELL, r * CELL))
    sheet.save(os.path.join(OUT, nm)); print('SHEET', nm, sheet.size)
