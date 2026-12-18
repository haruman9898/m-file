import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from verify import verify
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath='/home/user/m-file/prototype/weapons/rig/player-robot-rigged-gun.glb')
ao = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; act = ao.animation_data.action if ao.animation_data else None
print('action', act.name if act else None, act.frame_range[:] if act else None)
if act: bpy.context.scene.frame_set(int(act.frame_range[0]))
bpy.context.view_layer.update()
mg = bpy.data.objects['machine_gun']; v = verify([mg]); print(json.dumps(v))
json.dump(v, open('/home/user/m-file/prototype/weapons/output/mg_baseline.json', 'w'), indent=1)
bpy.ops.wm.save_as_mainfile(filepath='/home/user/m-file/prototype/weapons/output/hold_machine_gun.blend')
