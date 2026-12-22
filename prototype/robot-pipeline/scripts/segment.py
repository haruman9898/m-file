"""部位の切り分け確認(色分け)。
blender -b -P segment.py -- --input raw.glb --spec rig_spec.json --outdir out
(bpy を入れた Python でも: python segment.py -- --input ...)
"""
import os,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
import colorsys
a=args('input','spec','outdir');S=json.load(open(a.spec,encoding='utf-8'))
o,bm=load_source(a.input,S);symmetrize(bm);precut(bm,S);names,lab=classify(bm,S);me=o.data;sc=bpy.context.scene
counts={n:int((lab==i).sum()) for i,n in enumerate(names)};print('faces',counts)
# 左右は同じ色
base=['head','torso','backpack','pelvis','arm_upper','arm_fore','arm_hand','legs_upper','legs_lower','legs_foot']
col={'head':(0.9,0.15,0.1),'torso':(0.15,0.4,0.9),'backpack':(1,0.85,0),'pelvis':(0.6,0.2,0.8),'arm_upper':(0.1,0.75,0.3),
 'arm_fore':(1,0.45,0),'arm_hand':(0,0.8,0.85),'legs_upper':(0.95,0.35,0.65),'legs_lower':(0.5,0.75,0.1),'legs_foot':(0.55,0.3,0.1)}
me.materials.clear()
for n in names:
  key=n.replace('slot_','').replace('legs_pelvis','pelvis').replace('_L_','_').replace('_R_','_')
  m=bpy.data.materials.new(n);m.use_nodes=True;b=m.node_tree.nodes['Principled BSDF']
  b.inputs['Base Color'].default_value=(*[c**2.2 for c in col[key]],1);b.inputs['Roughness'].default_value=0.8;me.materials.append(m)
for f in bm.faces: f.material_index=int(lab[f.index])
bm.to_mesh(me);bm.free();o.matrix_world=mathutils.Matrix()
sc.render.engine='CYCLES';sc.cycles.samples=16;sc.cycles.use_denoising=True
sc.render.resolution_x=800;sc.render.resolution_y=1200
w=bpy.data.worlds.new('w');sc.world=w;w.use_nodes=True;bg=w.node_tree.nodes['Background'];bg.inputs[0].default_value=(0.25,0.25,0.25,1);bg.inputs[1].default_value=1.6
sc.view_settings.view_transform='Standard'
l=bpy.data.lights.new('s','SUN');l.energy=2;lo_=bpy.data.objects.new('s',l);sc.collection.objects.link(lo_);lo_.rotation_euler=(math.radians(50),0,math.radians(30))
cam=bpy.data.cameras.new('c');cam.type='ORTHO';cam.ortho_scale=S['height']*1.08;co=bpy.data.objects.new('c',cam);sc.collection.objects.link(co);sc.camera=co
c=mathutils.Vector((0,0,S['height']/2))
for name,az in (('front',0),('side',90),('back',180)):
  d=mathutils.Vector((math.sin(math.radians(az)),-math.cos(math.radians(az)),0))
  co.location=c+d*5;co.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler()
  sc.render.filepath=f'{a.outdir}/parts_{name}.png';bpy.ops.render.render(write_still=True)
json.dump(counts,open(f'{a.outdir}/parts_faces.json','w'),indent=1)
