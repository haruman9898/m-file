import bpy,sys,math,numpy as np
from mathutils import Vector
OUT=sys.argv[sys.argv.index('--')+1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath='/tmp/claude-0/s/306325853850/scratchpad/tr/soldier_trellis.glb')
ob=[o for o in bpy.data.objects if o.type=='MESH'][0]
for o in list(bpy.data.objects):
    if o is not ob: bpy.data.objects.remove(o)
ob.parent=None; ob.name='soldier'
# 足元を原点に（高さ1.0 → 1.8m）
ob.scale=(1.8,1.8,1.8); ob.location=(0,0,0.9*1.0+0.0)
bpy.context.view_layer.update()
ob.data.transform(ob.matrix_world); ob.scale=(1,1,1); ob.location=(0,0,0)
me=ob.data
P=np.array([v.co[:] for v in me.vertices]); print('bbox',P.min(0),P.max(0))
zmin=P[:,2].min(); P[:,2]-=zmin
for v,p in zip(me.vertices,P): v.co=p.tolist()
# --- ボーン（1.8mスケール。正面は -Y）---
S=1.8
def pt(x,y,z): return (x*S,y*S,(z+0.5)*S)
B={ # name: (head, tail, parent)
 'hips':(pt(0,0,-0.1),pt(0,0,-0.02),None),
 'spine':(pt(0,0,-0.02),pt(0,0,0.18),'hips'),
 'chest':(pt(0,0,0.18),pt(0,0,0.31),'spine'),
 'neck':(pt(0,0,0.31),pt(0,0,0.37),'chest'),
 'head':(pt(0,0,0.37),pt(0,0,0.5),'neck'),
}
for sd,sx in (('L',1),('R',-1)):
    B['thigh'+sd]=(pt(sx*0.07,0,-0.1),pt(sx*0.07,0,-0.30),'hips')
    B['shin'+sd]=(pt(sx*0.07,0,-0.30),pt(sx*0.07,0,-0.465),'thigh'+sd)
    B['foot'+sd]=(pt(sx*0.07,0,-0.465),pt(sx*0.07,-0.09,-0.49),'shin'+sd)
    B['uarm'+sd]=(pt(sx*0.17,0,0.28),pt(sx*0.18,0,0.08),'chest')
    B['farm'+sd]=(pt(sx*0.18,0,0.08),pt(sx*0.18,0,-0.14),'uarm'+sd)
bpy.ops.object.armature_add(); arm=bpy.context.active_object; arm.name='rig'
bpy.ops.object.mode_set(mode='EDIT'); eb=arm.data.edit_bones
for b in list(eb): eb.remove(b)
for n,(h,t,p) in B.items():
    b=eb.new(n); b.head=Vector(h); b.tail=Vector(t); b.roll=0
for n,(h,t,p) in B.items():
    if p: eb[n].parent=eb[p]
bpy.ops.object.mode_set(mode='OBJECT')
# --- スキン：骨セグメントまでの距離で重み付け。腕と胴の重なりは左右位置で分ける ---
names=list(B); segs=[(np.array(B[n][0]),np.array(B[n][1])) for n in names]
def dist(p,a,b):
    ab=b-a; t=np.clip(np.dot(p-a,ab)/np.dot(ab,ab),0,1); return np.linalg.norm(p-(a+t*ab)),t
for n in names: ob.vertex_groups.new(name=n)
for v in me.vertices:
    p=np.array(v.co[:]); ds=[]
    for n,(a,b) in zip(names,segs):
        d,t=dist(p,a,b)
        w=1.0
        if n.startswith(('uarm','farm')) and abs(p[0])<0.095*S+0.0: w=3.0   # 胴の内側は腕に取られにくい
        if n.startswith(('thigh','shin','foot')) and p[2]>0.42*S+0.5*S*0: pass
        ds.append(d*w)
    ds=np.array(ds); order=np.argsort(ds)[:3]
    ws=1.0/(ds[order]+0.015)**3; ws/=ws.sum()
    for i,w in zip(order,ws):
        if w>0.02: ob.vertex_groups[names[i]].add([v.index],float(w),'REPLACE')
ob.parent=arm; m=ob.modifiers.new('Armature','ARMATURE'); m.object=arm
# --- 歩行サイクル（in place、24フレーム、ループ）---
bpy.context.view_layer.objects.active=arm; bpy.ops.object.mode_set(mode='POSE')
pb=arm.pose.bones
for b in pb: b.rotation_mode='XYZ'
N=24; sc=bpy.context.scene; sc.render.fps=24; sc.frame_start=1; sc.frame_end=N+1
rad=math.radians
def key(f,t):
    ph=2*math.pi*t
    for sd,off in (('L',0),('R',math.pi)):
        s=math.sin(ph+off); c=math.cos(ph+off)
        pb['thigh'+sd].rotation_euler[0]=rad(28)*s
        pb['shin'+sd].rotation_euler[0]=rad(34)*max(0,-c)+rad(4)
        pb['foot'+sd].rotation_euler[0]=-rad(14)*s
        pb['uarm'+sd].rotation_euler[0]=-rad(22)*s
        pb['farm'+sd].rotation_euler[0]=-rad(14)*(1+s)/2 - rad(8)
    pb['hips'].location[2]=-0.035*abs(math.cos(ph))      # 上下
    pb['hips'].rotation_euler[2]=rad(4)*math.sin(ph)
    pb['spine'].rotation_euler[2]=-rad(5)*math.sin(ph)
    pb['head'].rotation_euler[2]=rad(3)*math.sin(ph)
    for b in pb:
        b.keyframe_insert('rotation_euler',frame=f); 
    pb['hips'].keyframe_insert('location',frame=f)
for f in range(N+1): key(f+1,f/N)
bpy.ops.object.mode_set(mode='OBJECT')
arm.animation_data.action.name='walk'
# 書き出し（GLB：骨とアニメーション入り）
bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); arm.select_set(True)
bpy.ops.export_scene.gltf(filepath=OUT+'/soldier_trellis_rigged.glb',export_format='GLB',use_selection=True,export_animations=True,export_yup=True,export_apply=False)
bpy.ops.wm.save_as_mainfile(filepath=OUT+'/rigged.blend')
print('done')
