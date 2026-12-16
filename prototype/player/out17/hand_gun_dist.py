import bpy, sys
from mathutils.bvhtree import BVHTree
bpy.ops.wm.open_mainfile(filepath=sys.argv[sys.argv.index('--')+1]); bpy.context.scene.frame_set(1); bpy.context.view_layer.update(); dg=bpy.context.evaluated_depsgraph_get()
ev=bpy.data.objects['machine_gun'].evaluated_get(dg); me=ev.to_mesh(); me.transform(ev.matrix_world); g=BVHTree.FromPolygons([v.co[:] for v in me.vertices],[p.vertices[:] for p in me.polygons])
out=[]
for sd in 'RL':
    o=bpy.data.objects['hand_'+sd]; e=o.evaluated_get(dg); m=e.to_mesh(); m.transform(e.matrix_world)
    for fn in ('Index','Middle','Ring','Pinky','Thumb'):
        for seg in '23':
            ids=[v.index for v in o.data.vertices for gg in v.groups if o.vertex_groups[gg.group].name.endswith(fn+seg)]
            out.append('%s%s%s=%.3f'%(sd,fn[:2],seg,min(g.find_nearest(m.vertices[i].co)[3] for i in ids)))
print('DIST',' '.join(out))
