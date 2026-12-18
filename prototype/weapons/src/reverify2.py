import bpy, sys, json
sys.path.insert(0, '/home/user/m-file/prototype/weapons/src')
from verify2 import verify2
A = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.open_mainfile(filepath=A[0])
gun = [o for o in bpy.data.objects if o.type == 'MESH' and o.parent and o.parent.name.startswith('rifle_')]
for rad in (0.04, 0.06):
    v = verify2(gun, rad); print('REV2', rad, json.dumps({k: v['pen'][k][:2] for k in v['pen'] if v['pen'][k][0]}), v['gun_in_body'], {k: v['pen'][k][2] for k in ('hand_L','hand_R') if v['pen'][k][0]})
