"""歩きの確認動画用レンダ。地面の市松模様をキャラの進行と同じ速度で流して「足が滑るか」を見えるようにする。
実行: bpyenv/bin/python render_walk.py -- <blend> <outdir> <cam q|s|f> <D(1周期の進行距離m)> [N=24] [loops=2]"""
import bpy,sys,math
from mathutils import Vector
a=sys.argv[sys.argv.index('--')+1:]; BL,OUT,CAM,D=a[0],a[1],a[2],float(a[3]); N=int(a[4]) if len(a)>4 else 24; LOOPS=int(a[5]) if len(a)>5 else 2
bpy.ops.wm.open_mainfile(filepath=BL); sc=bpy.context.scene
if D<=0: D=float(bpy.data.objects['rig']['walk_D'])      # walk_cycle.apply が書いた1周期の進行距離
N=sc.frame_end-sc.frame_start if N<=0 else N
sc.render.engine='CYCLES'; sc.cycles.samples=12; sc.cycles.use_denoising=False; sc.cycles.device='CPU'
sc.render.resolution_x=640; sc.render.resolution_y=640
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; bg=w.node_tree.nodes['Background']; bg.inputs[0].default_value=(0.03,0.04,0.08,1); bg.inputs[1].default_value=0.7
bpy.ops.mesh.primitive_plane_add(size=40,location=(0,0,0)); g=bpy.context.active_object
m=bpy.data.materials.new('g'); m.use_nodes=True; nt=m.node_tree; bsdf=nt.nodes['Principled BSDF']
tc=nt.nodes.new('ShaderNodeTexCoord'); mp=nt.nodes.new('ShaderNodeMapping'); ck=nt.nodes.new('ShaderNodeTexChecker')
ck.inputs['Color1'].default_value=(0.62,0.68,0.78,1); ck.inputs['Color2'].default_value=(0.30,0.35,0.45,1); ck.inputs['Scale'].default_value=1.0/(D/2)  # 1マス ≈ D/2 (2マス=D で1周期ぶん流れて継ぎ目なくループ)
nt.links.new(tc.outputs['Object'],mp.inputs['Vector']); nt.links.new(mp.outputs['Vector'],ck.inputs['Vector']); nt.links.new(ck.outputs['Color'],bsdf.inputs['Base Color'])
bsdf.inputs['Roughness'].default_value=0.9
g.data.materials.append(m)
def light(kind,loc,energy,col,rot=None,size=None):
    d=bpy.data.lights.new('l',kind); d.energy=energy; d.color=col
    if size: d.size=size
    o=bpy.data.objects.new('l',d); sc.collection.objects.link(o); o.location=loc
    if rot: o.rotation_euler=rot
    return o
light('SUN',(0,0,5),2.4,(0.6,0.7,1.0),(math.radians(50),0,math.radians(-35)))
light('AREA',(1.8,-2.5,2.2),400,(1.0,0.62,0.30),size=2.0).rotation_euler=(math.radians(60),0,math.radians(30))
c=bpy.data.cameras.new('c'); c.lens=50; co=bpy.data.objects.new('c',c); sc.collection.objects.link(co); sc.camera=co
if CAM=='q': co.location=(2.7,-3.2,1.35); look=Vector((0,0,0.95))
elif CAM=='f': co.location=(0.5,-5.6,1.3); look=Vector((0,0,0.95))
else: co.location=(4.0,0,1.0); look=Vector((0,0,0.9))
co.rotation_euler=(look-co.location).to_track_quat('-Z','Y').to_euler()
# ground flows backward (+Y) at the walk speed => character appears to walk -Y
total=N*LOOPS
for i in range(total):
    f=1+(i%N); sc.frame_set(f)
    mp.inputs['Location'].default_value=(0, -D*i/N, 0)   # マッピングは座標に加算するので、模様は -location 方向へ動く。キャラは -Y へ進むので模様は +Y へ流す
    sc.render.filepath=f'{OUT}/f{i:03d}.png'; bpy.ops.render.render(write_still=True)
