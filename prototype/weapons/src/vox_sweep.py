import bpy, sys, json
sys.path.insert(0, '/home/user/m-file/prototype/weapons/src')
from verify3 import verify3
A = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.open_mainfile(filepath=A[0])
gun = [o for o in bpy.data.objects if o.type == 'MESH' and o.parent and o.parent.name.startswith('rifle_')]
for vox in (0.0015, 0.004, 0.006):
    v = verify3(gun, 0.04, vox); print('VOX', vox, json.dumps({k: v['pen'][k] for k in v['pen'] if v['pen'][k][0]}), v['gun_in_body'])
