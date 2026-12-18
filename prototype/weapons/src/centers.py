import bpy, sys
A = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.open_mainfile(filepath=A[0])
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
dg = bpy.context.evaluated_depsgraph_get(); ae = arm.evaluated_get(dg)
out = []
for s in ('Right', 'Left'):
    h = ae.pose.bones['mixamorig:%sHand' % s]; m = ae.pose.bones['mixamorig:%sHandMiddle1' % s]
    c = arm.matrix_world @ ((h.head + m.head) / 2)
    out.append('%.3f,%.3f,%.3f' % tuple(c))
print('CENTERS', out[0], out[1])
