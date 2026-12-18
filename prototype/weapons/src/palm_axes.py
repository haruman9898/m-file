"""姿勢つき blend から 手のひら点・向きを銃ローカルで出す。Z=掌から外向き(押す向き)、Y=指先方向(ロボットの grip_R 規約)。bpyenv/bin/python palm_axes.py -- <blend> <out.json> [mg]"""
import bpy, sys, json
from mathutils import Vector, Matrix
A = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.open_mainfile(filepath=A[0]); MG = len(A) > 2
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
dg = bpy.context.evaluated_depsgraph_get(); ae = arm.evaluated_get(dg); AW = arm.matrix_world
if MG: Mi = Matrix.Translation(-Vector((-0.204, -0.368, 1.502)))      # mg_ref.py と同じ平行移動(ワールド→銃ローカル)
else:
    root = [o for o in bpy.data.objects if o.type == 'EMPTY' and o.name.startswith('rifle_')][0]; Mi = root.matrix_world.inverted()
out = {}
for s, sg in (('Right', 1.0), ('Left', -1.0)):
    h = ae.pose.bones['mixamorig:%sHand' % s]; m = ae.pose.bones['mixamorig:%sHandMiddle1' % s]; hr = arm.data.bones['mixamorig:%sHand' % s]; mr = arm.data.bones['mixamorig:%sHandMiddle1' % s]
    f0 = (mr.head_local - hr.head_local).normalized(); n0 = Vector((sg, 0, 0)); n0 = (n0 - n0.dot(f0) * f0).normalized()   # 休止姿勢: 掌は体の内側(右=+X, 左=-X)を向く
    Rrest = (AW @ hr.matrix_local).to_3x3(); Rpose = (AW @ h.matrix).to_3x3(); Q = Rpose @ Rrest.inverted()
    f = (Q @ (AW.to_3x3() @ f0)).normalized() if False else (Q @ f0).normalized(); n = (Q @ n0).normalized()
    palm = AW @ ((h.head + m.head) / 2)
    Y = Mi.to_3x3() @ f; Z = Mi.to_3x3() @ n; Y = (Y - Y.dot(Z) * Z).normalized(); X = Y.cross(Z)
    out[s] = {'palm': list(Mi @ palm), 'X': list(X), 'Y': list(Y), 'Z': list(Z)}
json.dump(out, open(A[1], 'w'), indent=1); print('AX', json.dumps(out))
