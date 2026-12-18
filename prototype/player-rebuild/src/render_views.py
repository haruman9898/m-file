"""4面図と同角度のレンダリング。実行:
bpyenv/bin/python render_views.py -- <blend> <出力dir> <views,カンマ> <mat|clay|both>
env: SAMP(既定32) RES(解像度倍率 既定1) 
光源はカメラ追従（どのビューも同じ当て方）。透過PNGを出力(_raw)。white/dusk合成は compose.py。"""
import bpy, sys, os, math, json
from mathutils import Vector, Matrix
A = sys.argv[sys.argv.index('--') + 1:]
BL, OUT, VIEWS, MODES = A[:4]; VIEWS = VIEWS.split(','); MODES = ['mat', 'clay'] if MODES == 'both' else MODES.split('+')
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
# ---------- R10: 接地影(影キャッチャーの床)と夕景(実際に夕景の光で照らす) ----------
from mathutils import Euler
P0V = {'front': (0, -0.215, 0), 'back': (0, 0.17, 0), 'right': (-0.37, 0, 0), 'left': (0.37, 0, 0), 'q34f': (-0.37, -0.215, 0), 'q34b': (0.37, 0.17, 0)}
def pitch_cam(p, view='front'):
    """カメラを p 度だけ俯角にし、床点(0,0,0)の画面位置は水平カメラと同じに保つ"""
    P0 = Vector(P0V.get(view, (0, 0, 0))); R0 = co.matrix_world.to_3x3(); up0 = R0 @ Vector((0, 1, 0)); v0 = (P0 - co.location).dot(up0)
    e = Euler(co.rotation_euler); e.x -= math.radians(p); co.rotation_euler = e; bpy.context.view_layer.update()
    up1 = co.matrix_world.to_3x3() @ Vector((0, 1, 0)); v1 = (P0 - co.location).dot(up1); co.location = co.location + up1 * (v1 - v0); bpy.context.view_layer.update()
def cam_light_world(name, lv, energy, size, color):
    """カメラ座標系での光の進行方向 lv(右=+x,上=+y,前=-z)の太陽光。水平カメラ基準で作り、ワールド固定にする"""
    L = bpy.data.lights.new(name, 'SUN'); L.energy = energy; L.angle = math.radians(size); L.color = color
    lo = bpy.data.objects.new(name, L); sc.collection.objects.link(lo)
    Rc = Euler(co.rotation_euler); Rc = Rc.to_matrix(); d = Rc @ Vector(lv).normalized()
    lo.rotation_euler = Vector((0, 0, -1)).rotation_difference(d).to_euler(); return lo
def setup_mode(mode):
    """mode ごとにライト/ワールド/背景を切り替える"""
    for o in [o for o in sc.objects if o.name.startswith(('key', 'fill', 'sh_', 'dk_', 'floor', 'backdrop'))]:
        if o.type == 'LIGHT' and o.name in ('key', 'fill'): o.hide_render = (mode in ('shadow', 'dusk'))
        elif o.name.startswith(('sh_', 'dk_', 'floor', 'backdrop')): bpy.data.objects.remove(o, do_unlink=True)
    for o in sc.objects:
        if o.type == 'MESH' and not o.name.startswith(('floor', 'backdrop')): o.visible_camera = (mode != 'shadow')
    sc.render.film_transparent = (mode != 'dusk')
    if mode != 'dusk' and len(cr.color_ramp.elements) == 5:
        for e_ in list(cr.color_ramp.elements)[2:]: cr.color_ramp.elements.remove(e_)
        cr.color_ramp.elements[0].position = 0; cr.color_ramp.elements[0].color = (0.9, 0.9, 0.9, 1); cr.color_ramp.elements[1].position = 1; cr.color_ramp.elements[1].color = (0.18, 0.18, 0.18, 1)
    bg = nt.nodes['Background']; mp_ = [n for n in nt.nodes if n.type == 'MAP_RANGE'][0]
    if mode == 'dusk':
        els = cr.color_ramp.elements
        while len(els) < 5: els.new(0.5)
        for el, (pz, cc) in zip(sorted(els, key=lambda e: e.position) if False else els, [(0.0, (0.10, 0.14, 0.30)), (0.35, (0.34, 0.34, 0.46)), (0.5, (0.85, 0.52, 0.32)), (0.56, (0.42, 0.26, 0.2)), (1.0, (0.05, 0.04, 0.035))]): el.position = pz; el.color = (*cc, 1)
        bg.inputs['Strength'].default_value = float(os.environ.get('DENV', 0.9))
        # 暖かい低い太陽(前左・仰角約10度) + 空からの寒色リム(右奥上)
        cam_light_world('dk_sun', (0.55, -0.17, -0.82), float(os.environ.get('DSUN', 5.5)), 3, (1.0, 0.82, 0.68))
        cam_light_world('dk_rim', (-0.5, -0.45, 0.2), float(os.environ.get('DRIM', 3.2)), 20, (0.6, 0.72, 1.0))
        # 夕景の背景(画面と同寸の発光グラデーション板。正射影では世界の背景が単色になるため)
        bpy.ops.mesh.primitive_plane_add(size=1); bd = bpy.context.active_object; bd.name = 'backdrop'
        bd.scale = (W0 / CALV['ppm'], H0 / CALV['ppm'], 1); bd.parent = co; bd.location = (0, 0, -40)
        m = bpy.data.materials.new('dusk_bd'); m.use_nodes = True; n2 = m.node_tree.nodes; n2.clear()
        uv = n2.new('ShaderNodeTexCoord'); sp2 = n2.new('ShaderNodeSeparateXYZ'); rp = n2.new('ShaderNodeValToRGB'); em = n2.new('ShaderNodeEmission'); oo = n2.new('ShaderNodeOutputMaterial')
        m.node_tree.links.new(uv.outputs['UV'], sp2.inputs[0]); m.node_tree.links.new(sp2.outputs['Y'], rp.inputs[0]); m.node_tree.links.new(rp.outputs[0], em.inputs[0]); m.node_tree.links.new(em.outputs[0], oo.inputs[0])
        rels = rp.color_ramp.elements
        while len(rels) < 5: rels.new(0.5)
        for el, (pz, cc) in zip(rels, ((0.0, (0.92, 0.58, 0.28)), (0.10, (0.92, 0.58, 0.28)), (0.36, (0.42, 0.33, 0.27)), (0.60, (0.20, 0.17, 0.17)), (1.0, (0.06, 0.08, 0.11)))): el.position = pz; el.color = (*cc, 1)
        em.inputs['Strength'].default_value = 1.0; bd.data.materials.append(m); bd.visible_shadow = False
    elif mode == 'shadow':
        cam_light_world('sh_sun', (0.45, -0.85, -0.3), float(os.environ.get('SSUN', 1.6)), 10, (1, 1, 1))
        bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 0)); fl = bpy.context.active_object; fl.name = 'floor'; fl.is_shadow_catcher = True
        bg.inputs['Strength'].default_value = float(os.environ.get('SENV', 1.3))
for mode in MODES:
    bpy.context.view_layer.material_override = clay if mode == 'clay' else None
    for v in VIEWS:
        CALV = CAL[v if v in CAL else 'front']
        setup(v)
        if mode in ('shadow', 'dusk') or True: pass
        setup_mode(mode)
        if mode == 'shadow': pitch_cam(float(os.environ.get('PITCH', 7)), v)
        sc.render.filepath = os.path.join(OUT, f'{v}_{mode}_raw.png'); bpy.ops.render.render(write_still=True); print('RENDERED', v, mode, flush=True)
open(os.path.join(OUT, 'done_' + '_'.join(MODES) + '.txt'), 'w').write('ok')
