"""TRELLISの敵民兵GLB（身長1に正規化済み・正面-Y）に骨を入れ、AK-47を構えたまま歩かせる。
実行: bpyenv/bin/python rig_militia.py -- <outdir> <enemy-militia-trellis.glb>"""
import bpy,sys,math,numpy as np
from mathutils import Vector
OUT=sys.argv[sys.argv.index('--')+1]; SRC=sys.argv[sys.argv.index('--')+2]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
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
    zm=p[2]/S-0.5; xm=abs(p[0])/S
    armzone = (-0.17<zm<0.31) and xm>0.128          # 胴の外側＝腕
    for n,(a,b) in zip(names,segs):
        d,t=dist(p,a,b); w=1.0
        isarm=n.startswith(('uarm','farm')); side=(1 if n.endswith('L') else -1) if n[-1] in 'LR' else 0
        if isarm and not armzone: w=6.0                # 胴の内側は腕に取られにくい
        if armzone and n in ('hips','spine','chest'): w=6.0
        if armzone and isarm and (side*p[0])<0: w=6.0   # 反対側の腕は避ける
        ds.append(d*w)
    ds=np.array(ds); order=np.argsort(ds)[:3]
    ws=1.0/(ds[order]+0.015)**3; ws/=ws.sum()
    for i,w in zip(order,ws):
        if w>0.02: ob.vertex_groups[names[i]].add([v.index],float(w),'REPLACE')
ob.parent=arm; m=ob.modifiers.new('Armature','ARMATURE'); m.object=arm

import bmesh
from mathutils import Matrix
# ================= AK-47（+Zが上、銃口は -Y）=================
RX=-0.09; BY=-0.03; RZ=1.40       # 銃床後端（右肩の前）
bm=bmesh.new()
def mk(name,rough,metal,col):
    m=bpy.data.materials.new(name); m.use_nodes=True; p=m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value=col; p.inputs['Roughness'].default_value=rough; p.inputs['Metallic'].default_value=metal; return m
M_METAL=mk('gunmetal',0.5,0.7,(0.05,0.052,0.055,1)); M_WOOD=mk('wood',0.6,0.0,(0.09,0.04,0.018,1)); M_BLACK=mk('blackpoly',0.7,0.0,(0.025,0.025,0.025,1))
def addbox(cx,cy,cz,sx,sy,sz,mat,taper=None):
    vs=bmesh.ops.create_cube(bm,size=1.0)['verts']
    for v in vs: v.co.x*=sx; v.co.y*=sy; v.co.z*=sz
    if taper:
        for v in vs:
            k=taper*(v.co.y/sy+0.5); v.co.x*=1-k; v.co.z*=1-k
    bmesh.ops.translate(bm,verts=vs,vec=(cx,cy,cz))
    for f in {f for v in vs for f in v.link_faces}: f.material_index=mat
    return vs
def addcyl(cx,cy,cz,r,length,mat,seg=12,r2=None):
    vs=bmesh.ops.create_cone(bm,cap_ends=True,segments=seg,radius1=r,radius2=(r2 if r2 is not None else r),depth=length)['verts']
    bmesh.ops.rotate(bm,verts=vs,cent=(0,0,0),matrix=Matrix.Rotation(math.radians(90),3,'X'))
    bmesh.ops.translate(bm,verts=vs,vec=(cx,cy,cz))
    for f in {f for v in vs for f in v.link_faces}: f.material_index=mat
    return vs
Y=lambda d: BY-d
# 木製ストック（肩当てに向かって少し太く）
addbox(RX,Y(0.125),RZ-0.025,0.042,0.25,0.10,1,taper=-0.12); addbox(RX,Y(0.005),RZ-0.025,0.046,0.012,0.115,2)
# レシーバー＋ダストカバー
addbox(RX,Y(0.385),RZ-0.008,0.044,0.27,0.07,0); addbox(RX,Y(0.38),RZ+0.038,0.040,0.25,0.022,0); addcyl(RX,Y(0.52),RZ+0.020,0.020,0.04,0,10)
# ピストルグリップ・トリガーガード
addbox(RX,Y(0.32),RZ-0.105,0.034,0.045,0.11,2,taper=-0.12); addbox(RX,Y(0.38),RZ-0.068,0.010,0.085,0.010,0)
# マガジン（湾曲：3段で前に傾く）
for k,(d,dz) in enumerate(((0.44,-0.085),(0.455,-0.155),(0.478,-0.222))): addbox(RX,Y(d),RZ+dz,0.030,0.062,0.085,2)
# 木製ハンドガード（下）＋上部ハンドガード＋ガスチューブ＋バレル
addbox(RX,Y(0.61),RZ-0.010,0.052,0.19,0.052,1); addbox(RX,Y(0.62),RZ+0.034,0.044,0.17,0.026,1)
addcyl(RX,Y(0.66),RZ+0.050,0.012,0.22,0,8); addbox(RX,Y(0.75),RZ+0.026,0.024,0.03,0.05,0)
addcyl(RX,Y(0.69),RZ+0.014,0.0085,0.34,0,8); addbox(RX,Y(0.80),RZ+0.040,0.010,0.024,0.04,0)
addcyl(RX,Y(0.855),RZ+0.014,0.014,0.04,0,8)
me2=bpy.data.meshes.new('rifle'); bm.to_mesh(me2); bm.free()
rif=bpy.data.objects.new('rifle',me2); bpy.context.collection.objects.link(rif)
for m in (M_METAL,M_WOOD,M_BLACK): rif.data.materials.append(m)
for p in me2.polygons: p.use_smooth=False
vg=rif.vertex_groups.new(name='chest'); vg.add(list(range(len(me2.vertices))),1.0,'REPLACE')
rif.parent=arm; mm=rif.modifiers.new('Armature','ARMATURE'); mm.object=arm
def empty(name,loc):
    e=bpy.data.objects.new(name,None); e.empty_display_size=0.04; bpy.context.collection.objects.link(e); e.location=loc; return e
G_R=empty('grip_R',(RX,Y(0.32),RZ-0.105)); G_L=empty('grip_L',(RX+0.01,Y(0.50),RZ-0.03))
POLE=dict(R=float(__import__('os').environ.get('POLE_R','135')),L=float(__import__('os').environ.get('POLE_L','20')))
P_R=empty('pole_R',(-0.55,-0.10,1.05)); P_L=empty('pole_L',(0.55,-0.10,1.05))
bpy.context.view_layer.objects.active=arm; bpy.ops.object.mode_set(mode='POSE')
pb=arm.pose.bones
for sd,G,Pl in (('R',G_R,P_R),('L',G_L,P_L)):
    c=pb['farm'+sd].constraints.new('IK'); c.target=G; c.chain_count=2; c.pole_target=Pl; c.pole_subtarget=''; c.pole_angle=math.radians(POLE[sd])
    c.use_tail=True
for b in pb: b.rotation_mode='XYZ'
N=24; sc=bpy.context.scene; sc.render.fps=24; sc.frame_start=1; sc.frame_end=N+1
rad=math.radians
def key(f,t):
    ph=2*math.pi*t
    for sd,off in (('L',0),('R',math.pi)):
        s=math.sin(ph+off); c=math.cos(ph+off)
        pb['thigh'+sd].rotation_euler[0]=rad(26)*s
        pb['shin'+sd].rotation_euler[0]=rad(32)*max(0,-c)+rad(4)
        pb['foot'+sd].rotation_euler[0]=-rad(14)*s
    bob=-0.03*abs(math.cos(ph))
    pb['hips'].location[2]=bob
    pb['hips'].rotation_euler[0]=rad(2)             # 少し前傾
    pb['head'].rotation_euler[2]=rad(2)*math.sin(ph)
    for b in pb: b.keyframe_insert('rotation_euler',frame=f)
    pb['hips'].keyframe_insert('location',frame=f)
    for e in (G_R,G_L):                              # 銃は胸に付いているので、手の目標も腰の上下に合わせる
        e.location.z=e['z0']+bob; e.keyframe_insert('location',index=2,frame=f)
    for e in (P_R,P_L): e.location.z=e['z0']+bob; e.keyframe_insert('location',index=2,frame=f)
for e in (G_R,G_L,P_R,P_L): e['z0']=e.location.z
for f in range(N+1): key(f+1,f/N)
bpy.ops.object.mode_set(mode='OBJECT')
arm.animation_data.action.name='walk_rifle'
bpy.ops.object.select_all(action='DESELECT')
for o in (ob,rif,arm): o.select_set(True)
bpy.ops.export_scene.gltf(filepath=OUT+'/militia_rig.glb',export_format='GLB',use_selection=True,export_animations=True,export_yup=True,export_apply=False)
bpy.ops.wm.save_as_mainfile(filepath=OUT+'/militia_rig.blend')
print('done')
