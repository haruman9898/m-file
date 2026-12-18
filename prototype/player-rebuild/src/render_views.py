"""4面図と同角度のレンダリング。実行:
bpyenv/bin/python render_views.py -- <blend> <出力dir> <views,カンマ> <mat|clay|both>
env: SAMP(既定32) RES(解像度倍率 既定1) 
光源はカメラ追従（どのビューも同じ当て方）。透過PNGを出力(_raw)。white/dusk合成は compose.py。"""
import bpy, sys, os, math, json
from mathutils import Vector, Matrix
A = sys.argv[sys.argv.index('--') + 1:]
BL, OUT, VIEWS, MODES = A[:4]; VIEWS = VIEWS.split(','); MODES = ['mat', 'clay'] if MODES == 'both' else [MODES]
RES = float(os.environ.get('RES', 1)); SAMP = int(os.environ.get('SAMP', 32))
CAL = json.load(open(os.environ.get('CALFILE', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cal.json'))))
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=BL); sc = bpy.context.scene
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = SAMP; sc.cycles.use_denoising = True
sc.cycles.max_bounces = 6; sc.cycles.diffuse_bounces = 3; sc.cycles.glossy_bounces = 4; sc.cycles.transmission_bounces = 4
sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'; sc.view_settings.exposure = 0; sc.view_settings.gamma = 1
sc.render.film_transparent = True; sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGBA'
W0, H0 = 1120, 2240
sc.render.resolution_x = int(W0 * RES); sc.render.resolution_y = int(H0 * RES); sc.render.resolution_percentage = 100
# ワールド: 縦グラデーション(上=明, 下=暗)の均一環境
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; nt = w.node_tree; nt.nodes.clear()
tc = nt.nodes.new('ShaderNodeTexCoord'); sp = nt.nodes.new('ShaderNodeSeparateXYZ'); cr = nt.nodes.new('ShaderNodeValToRGB'); bg = nt.nodes.new('ShaderNodeBackground'); out = nt.nodes.new('ShaderNodeOutputWorld')
nt.links.new(tc.outputs['Generated' if False else 'Window'], sp.inputs[0]) if False else None
# 方向ベクトルのZ成分: Texture Coordinate の 'Generated' は World では視線方向。ここでは Geometry/Normal を使う
ge = nt.nodes.new('ShaderNodeNewGeometry'); nt.links.new(ge.outputs['Incoming'], sp.inputs[0])
mp = nt.nodes.new('ShaderNodeMapRange'); mp.inputs['From Min'].default_value = -1; mp.inputs['From Max'].default_value = 1
nt.links.new(sp.outputs['Z'], mp.inputs['Value']); nt.links.new(mp.outputs[0], cr.inputs[0])
cr.color_ramp.elements[0].color = (0.9, 0.9, 0.9, 1); cr.color_ramp.elements[1].color = (0.18, 0.18, 0.18, 1)   # Incoming.z=-1 は上から来る
nt.links.new(cr.outputs[0], bg.inputs[0]); bg.inputs['Strength'].default_value = float(os.environ.get('ENV', 0.85)); nt.links.new(bg.outputs[0], out.inputs[0])
# カメラ
cam = bpy.data.cameras.new('c'); cam.type = 'ORTHO'; cam.clip_start = .1; cam.clip_end = 60; co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
# カメラ追従ライト
def camlight(kind, name, loc, rot, energy, size, color=(1, 1, 1)):
    L = bpy.data.lights.new(name, kind); L.energy = energy; L.color = color
    if kind == 'AREA': L.size = size
    else: L.angle = math.radians(size)
    lo = bpy.data.objects.new(name, L); sc.collection.objects.link(lo); lo.parent = co; lo.location = loc; lo.rotation_euler = [math.radians(a) for a in rot]
camlight('SUN', 'key', (0, 0, 0), (-28, 22, 0), float(os.environ.get('KEY', 2.6)), 12, (1, .97, .92))
camlight('SUN', 'fill', (0, 0, 0), (-10, -35, 0), float(os.environ.get('FILL', 0.9)), 25, (.9, .95, 1))
# クレイ用
clay = bpy.data.materials.new('clay'); clay.use_nodes = True
b = clay.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (.32, .32, .32, 1); b.inputs['Roughness'].default_value = .75; b.inputs['Metallic'].default_value = 0
def setup(view):
    c = CAL[view if view in CAL else 'front']; ppm = c['ppm'] * RES; sc.camera.data.ortho_scale = H0 / c['ppm']
    tz = (c['base'] - H0 / 2) / c['ppm']; th = (W0 / 2 - c['xc']) / c['ppm']; d = 12
    if view == 'front': loc, rot = (th, -d, tz), (90, 0, 0)
    elif view == 'back': loc, rot = (-th, d, tz), (90, 0, 180)
    elif view == 'right': loc, rot = (-d, -th, tz), (90, 0, -90)
    elif view == 'left': loc, rot = (d, th, tz), (90, 0, 90)
    elif view == 'q34f': loc, rot = (-d * .7 + 0, -d * .7, tz), (90, 0, -45)
    elif view == 'q34b': loc, rot = (d * .7, d * .7, tz), (90, 0, 135)
    co.location = loc; co.rotation_euler = [math.radians(a) for a in rot]
for mode in MODES:
    bpy.context.view_layer.material_override = clay if mode == 'clay' else None
    for v in VIEWS:
        setup(v); sc.render.filepath = os.path.join(OUT, f'{v}_{mode}_raw.png'); bpy.ops.render.render(write_still=True); print('RENDERED', v, mode, flush=True)
open(os.path.join(OUT, 'done_' + '_'.join(MODES) + '.txt'), 'w').write('ok')
