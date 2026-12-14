"""シルエット比較用：4方向のアルファ(RGBA PNG)を描く。右=-X側から、左=+X側から。
実行: bpy python render_alpha.py -- <in.glb|in.blend> <out_prefix> [normalize(0/1)]  normalize=1: 元GLB(高さ1.0)を ×2・足元z=0 に合わせる"""
import bpy, sys, math
A = sys.argv[sys.argv.index('--') + 1:]
if A[0].endswith('.blend'): bpy.ops.wm.open_mainfile(filepath=A[0])
else:
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=A[0])
    if len(A) > 2 and A[2] == '1':
        for o in bpy.data.objects:
            if o.type == 'MESH':
                o.parent = None; o.matrix_world = __import__('mathutils').Matrix.Identity(4)
                for v in o.data.vertices: v.co = (v.co.x * 2, v.co.y * 2, v.co.z * 2 + 1)
sc = bpy.context.scene
for m in bpy.data.materials:
    if m.use_nodes:
        for n in m.node_tree.nodes:
            if n.type == 'BSDF_PRINCIPLED': n.inputs['Metallic'].default_value = 0.0; n.inputs['Roughness'].default_value = .7
cam = bpy.data.cameras.new('c'); cam.type = 'ORTHO'; cam.ortho_scale = 2.3; co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 4; sc.cycles.use_denoising = False; sc.render.film_transparent = True
sc.render.resolution_x = 520; sc.render.resolution_y = 1000; sc.view_settings.view_transform = 'Standard'
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.8, .8, .82, 1); w.node_tree.nodes['Background'].inputs[1].default_value = 1.5
views = {'front': ((0, -6, 1), (90, 0, 0)), 'right': ((-6, 0, 1), (90, 0, -90)), 'back': ((0, 6, 1), (90, 0, 180)), 'left': ((6, 0, 1), (90, 0, 90))}
for n, (l, r) in views.items():
    co.location = l; co.rotation_euler = [math.radians(a) for a in r]; sc.render.filepath = A[1] + f'_{n}.png'; sc.render.image_settings.color_mode = 'RGBA'; bpy.ops.render.render(write_still=True)
