"""bpyenv/bin/python render_weapons.py -- <blend> <outdir> <tag> <views,...> <modes mat+clay+dusk+white>
views: right left front back top q34f q34b  (right=ロボットの右=-X側から見た側面, front=銃口側(-Y)から)
正射影(q34 は斜め)。解像度 1500x600, 1000px/m。"""
import bpy, sys, os, math, numpy as np
from mathutils import Vector, Matrix
A = sys.argv[sys.argv.index('--') + 1:]; BL, OUT, TAG, VIEWS, MODES = A[:5]; VIEWS = VIEWS.split(','); MODES = MODES.split('+')
SAMP = int(os.environ.get('SAMP', 24)); os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=BL); sc = bpy.context.scene
meshes = [o for o in bpy.data.objects if o.type == 'MESH']
pts = np.array([tuple(o.matrix_world @ v.co) for o in meshes for v in o.data.vertices]); lo, hi = pts.min(0), pts.max(0); ctr = (lo + hi) / 2
if os.environ.get('CENTER'): ctr = np.array([float(v) for v in os.environ['CENTER'].split(',')])
sc.render.engine = 'CYCLES'; sc.view_settings.view_transform = 'Standard'; sc.cycles.samples = SAMP; sc.cycles.device = 'CPU'; RW, RH = [int(v) for v in os.environ.get('RES', '1500,600').split(',')]; sc.render.resolution_x = RW; sc.render.resolution_y = RH; sc.render.film_transparent = False
try: sc.cycles.use_denoising = True
except Exception: pass
DIRS = {'right': ((1, 0, 0), (0, 0, 1)), 'left': ((-1, 0, 0), (0, 0, 1)), 'front': ((0, 1, 0), (0, 0, 1)), 'back': ((0, -1, 0), (0, 0, 1)), 'top': ((0, 0, -1), (-1, 0, 0)),
        'q34f': ((0.62, 0.62, -0.48), (0, 0, 1)), 'q34b': ((0.62, -0.62, -0.48), (0, 0, 1))}
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.type = 'ORTHO'
def aim(obj, direction, up):
    d = Vector(direction).normalized(); obj.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    # up 指定
    z = -d; x = Vector(up).cross(z).normalized() if abs(Vector(up).dot(z)) < 0.99 else Vector((1, 0, 0)); y = z.cross(x)
    obj.rotation_euler = Matrix((x, y, z)).transposed().to_euler()
def clear_lights():
    for o in [o for o in bpy.data.objects if o.type == 'LIGHT']: bpy.data.objects.remove(o, do_unlink=True)
def sun(name, direction, energy, color=(1, 1, 1), angle=0.15):
    l = bpy.data.lights.new(name, 'SUN'); l.energy = energy; l.color = color; l.angle = angle
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); aim(o, direction, (0, 0, 1)); return o
def world(top, bot, strength):
    w = bpy.data.worlds.new('w'); w.use_nodes = True; nt = w.node_tree; nt.nodes.clear()
    tc = nt.nodes.new('ShaderNodeTexCoord'); sep = nt.nodes.new('ShaderNodeSeparateXYZ'); ramp = nt.nodes.new('ShaderNodeValToRGB'); bg = nt.nodes.new('ShaderNodeBackground'); out = nt.nodes.new('ShaderNodeOutputWorld')
    mp = nt.nodes.new('ShaderNodeMapRange'); mp.inputs['From Min'].default_value = -0.6; mp.inputs['From Max'].default_value = 0.8
    nt.links.new(tc.outputs['Generated'] if False else tc.outputs['Window'], sep.inputs[0])
    ramp.color_ramp.elements[0].color = (*bot, 1); ramp.color_ramp.elements[1].color = (*top, 1)
    nt.links.new(sep.outputs[1], mp.inputs['Value']); nt.links.new(mp.outputs[0], ramp.inputs['Fac']); nt.links.new(ramp.outputs[0], bg.inputs['Color']); bg.inputs['Strength'].default_value = strength; nt.links.new(bg.outputs[0], out.inputs[0])
    sc.world = w
def flat_world(col, s):
    w = bpy.data.worlds.new('w'); w.use_nodes = True; b = w.node_tree.nodes['Background']; b.inputs['Color'].default_value = (*col, 1); b.inputs['Strength'].default_value = s; sc.world = w
clay = bpy.data.materials.new('clay'); clay.use_nodes = True; cb = clay.node_tree.nodes['Principled BSDF']; cb.inputs['Base Color'].default_value = (0.5, 0.5, 0.5, 1); cb.inputs['Roughness'].default_value = 0.6; cb.inputs['Metallic'].default_value = 0.0
orig = {o.name: [s.material for s in o.material_slots] for o in meshes}
def set_mats(mode):
    for o in meshes:
        for i, s in enumerate(o.material_slots): s.material = clay if mode == 'clay' else orig[o.name][i]
for mode in MODES:
    clear_lights()
    if mode == 'dusk':
        world((0.34, 0.36, 0.50), (0.95, 0.60, 0.34), 0.9); sun('sun', (0.5, -0.4, -0.22), 5.0, (1.0, 0.80, 0.62), 0.1); sun('rim', (-0.6, 0.6, -0.4), 2.0, (0.6, 0.72, 1.0), 0.2)
    elif mode == 'mask':
        w = bpy.data.worlds.new('w'); w.use_nodes = True; nt = w.node_tree; nt.nodes.clear()
        lp = nt.nodes.new('ShaderNodeLightPath'); b1 = nt.nodes.new('ShaderNodeBackground'); b2 = nt.nodes.new('ShaderNodeBackground'); mx = nt.nodes.new('ShaderNodeMixShader'); o = nt.nodes.new('ShaderNodeOutputWorld')
        b1.inputs['Color'].default_value = (0.8, 0.8, 0.8, 1); b1.inputs['Strength'].default_value = 0.8; b2.inputs['Color'].default_value = (1, 0, 1, 1); b2.inputs['Strength'].default_value = 1.0
        nt.links.new(lp.outputs['Is Camera Ray'], mx.inputs['Fac']); nt.links.new(b1.outputs[0], mx.inputs[1]); nt.links.new(b2.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], o.inputs[0]); sc.world = w
        sun('key', (0.35, -0.55, -0.75), 3.0)
    elif mode == 'white':
        flat_world((1, 1, 1), 1.0); sun('key', (0.35, -0.55, -0.75), 3.0); sun('fill', (-0.6, 0.4, -0.3), 1.0)
    else:
        flat_world((0.86, 0.86, 0.86), 0.8); sun('key', (0.35, -0.55, -0.75), 3.2); sun('fill', (-0.6, 0.4, -0.3), 1.0)
    set_mats('clay' if mode in ('clay', 'mask') else 'mat')
    for v in VIEWS:
        d, up = DIRS[v]; dv = Vector(d); cam.location = Vector(ctr) - dv.normalized() * 3.0; aim(cam, d, up)
        cam.data.ortho_scale = float(os.environ.get('SCALE', 1.5)); cam.data.clip_end = 20
        if v in ('q34f', 'q34b') and not os.environ.get('SCALE'): cam.data.ortho_scale = 1.45
        sc.render.filepath = os.path.join(OUT, f'{TAG}_{v}_{mode}.png'); bpy.ops.render.render(write_still=True)
print('done', TAG)
