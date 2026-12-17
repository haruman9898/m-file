"""旧TRELLIS版GLBを(画像として)同角度で描画。データのみ読込、コード実行なし。
bpyenv/bin/python review_trellis.py -- <glb> <outdir> <rotZdeg> <views> <res倍率> """
import bpy, sys, os, math, json
from mathutils import Vector
A=sys.argv[sys.argv.index('--')+1:]; GLB,OUT,ROT,VIEWS,RES=A[0],A[1],float(A[2]),A[3].split(','),float(A[4])
os.makedirs(OUT,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene
bpy.ops.import_scene.gltf(filepath=GLB)
objs=[o for o in sc.objects if o.type=='MESH']
root=bpy.data.objects.new('root',None); sc.collection.objects.link(root)
for o in sc.objects:
    if o.parent is None and o is not root: o.parent=root
bpy.context.view_layer.update()
def bb():
    mn=Vector((1e9,)*3); mx=Vector((-1e9,)*3)
    for o in objs:
        for c in o.bound_box:
            w=o.matrix_world@Vector(c); mn=Vector(map(min,mn,w)); mx=Vector(map(max,mx,w))
    return mn,mx
mn,mx=bb(); print('BBOX',tuple(mn),tuple(mx),flush=True)
root.rotation_euler[2]=math.radians(ROT); bpy.context.view_layer.update()
mn,mx=bb(); s=2.06/(mx.z-mn.z); root.scale=(s,s,s); bpy.context.view_layer.update()
mn,mx=bb(); root.location=(-(mn.x+mx.x)/2,-(mn.y+mx.y)/2,-mn.z); bpy.context.view_layer.update()
mn,mx=bb(); print('NORM',tuple(mn),tuple(mx),flush=True)
sc.render.engine='CYCLES'; sc.cycles.device='CPU'; sc.cycles.samples=24; sc.cycles.use_denoising=True
sc.view_settings.view_transform='Standard'
sc.render.film_transparent=True; sc.render.image_settings.color_mode='RGBA'
W0,H0=1120,2240; sc.render.resolution_x=int(W0*RES); sc.render.resolution_y=int(H0*RES); sc.render.resolution_percentage=100
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; bg=w.node_tree.nodes['Background']; bg.inputs[0].default_value=(.55,.55,.55,1); bg.inputs[1].default_value=0.85
cam=bpy.data.cameras.new('c'); cam.type='ORTHO'; cam.ortho_scale=H0/900; co=bpy.data.objects.new('c',cam); sc.collection.objects.link(co); sc.camera=co
for name,rot,e in (('key',(-28,22,0),2.6),('fill',(-10,-35,0),0.9)):
    L=bpy.data.lights.new(name,'SUN'); L.energy=e; lo=bpy.data.objects.new(name,L); sc.collection.objects.link(lo); lo.parent=co; lo.rotation_euler=[math.radians(a) for a in rot]
tz=(2100-H0/2)/894; d=12
for v in VIEWS:
    if v=='front': loc,rot=(0,-d,tz),(90,0,0)
    elif v=='back': loc,rot=(0,d,tz),(90,0,180)
    elif v=='right': loc,rot=(-d,0,tz),(90,0,-90)
    elif v=='left': loc,rot=(d,0,tz),(90,0,90)
    co.location=loc; co.rotation_euler=[math.radians(a) for a in rot]
    sc.render.filepath=os.path.join(OUT,f'trellis_{v}_raw.png'); bpy.ops.render.render(write_still=True); print('R',v,flush=True)
