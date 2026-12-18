import bpy, sys, json
sys.path.insert(0, '/home/user/m-file/prototype/weapons/src')
from verify3 import verify3
from verify import verify
A = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.open_mainfile(filepath=A[0]); OUT = A[1]
gun = [bpy.data.objects['machine_gun']] if 'machine_gun' in bpy.data.objects else [o for o in bpy.data.objects if o.type == 'MESH' and o.parent and o.parent.name.startswith('rifle_')]
res = {'v3': {str(r): verify3(gun, r) for r in (0.03, 0.04, 0.06)}, 'old_combinedBVH_r0.04': verify(gun)}
json.dump(res, open(OUT, 'w'), indent=1)
v = res['v3']['0.04']; print('M3', A[0], {k: x for k, x in v['pen'].items() if x[0]}, v['gun_in_body'])
