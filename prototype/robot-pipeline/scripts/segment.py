"""部位の切り分け確認(色分け)。
blender -b -P segment.py -- --input raw.glb --spec rig_spec.json --outdir out
(bpy を入れた Python でも: python segment.py -- --input ...)
"""
import bpy,bmesh,sys,json,math,argparse,colorsys,collections,mathutils
import numpy as np
ap=argparse.ArgumentParser();[ap.add_argument(a,required=True) for a in ('--input','--spec','--outdir')]
a=ap.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:])
S=json.load(open(a.spec,encoding='utf-8'))
bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=a.input)
sc=bpy.context.scene;o=[x for x in sc.objects if x.type=='MESH'][0];me=o.data
bm=bmesh.new();bm.from_mesh(me);bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=1e-5)
# 規格座標へ: 足底 y=0, 高さ=height, 前後は外接箱の中央
P=np.array([v.co[:] for v in bm.verts]);lo,hi=P.min(0),P.max(0)
k=S['height']/(hi[2]-lo[2]);x0=S['source']['mirror_plane_x'];cy=(lo[1]+hi[1])/2
for v in bm.verts:
  c=v.co;v.co=((c.x-x0)*k,(c.y-cy)*k,(c.z-lo[2])*k)
bm.normal_update();bm.faces.ensure_lookup_table();bm.faces.index_update()
C=np.array([f.calc_center_median()[:] for f in bm.faces])
x,y,z=C[:,0],C[:,2],-C[:,1]  # Blender Z-up -> 規格 Y-up
names=list(S['parts']);lab=np.full(len(C),-1)
for r in S['regions']:
  for s,side in (('L',x>=0),('R',x<0)):
    m=(lab<0)&side
    for key,val in (('ax',np.abs(x)),('y',y),('z',z)):
      if key in r: m&=(val>=r[key][0])&(val<r[key][1])
    lab[m]=names.index(r['part'].format(s=s))
lab[lab<0]=names.index(S['default_part'])
# 小さな飛び地は隣の部位へ(各部位の最大の塊以外で 1500面未満)
for _ in range(3):
  seen=np.zeros(len(C),bool);isl=collections.defaultdict(list)
  for f in bm.faces:
    if seen[f.index]: continue
    l=lab[f.index];st=[f];seen[f.index]=True;g=[];nb=collections.Counter()
    while st:
      q=st.pop();g.append(q.index)
      for e in q.edges:
        for h in e.link_faces:
          if lab[h.index]!=l: nb[lab[h.index]]+=1
          elif not seen[h.index]: seen[h.index]=True;st.append(h)
    isl[l].append((g,nb))
  for l,L in isl.items():
    L.sort(key=lambda t:-len(t[0]))
    for g,nb in L[1:]:
      if len(g)<1500 and nb: lab[g]=nb.most_common(1)[0][0]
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
