"""Workbench レンダ。bpyenv/bin/python render_unit.py -- <outdir(blend)> <renders dir> [tag]"""
import sys, os, math, bpy
from mathutils import Vector
A = sys.argv[sys.argv.index('--') + 1:]; OUT = os.path.abspath(A[0]); RD = os.path.abspath(A[1]); TAG = A[2] if len(A) > 2 else ''
os.makedirs(RD, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=f'{OUT}/unit_assembled.blend')
sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = int(os.environ.get('SAMPLES', 24)); sc.cycles.use_denoising = False
sc.view_settings.view_transform = 'Standard'; sc.render.film_transparent = True
sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sun.data.energy = 1.5; sc.collection.objects.link(sun); sun.rotation_euler = (math.radians(55), 0, math.radians(-30))
fill = bpy.data.objects.new('fill', bpy.data.lights.new('fill', 'SUN')); fill.data.energy = 0.6; sc.collection.objects.link(fill); fill.rotation_euler = (math.radians(70), 0, math.radians(150))
class _S: pass
sh = _S()
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.type = 'ORTHO'
def setbg(c):
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs['Color'].default_value = (*c, 1); w.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.6
def render(path, yaw, pitch, center, scale, res):
    sc.render.resolution_x, sc.render.resolution_y = res; cam.data.ortho_scale = scale
    # カメラはキャラの前(-Y)から見る = yaw0。yaw>0 でキャラの左(+X)側へ回る
    d = 6.0; yawr = math.radians(yaw); pr = math.radians(pitch)
    pos = Vector((math.sin(yawr) * math.cos(pr), -math.cos(yawr) * math.cos(pr), math.sin(pr))) * d + Vector(center)
    cam.location = pos; direction = Vector(center) - pos; cam.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = path; bpy.ops.render.render(write_still=True)
BG = {'white': (1, 1, 1), 'dark': (0.07, 0.08, 0.10)}
VIEWS = {'front': 0, 'right': -90, 'back': 180, 'left': 90, 'q34f': -35, 'q34b': 215}
setbg((0.85, 0.85, 0.87))
for vn, yaw in VIEWS.items():
    render(f'{RD}/{TAG}full_{vn}.png', yaw, 8 if vn.startswith('q') else 0, (0, 0, 1.0), 2.3, (560, 800))
CLOSE = {'close_head_q': (-30, 5, (0, -0.02, 1.78), 0.6), 'close_torso_q': (-35, 5, (0, 0.05, 1.5), 1.1), 'close_hand_L': (60, 0, (0.40, -0.05, 0.98), 0.35), 'close_hand_front': (0, 0, (0.40, -0.05, 0.98), 0.35), 'close_nozzle_back': (180, 10, (0, 0.2, 1.55), 0.7), 'close_knee_q': (40, 0, (0.18, 0, 0.6), 0.6)}
for vn, (yaw, pit, c, sca) in CLOSE.items(): render(f'{RD}/{TAG}{vn}.png', yaw, pit, c, sca, (700, 700))
# パーツ単体(白背景のみ): 他を隠して4視点
PARTS = {'head': (['head'], (0, -0.02, 1.82), 0.55), 'torso': (['torso'], (0, 0.05, 1.52), 0.95), 'arm_R': (['upperarm_R', 'forearm_R', 'hand_R'], (-0.4, 0.03, 1.38), 0.95),
         'legs': (['pelvis', 'thigh_L', 'shin_L', 'foot_L', 'thigh_R', 'shin_R', 'foot_R'], (0, 0, 0.65), 1.45)}
for pn, (names, c, sca) in PARTS.items():
    for o in bpy.data.objects:
        if o.type == 'MESH': o.hide_render = o.name not in names
    for vn, yaw in (('front', 0), ('right', -90), ('back', 180), ('left', 90)):
        render(f'{RD}/{TAG}part_{pn}_{vn}.png', yaw, 0, c, sca, (420, 560))

# ---- master比較用: master のパネルと同縮尺・同基準で正射影レンダ (行90..1350) ----
import json
FR = json.load(open('/home/user/m-file/prototype/initial-unit/work/frame.json')); K = FR['K']; GY = FR['GY']
for o in bpy.data.objects:
    if o.type == 'MESH': o.hide_render = False
setbg((0.85, 0.85, 0.87))
zc = (GY - 720) * K
# 比較用は陰影なし(テクスチャ色そのまま)で描く: 投影の再現度を見るため
for m in bpy.data.materials:
    if not m.use_nodes: continue
    nt = m.node_tree; b = nt.nodes.get('Principled BSDF'); out = nt.nodes.get('Material Output')
    if b is None or out is None: continue
    em = nt.nodes.new('ShaderNodeEmission')
    if b.inputs['Base Color'].links: nt.links.new(b.inputs['Base Color'].links[0].from_socket, em.inputs['Color'])
    else: em.inputs['Color'].default_value = b.inputs['Base Color'].default_value
    nt.links.new(em.outputs['Emission'], out.inputs['Surface'])
sc.view_settings.view_transform = 'Standard'
for vi, (a, b) in enumerate(FR['P']):
    cc = (a + b) / 2; Wp = b - a
    if vi == 0: c = ((cc - FR['CXF']) * K, 0, zc); yaw = 0
    if vi == 1: c = (0, -(cc - FR['CYR']) * K, zc); yaw = -90
    if vi == 2: c = ((FR['CXB'] - cc) * K, 0, zc); yaw = 180
    if vi == 3: c = (0, (cc - FR['CYL']) * K, zc); yaw = 90
    render(f'{RD}/{TAG}cmp_{vi}.png', yaw, 0, c, 1260 * K, (Wp, 1260))
