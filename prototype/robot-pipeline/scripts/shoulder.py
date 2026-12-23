"""肩武器(固定): python shoulder.py -- --dir weapons/missile01 --spec rig_spec.json
<dir>/input/raw.glb と mount.json から out/{game,high}/missile.glb と attach.json を作る。
向きは「構え(pose)のときに正面」。原点は本体の底面中央、座標は構えの世界と同じ向き。
mount.json の bottom_center と anchor_from_bottom は Blender 座標(x=左, -y=前, z=上)、構えの姿勢での位置。"""
import os,sys,json,math
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
from weapon_common import lowpoly_bake,ntris
from mathutils import Vector as V,Quaternion as Q,Matrix as M
from mathutils.bvhtree import BVHTree
a=args('dir','spec')
S=json.load(open(a.spec,encoding='utf-8'));J=S['joints'];Bn=S['bones'];B=S['bake']
C_=json.load(open(a.dir+'/mount.json',encoding='utf-8'))
R={n:Q(q) for n,q in json.load(open(os.path.join(a.dir,C_['pose'])))['R'].items()}
P={}
def pos(n):
    if n not in P: P[n]=bl(J[n]) if not Bn[n] else pos(Bn[n])+R.get(Bn[n],Q())@(bl(J[n])-bl(J[Bn[n]]))
    return P[n]
for n in Bn: pos(n)
bpy.ops.wm.read_factory_settings(use_empty=True);sc=bpy.context.scene;sc.render.engine='CYCLES'
def load(path):
    old=set(sc.objects);bpy.ops.import_scene.gltf(filepath=path)
    o=[o for o in set(sc.objects)-old if o.type=='MESH'][0];bpy.context.view_layer.update()
    o.data.transform(o.matrix_world);o.matrix_world=M();o.rotation_mode='QUATERNION';return o
hi=load(a.dir+'/input/raw.glb')
# 本体から離れて浮いた小片(アンテナの片方)を消す
bm=bmesh.new();bm.from_mesh(hi.data);bm.verts.ensure_lookup_table()
key={};group=[key.setdefault(tuple(round(c,5) for c in v.co),len(key)) for v in bm.verts]
root=list(range(len(key)))
def find(i):
    while root[i]!=i: root[i]=root[root[i]];i=root[i]
    return i
for e in bm.edges:
    x,y=find(group[e.verts[0].index]),find(group[e.verts[1].index])
    if x!=y: root[x]=y
size={}
for i in range(len(key)): size[find(i)]=size.get(find(i),0)+1
drop=[v for v in bm.verts if size[find(group[v.index])]<C_['drop_islands_under']]
print('DROP verts',len(drop));bmesh.ops.delete(bm,geom=drop,context='VERTS');bm.to_mesh(hi.data);bm.free()
co=[v.co for v in hi.data.vertices];lo_=V(map(min,zip(*co)));hi_=V(map(max,zip(*co)));c=(lo_+hi_)/2
hi.data.transform(M.Translation((-c.x,-c.y,-lo_.z)));hi.data.transform(M.Scale(C_['width']/(hi_.x-lo_.x),4))
# 背中からの支え(胴の表面 → 本体の底の受け板)
bottom=V(C_['bottom_center'])
torso=load('out/high/slot_torso.glb');torso.data.calc_loop_triangles()
tb=BVHTree.FromPolygons([R['spine']@v.co+P['spine'] for v in torso.data.vertices],[tuple(t.vertices) for t in torso.data.loop_triangles])
hit=tb.find_nearest(bottom+V(C_['anchor_from_bottom']));A=hit[0]-bottom;N=hit[1].normalized()
bpy.data.objects.remove(torso)
PARTS={}
def mat(name,rgb,rough,metal):
    m=bpy.data.materials.new(name);m.use_nodes=True;b=m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=(*[(x/255)**2.2 for x in rgb],1);b.inputs['Roughness'].default_value=rough;b.inputs['Metallic'].default_value=metal;return m
DARK=mat('mount_frame',(49,49,47),0.44,0.05);PIN=mat('mount_pin',(72,73,74),0.45,0.3)   # ポッドの脚の実測色
made=[]
def obj(bm,m):
    me=bpy.data.meshes.new('b');bm.to_mesh(me);bm.free();me.materials.append(m)
    o=bpy.data.objects.new('b',me);sc.collection.objects.link(o);made.append(o);return o
def cyl(p0,p1,r,m,seg=12):
    d=p1-p0;bm=bmesh.new();bmesh.ops.create_cone(bm,cap_ends=True,segments=seg,radius1=r,radius2=r,depth=d.length)
    q=d.to_track_quat('Z','Y')
    for v in bm.verts: v.co=(p0+p1)/2+q@v.co
    obj(bm,m)
def plate(center,size_,q=Q()):
    bm=bmesh.new();bmesh.ops.create_cube(bm,size=1)
    for v in bm.verts: v.co=center+q@V((v.co.x*size_[0],v.co.y*size_[1],v.co.z*size_[2]))
    bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
    bmesh.ops.bevel(bm,geom=list(bm.edges),offset=0.004,segments=1,affect='EDGES');obj(bm,DARK)
top=V(C_.get('arm_top',(-0.03,0.085,-0.008)))
plate(V((-0.008,0.012,-0.006)),(0.36,0.075,0.016))                   # 左右の脚の下に渡す
plate(V((top.x,top.y-0.023,-0.006)),(0.09,0.07,0.016))                        # 本体の受け板
plate(A+N*0.008,(0.085,0.085,0.022),N.to_track_quat('Z','Y'))      # 胴側の台座
knee=(A+N*0.05)*0.5+top*0.5+V(C_['knee_offset'])
for p0,p1 in ((A+N*0.012,knee),(knee,top)): cyl(p0,p1,0.020,DARK)
cyl(A+N*0.012+V((0.028,0,0)),top+V((0.05,0,-0.004)),0.008,PIN,8)        # 補助の支柱
for p in (A+N*0.02,knee,top+V((0,0,-0.006))): cyl(p-V((0.032,0,0)),p+V((0.032,0,0)),0.019,PIN)
for o in made:                                                     # 胴と重なる部品を部品別に数える
    o.data.calc_loop_triangles()
    k=len(BVHTree.FromPolygons([bottom+v.co for v in o.data.vertices],[tuple(x.vertices) for x in o.data.loop_triangles]).overlap(tb))
    if k: PARTS[made.index(o)]=k
print('TORSO_by_part(0,1=受け板 2=台座 3,4=腕 5=補助 6,7,8=軸)',PARTS)
if os.environ.get('PROBE'): sys.exit(0)
bpy.ops.object.select_all(action='DESELECT')
for o in made: o.select_set(True)
bpy.context.view_layer.objects.active=made[0];bpy.ops.object.join();bracket=made[0];bracket.name=bracket.data.name='mount'
print('ANCHOR',[round(v,3) for v in hit[0]],'bracket_tris',ntris(bracket))
errors=[]
for var in ('game','high'):
    bracket.hide_render=True                                        # 焼き込みに影を落とさない
    n=lowpoly_bake(hi,'missile',var,C_['tris'][var]-ntris(bracket),C_['texture'][var],B,f'{a.dir}/out/{var}/missile.glb',extra=(bracket,))
    if n>C_['tris'][var]: errors.append(f'{var}: 三角形 {n} が上限超過')
q=R[C_['bone']].inverted();p=q@(bottom-P[C_['bone']])
yup=lambda v:[round(x,5) for x in (v[0],v[2],-v[1])]
json.dump({'_':'missile は bone の子にして position と quaternion を入れる。構え(attach の pose)のとき正面を向く。',
           'attach':{'bone':C_['bone'],'position':yup(p),'quaternion':[round(x,5) for x in (q.x,q.z,-q.y,q.w)]}},
          open(a.dir+'/attach.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
# 当たりの確認(構えの姿勢。歩き・走りも上半身は同じ位置関係)
bpy.ops.wm.read_factory_settings(use_empty=True);sc=bpy.context.scene
def tree(o,p_,q_):
    o.data.calc_loop_triangles();return BVHTree.FromPolygons([q_@v.co+p_ for v in o.data.vertices],[tuple(t.vertices) for t in o.data.loop_triangles])
old=set(sc.objects);bpy.ops.import_scene.gltf(filepath=a.dir+'/out/high/missile.glb');bpy.context.view_layer.update()
ws=[o for o in sc.objects if o.type=='MESH']
trees={o.name.split('.')[0]:None for o in ws}
for o in ws: o.data.transform(o.matrix_world);o.parent=None;o.matrix_world=M();trees[o.name.split('.')[0]]=tree(o,bottom,Q())
local={}                     # 読み込んだ頂点(原点=本体の底面中央)
for o in ws: local[o.name.split('.')[0]]=([v.co.copy() for v in o.data.vertices],[tuple(x.vertices) for x in o.data.loop_triangles])
q=R[C_['bone']].inverted();p=q@(bottom-P[C_['bone']])
P0={n:bl(J[n]) for n in Bn}
poses={'aim':(P,R,bottom,Q()),'stand':(P0,{},P0['spine']+p,q)}   # 立ち姿は全ての骨が無回転
for part in ('slot_head','slot_arm_L_upper','slot_arm_L_fore','slot_arm_L_hand','slot_torso'):
    o=load(f'out/high/{part}.glb');b=S['parts'][part]['bone']
    for pose,(P_,R_,org,rot) in poses.items():
        t_=tree(o,P_[b],R_.get(b,Q()))
        hits={k:len(BVHTree.FromPolygons([rot@v+org for v in vs],tri).overlap(t_)) for k,(vs,tri) in local.items()};print('HIT',pose,part,hits)
        if part!='slot_torso' and any(hits.values()): errors.append(f'{pose}: {part} と重なる {hits}')
for e in errors: print('ERROR',e)
if errors: sys.exit(1)
