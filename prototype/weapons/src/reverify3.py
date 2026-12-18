import bpy, sys, json
sys.path.insert(0, '/home/user/m-file/prototype/weapons/src')
from verify3 import verify3
A = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.open_mainfile(filepath=A[0])
gun = [o for o in bpy.data.objects if o.type == 'MESH' and o.parent and o.parent.name.startswith('rifle_')]
res = {}
for rad in ([float(a) for a in A[1].split(',')] if len(A) > 1 else [0.04]):
    v = verify3(gun, rad); res[str(rad)] = v
    print('REV3', rad, json.dumps({k: v['pen'][k] for k in v['pen'] if v['pen'][k][0]}), v['gun_in_body'], v['fingers'])
if len(A) > 2: json.dump(res, open(A[2], 'w'), indent=1)
