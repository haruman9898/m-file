"""銃ローカル座標の部位（グリップ位置などをメッシュから測る）。 bpy python gun_regions.py -- <gun.glb>"""
import bpy, sys, numpy as np
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=sys.argv[-1])
o = [x for x in bpy.data.objects if x.type == 'MESH'][0]; M = o.matrix_world
vs = np.array([(M @ v.co)[:] for v in o.data.vertices]); print('BBOX', vs.min(0).round(3), vs.max(0).round(3))
for y in (-.45, -.38, -.3, -.25, -.2, -.15, -.1, 0, .1, .2, .25, .3):
    m = np.abs(vs[:, 1] - y) < .03
    if m.any(): print('Y', y, 'zmin %.3f zmax %.3f xmin %.3f xmax %.3f n=%d' % (vs[m, 2].min(), vs[m, 2].max(), vs[m, 0].min(), vs[m, 0].max(), m.sum()))
g = vs[(vs[:, 1] > .19) & (vs[:, 1] < .29) & (vs[:, 2] < -.04)]
print('PISTOLGRIP n', len(g), 'centroid', g.mean(0).round(3) if len(g) else None, 'ymin/max', g[:, 1].min().round(3) if len(g) else '', g[:, 1].max().round(3) if len(g) else '')
