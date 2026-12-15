"""改善前後を同条件で比較するレンダー。正面・右側面・背面・銃まわり拡大(右/左前3/4)。
実行: bpyenv/bin/python render_compare.py -- <stageC_aim.blend> <出力dir> <タグ> [before=0/1]
before=1: 旧出荷の質感(Material_0 を metallic 0 / roughness .8)に戻して描く。光源・空・カメラは同一。"""
import bpy, sys, os, math
from mathutils import Vector
A = sys.argv[sys.argv.index('--') + 1:]; BL, OUT, TAG = A[:3]; BEFORE = len(A) > 3 and A[3] == '1'
os.makedirs(OUT, exist_ok=True); bpy.ops.wm.open_mainfile(filepath=BL); sc = bpy.context.scene
if BEFORE:
    for m in bpy.data.materials:
        if m.use_nodes and m.name == 'Material_0':
            for n in m.node_tree.nodes:
                if n.type == 'BSDF_PRINCIPLED': n.inputs['Metallic'].default_value = 0.0; n.inputs['Roughness'].default_value = .8
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = int(os.environ.get('SAMP', 48)); sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = 700, 1000; sc.view_settings.view_transform = 'Standard'
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; nt = w.node_tree; nt.nodes.clear()
sky = nt.nodes.new('ShaderNodeTexSky'); sky.sky_type = 'MULTIPLE_SCATTERING'; sky.sun_elevation = math.radians(38); sky.sun_rotation = math.radians(float(os.environ.get('SUNROT', 215))); sky.sun_size = math.radians(6); sky.sun_intensity = .35; sky.air_density = .04; sky.altitude = 200
bg = nt.nodes.new('ShaderNodeBackground'); bg.inputs['Strength'].default_value = float(os.environ.get('SKYS', .16)); out = nt.nodes.new('ShaderNodeOutputWorld')
BG = os.environ.get('BG', 'white')
if BG == 'dusk':   # ゲームの夕景に近い低い太陽（ロボットの正面側＝敵側にあり、背面は逆光）
    sky.sun_elevation = math.radians(9); sky.sun_rotation = math.radians(float(os.environ.get('DUSKROT', 180))); sky.sun_size = math.radians(5); sky.sun_intensity = .5; sky.air_density = 1.3; bg.inputs['Strength'].default_value = .6; sc.render.film_transparent = True; sc.render.image_settings.color_mode = 'RGBA'
lp = nt.nodes.new('ShaderNodeLightPath'); bg2 = nt.nodes.new('ShaderNodeBackground'); bg2.inputs[0].default_value = (.80, .81, .83, 1); bg2.inputs['Strength'].default_value = 1.0
mix = nt.nodes.new('ShaderNodeMixShader'); nt.links.new(lp.outputs['Is Camera Ray'], mix.inputs[0]); nt.links.new(bg.outputs[0], mix.inputs[1]); nt.links.new(bg2.outputs[0], mix.inputs[2])
nt.links.new(sky.outputs[0], bg.inputs[0]); nt.links.new(mix.outputs[0] if BG != 'dusk' else bg.outputs[0], out.inputs[0])
RIM = float(os.environ.get("RIM", 3.0))   # 背面側の弱い補助光（リムライト）
if RIM > 0:
    for loc, en in (((1.6, 4.0, 3.2), 90), ((-1.6, 3.5, 2.4), 60)):
        L = bpy.data.lights.new('rim', 'AREA'); L.energy = en * RIM; L.size = 2.2; L.color = (.82, .88, 1.0); lo = bpy.data.objects.new('rim', L); lo.location = loc
        sc.collection.objects.link(lo); lo.rotation_euler = (Vector((0, 0, 1.0)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
cam = bpy.data.cameras.new('c'); cam.type = 'ORTHO'; co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
gun = bpy.data.objects.get('machine_gun')
def gun_center():
    bpy.context.view_layer.update(); ws = [gun.matrix_world @ Vector(c) for c in gun.bound_box]; return sum(ws, Vector()) / 8
def shoot(name, loc, rot, scale):
    cam.ortho_scale = scale; co.location = loc; co.rotation_euler = [math.radians(a) for a in rot]; sc.render.filepath = os.path.join(OUT, f'{TAG}_{name}.png'); bpy.ops.render.render(write_still=True)
shoot('front', (0, -8, 1.1), (90, 0, 0), 2.6); shoot('right', (-8, 0, 1.1), (90, 0, -90), 2.6); shoot('back', (0, 8, 1.1), (90, 0, 180), 2.6)
shoot('panel', (0.17, -8, 1.0), (90, 0, 0), .55)
if gun:
    c = gun_center(); d = Vector((-8, 0, 0)); shoot('gun_right', c + d, (90, 0, -90), float(os.environ.get('GUNSC', 1.7)))
    import mathutils
    def aim(loc):   # 3/4 視点
        co.location = loc; dv = c - Vector(loc); co.rotation_euler = dv.to_track_quat('-Z', 'Y').to_euler()
    aim(c + Vector((4.5, -5.0, 2.2))); cam.ortho_scale = float(os.environ.get('GUNSC', 1.7)); sc.render.filepath = os.path.join(OUT, f'{TAG}_gun_3q.png'); bpy.ops.render.render(write_still=True)
print('RENDERED', TAG)
