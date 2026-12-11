"""retarget_clips.py の出力(GLB)を読み、各アクションの数フレームを横に並べた確認画像を作る。
実行: bpyenv/bin/python render_clips.py -- <in.glb> <outdir> [frames_per_clip=5]"""
import bpy, sys, math, os
from mathutils import Vector
A = sys.argv[sys.argv.index('--')+1:]; SRC, OUT = A[0], A[1]; K = int(A[2]) if len(A) > 2 else 5
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 6; sc.cycles.device = 'CPU'; sc.cycles.use_denoising = False
sc.render.resolution_x = 260; sc.render.resolution_y = 380
sc.world = bpy.data.worlds.new('w'); sc.world.use_nodes = True; sc.world.node_tree.nodes['Background'].inputs[0].default_value = (0.5, 0.55, 0.65, 1); sc.world.node_tree.nodes['Background'].inputs[1].default_value = 1.2
cam = bpy.data.cameras.new('c'); cam.type = 'ORTHO'; cam.ortho_scale = 2.6
co = bpy.data.objects.new('cam', cam); bpy.context.collection.objects.link(co); sc.camera = co
co.location = (3.4, -3.4, 1.0); co.rotation_euler = (math.radians(84), 0, math.radians(45))
for a in list(bpy.data.actions):
    arm.animation_data_create(); arm.animation_data.action = a
    f0, f1 = [int(x) for x in a.frame_range]
    for i in range(K):
        f = f0+round((f1-f0)*i/max(1, K-1)); sc.frame_set(f)
        sc.render.filepath = f'{OUT}/{a.name}_{i}.png'; bpy.ops.render.render(write_still=True)
    print(a.name, f0, f1)
