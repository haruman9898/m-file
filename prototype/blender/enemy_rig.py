import bpy,sys,math,numpy as np,bmesh
from mathutils import Vector, Matrix
"""敵キャラ: 骨入れ＋AK-47＋銃を構えたまま歩くアニメ。
実行: bpyenv/bin/python enemy_rig.py -- <outdir> <body.glb> [decimate_ratio]"""
A=sys.argv[sys.argv.index('--')+1:]; OUT=A[0]; SRC=A[1]; RATIO=float(A[2]) if len(A)>2 else 0.25
if SRC.endswith('.blend'): bpy.ops.wm.open_mainfile(filepath=SRC)
else:
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=SRC)
ob=[o for o in bpy.data.objects if o.type=='MESH'][0]
for o in list(bpy.data.objects):
    if o is not ob: bpy.data.objects.remove(o)
ob.parent=None; ob.name='enemy'; ob.matrix_world=Matrix.Identity(4)
bpy.context.view_layer.objects.active=ob; ob.select_set(True)
bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
if RATIO<1:
    md=ob.modifiers.new('d','DECIMATE'); md.ratio=RATIO; md.use_collapse_triangulate=True; bpy.ops.object.modifier_apply(modifier='d')
me=ob.data
P=np.array([v.co[:] for v in me.vertices]); print('bbox',P.min(0),P.max(0),'tris',len(me.polygons))
S=1.0
B={ # name: (head, tail, parent)  メートル。正面は -Y、キャラの右手は -X
 'hips':((0,0,0.78),(0,0,0.86),None),
 'spine':((0,0,0.86),(0,0,1.14),'hips'),
 'chest':((0,0,1.14),(0,0,1.40),'spine'),
 'neck':((0,0,1.40),(0,0,1.51),'chest'),
 'head':((0,0,1.51),(0,0,1.78),'neck'),
}
for sd,sx in (('L',1),('R',-1)):
    B['thigh'+sd]=((sx*0.10,0,0.80),(sx*0.127,-0.01,0.513),'hips')
    B['shin'+sd]=((sx*0.127,-0.01,0.513),(sx*0.15,0.03,0.14),'thigh'+sd)
    B['foot'+sd]=((sx*0.15,0.03,0.14),(sx*0.15,-0.12,0.04),'shin'+sd)
    B['uarm'+sd]=((sx*0.19,0,1.43),(sx*0.289,0.005,1.13),'chest')
    B['farm'+sd]=((sx*0.289,0.005,1.13),(sx*0.368,-0.005,0.873),'uarm'+sd)
bpy.ops.object.armature_add(); arm=bpy.context.active_object; arm.name='rig'
bpy.ops.object.mode_set(mode='EDIT'); eb=arm.data.edit_bones
for b in list(eb): eb.remove(b)
for n,(h,t,p) in B.items():
    b=eb.new(n); b.head=Vector(h); b.tail=Vector(t); b.roll=0
for n,(h,t,p) in B.items():
    if p: eb[n].parent=eb[p]
bpy.ops.object.mode_set(mode='OBJECT')
names=list(B); segs=[(np.array(B[n][0]),np.array(B[n][1])) for n in names]
def dist(p,a,b):
    ab=b-a; t=np.clip(np.dot(p-a,ab)/np.dot(ab,ab),0,1); return np.linalg.norm(p-(a+t*ab)),t
def arm_cx(z):   # 腕の中心線のx（肩→ひじ→手首）
    return float(np.interp(z,[0.873,1.13,1.43],[0.368,0.289,0.19]))
def torso_rx(z): return float(np.interp(z,[0.78,0.835,0.99,1.13,1.25,1.375,1.43,1.49],[0.205,0.205,0.222,0.208,0.20,0.21,0.215,0.185]))
HAVE_AV='armv' in ob.vertex_groups
AV={}
if HAVE_AV:
    gi=ob.vertex_groups['armv'].index
    for v in me.vertices:
        for g in v.groups:
            if g.group==gi: AV[v.index]=g.weight
for n in names: ob.vertex_groups.new(name=n)
for v in me.vertices:
    p=np.array(v.co[:]); ds=[]
    armzone=(0.62<p[2]<1.46) and abs(p[0])>max(arm_cx(p[2])-0.04,torso_rx(p[2])+0.008)
    if HAVE_AV: armzone=AV.get(v.index,0)>0.5
    for n,(a_,b_) in zip(names,segs):
        d,t=dist(p,a_,b_); w=1.0
        isarm=n.startswith(('uarm','farm')); side=(1 if n.endswith('L') else -1) if n[-1] in 'LR' else 0
        if isarm and not armzone: w=6.0
        if armzone and n in ('hips','spine','chest'): w=6.0
        if armzone and isarm and (side*p[0])<0: w=6.0
        ds.append(d*w)
    ds=np.array(ds); order=np.argsort(ds)[:3]
    ws=1.0/(ds[order]+0.015)**3; ws/=ws.sum()
    for i,w in zip(order,ws):
        if w>0.02: ob.vertex_groups[names[i]].add([v.index],float(w),'REPLACE')
ob.parent=arm; m=ob.modifiers.new('Armature','ARMATURE'); m.object=arm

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
for im in bpy.data.images:
    if im.size[0]>1024: im.scale(1024,1024)
bpy.ops.export_scene.gltf(filepath=OUT+'/enemy_rifle.glb',export_format='GLB',use_selection=True,export_animations=True,export_yup=True,export_apply=False,export_image_format='JPEG',export_jpeg_quality=88)
bpy.ops.wm.save_as_mainfile(filepath=OUT+'/enemy_rifle.blend')
print('done')
