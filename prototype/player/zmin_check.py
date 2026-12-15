import bpy,sys
bpy.ops.wm.open_mainfile(filepath=sys.argv[-1]); dg=bpy.context.evaluated_depsgraph_get()
for n in ('foot_L','foot_R'):
    o=bpy.data.objects[n].evaluated_get(dg); me=o.to_mesh(); print('ZMIN',n,round(min((o.matrix_world@v.co).z for v in me.vertices),3))
