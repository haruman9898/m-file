import bpy, sys, json
sys.path.insert(0, '/home/user/m-file/prototype/weapons/src')
from verify import verify
A = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.open_mainfile(filepath=A[0])
gun = [o for o in bpy.data.objects if o.type == 'MESH' and o.parent and o.parent.name.startswith('rifle_')]
v = verify(gun); print('REV', json.dumps({'hand_L': v['pen']['hand_L'], 'hand_R': v['pen']['hand_R'], 'fingers': v['fingers']}))
