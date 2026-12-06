"""TRELLIS等のGLBを軽くして書き出す。実行: bpyenv/bin/python glb_lite.py -- <in.glb> <out.glb> <目標三角形数> [テクスチャ幅=1024]"""
import bpy, sys
A = sys.argv[sys.argv.index('--')+1:]; SRC, DST, TRI = A[0], A[1], int(A[2]); TW = int(A[3]) if len(A) > 3 else 1024
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=SRC)
for o in [o for o in bpy.data.objects if o.type == 'MESH']:
    n = len(o.data.polygons)
    if n > TRI:
        m = o.modifiers.new('d', 'DECIMATE'); m.ratio = TRI / n; bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier='d')
    print(o.name, n, '->', len(o.data.polygons))
for im in bpy.data.images:
    if im.size[0] > TW: im.scale(TW, int(im.size[1] * TW / im.size[0]))
bpy.ops.export_scene.gltf(filepath=DST, export_format='GLB', export_image_format='JPEG', export_jpeg_quality=85)
