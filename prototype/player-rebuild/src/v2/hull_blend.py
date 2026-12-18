import bpy, sys
A = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.obj_import(filepath=A[0], forward_axis='Y', up_axis='Z'); o = bpy.context.selected_objects[0]
m = bpy.data.materials.new('g'); m.use_nodes = True; o.data.materials.append(m)
bpy.ops.wm.save_as_mainfile(filepath=A[1])
