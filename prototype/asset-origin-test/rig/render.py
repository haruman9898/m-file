import bpy,sys,math
from mathutils import Vector
args=sys.argv[sys.argv.index('--')+1:]; OUT=args[0]; FR=[int(x) for x in args[1].split(',')]; CAM=args[2] if len(args)>2 else 'q'
bpy.ops.wm.open_mainfile(filepath='/tmp/claude-0/s/306325853850/scratchpad/rig/out/rigged.blend')
sc=bpy.context.scene
sc.render.engine='CYCLES'; sc.cycles.samples=16; sc.cycles.use_denoising=False; sc.cycles.device='CPU'
sc.render.resolution_x=720; sc.render.resolution_y=720
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; bg=w.node_tree.nodes['Background']; bg.inputs[0].default_value=(0.02,0.03,0.06,1); bg.inputs[1].default_value=0.6
bpy.ops.mesh.primitive_plane_add(size=30,location=(0,0,0)); g=bpy.context.active_object
m=bpy.data.materials.new('g'); m.use_nodes=True; m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(0.55,0.62,0.72,1); m.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=0.9; g.data.materials.append(m)
def light(kind,loc,energy,col,rot=None,size=None):
    d=bpy.data.lights.new('l',kind); d.energy=energy; d.color=col
    if size: d.size=size
    o=bpy.data.objects.new('l',d); sc.collection.objects.link(o); o.location=loc
    if rot: o.rotation_euler=rot
    return o
light('SUN',(0,0,5),2.2,(0.55,0.68,1.0),(math.radians(50),0,math.radians(-35)))
light('AREA',(1.8,-2.5,2.2),400,(1.0,0.62,0.30),size=2.0).rotation_euler=(math.radians(60),0,math.radians(30))
c=bpy.data.cameras.new('c'); c.lens=50; co=bpy.data.objects.new('c',c); sc.collection.objects.link(co); sc.camera=co
if CAM=='q': co.location=(3.6,-4.4,1.5); look=Vector((0,0,0.95))
else: co.location=(5.5,0,1.1); look=Vector((0,0,0.9))
d=look-co.location; co.rotation_euler=d.to_track_quat('-Z','Y').to_euler()
for f in FR:
    sc.frame_set(f); sc.render.filepath=f'{OUT}/f{f:03d}.png'; bpy.ops.render.render(write_still=True)
