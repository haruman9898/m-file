"""GLBを空シーンに再インポートして、ノード名/ワールド原点/親子/総面数を表示。実行: bpyenv/bin/python verify_glb.py -- <glb>"""
import bpy, sys
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=sys.argv[sys.argv.index('--') + 1])
dg = bpy.context.evaluated_depsgraph_get(); tot = 0
for o in sorted(bpy.data.objects, key=lambda o: o.name):
    w = o.matrix_world.translation; n = 0
    if o.type == 'MESH': n = len(o.evaluated_get(dg).data.polygons); tot += n
    print(f'{o.name:14s} type={o.type:6s} origin=({w.x:+.3f},{w.y:+.3f},{w.z:+.3f}) parent={o.parent.name if o.parent else "-":14s} faces={n}')
print('TOTAL faces (tri-ish glTF import):', tot)
