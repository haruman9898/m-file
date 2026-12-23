"""Mixamo の動きを機体の骨へ移し、ライフルを持たせて撮る。
python mx_hold.py -- --anim "idle aiming.fbx" --parts out/high --spec rig_spec.json --gun rifle.glb --out prefix [--frame 1 --len 1.1]
FBX はリポジトリに入れない。銃は右手首に固定の角度で付け(構えで正面)、床尾を右肩に当て、両手を2関節IKで合わせる。
--save で構えの上半身を書き出し、歩き・走りは --upper でそれを使う(脚と腰だけその動き)。"""
import os,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
from mathutils import Vector as V,Quaternion as Q,Matrix as M
a=args('anim','parts','spec','gun','out',frame='1',len='1.1',noshot='',upper='',save='')
S=json.load(open(a.spec,encoding='utf-8'));J=S['joints']
bpy.ops.wm.read_factory_settings(use_empty=True);sc=bpy.context.scene
bpy.ops.import_scene.fbx(filepath=a.anim)
arm=[o for o in sc.objects if o.type=='ARMATURE'][0];sc.frame_set(int(a.frame));bpy.context.view_layer.update()
W=arm.matrix_world.copy()
def pb(n): return arm.pose.bones['mixamorig:'+n]
def rb(n): return arm.data.bones['mixamorig:'+n]
def D(n): return (W@pb(n).matrix).to_quaternion()@(W@rb(n).matrix_local).to_quaternion().inverted()
def rdir(n,m): return (W@rb(m).head_local-W@rb(n).head_local).normalized()
def head(n): return W@pb(n).head
ours=lambda j,k:(bl(J[k])-bl(J[j])).normalized()
# 機体の骨: (回転を写すMixamoの骨, 静止姿勢の向きを合わせる (機体の子, Mixamoの子) )
MAP={'hips':('Hips',None),'spine':('Spine2',None),'neck':('Neck',None),'head':('Head',None)}
for s,N in (('L','Left'),('R','Right')):
    MAP.update({f'shoulder_{s}':(N+'Arm',(f'elbow_{s}',N+'ForeArm')),f'elbow_{s}':(N+'ForeArm',(f'wrist_{s}',N+'Hand')),
      f'wrist_{s}':(N+'Hand',(f'weapon_{s}',N+'HandMiddle1')),f'hip_{s}':(N+'UpLeg',(f'knee_{s}',N+'Leg')),
      f'knee_{s}':(N+'Leg',(f'ankle_{s}',N+'Foot')),f'ankle_{s}':(N+'Foot',None)})
R={}
for b,(mx,c) in MAP.items():
    C=ours(b,c[0]).rotation_difference(rdir(mx,c[1])) if c else Q()
    R[b]=D(mx)@C
for n,p in S['bones'].items():
    if n not in R: R[n]=R[p].copy() if p else Q()
def positions():
    P={}
    def pos(n):
        if n not in P:
            p=S['bones'][n];P[n]=bl(J[n]) if not p else pos(p)+R[p]@(bl(J[n])-bl(J[p]))
        return P[n]
    for n in S['bones']: pos(n)
    return P
P=positions()
# 銃は右手首に固定で付ける(取り付け値は1つ)。基準は構え(idle aiming)で銃身が正面を向く角度
from mathutils.bvhtree import BVHTree
def gun_rot(fwd):
    fwd=fwd.normalized();up=(V((0,0,1))-fwd*fwd.z).normalized()
    return M(((-fwd).cross(up),-fwd,up)).transposed().to_quaternion()
G0=gun_rot(V((0,-1,0)))
L=float(a.len);k=L/1.175
FORE=V((0,-0.369,0.108))*k;BUTT=V((0,0.319,0.118))*k    # 握り点から見た左の掌の位置と床尾
ref=os.path.join(os.path.dirname(a.anim),'idle aiming.fbx')
def ref_wrist():
    old=set(sc.objects);bpy.ops.import_scene.fbx(filepath=ref)
    ob=[o for o in set(sc.objects)-old if o.type=='ARMATURE'][0]
    sc.frame_set(1);bpy.context.view_layer.update()
    n=[b.name for b in ob.data.bones if b.name.endswith('RightHand')][0];Wm=ob.matrix_world
    d=(Wm@ob.pose.bones[n].matrix).to_quaternion()@(Wm@ob.data.bones[n].matrix_local).to_quaternion().inverted()
    C=ours('wrist_R','weapon_R').rotation_difference((Wm@ob.data.bones[n+'Middle1'].head_local-Wm@ob.data.bones[n].head_local).normalized())
    for o in set(sc.objects)-old: bpy.data.objects.remove(o)
    sc.frame_set(int(a.frame));bpy.context.view_layer.update()
    return d@C
Qoff=ref_wrist().inverted()@G0
aiming=os.path.basename(a.anim)=='idle aiming.fbx'
def ik(s,target):
    sh,el,wr,wp=(f'{n}_{s}' for n in ('shoulder','elbow','wrist','weapon'))
    P=positions()
    T=target-R[wr]@(bl(J[wp])-bl(J[wr]))
    l1=(bl(J[el])-bl(J[sh])).length;l2=(bl(J[wr])-bl(J[el])).length
    A=P[sh];d=T-A;dist=min(d.length,(l1+l2)*0.999);d.normalize()
    x=(l1*l1-l2*l2+dist*dist)/(2*dist);h=math.sqrt(max(l1*l1-x*x,0))
    pole=P[el]-A;pole-=d*pole.dot(d);pole.normalize()
    E=A+d*x+pole*h;T2=A+d*dist
    R[sh]=(P[el]-A).rotation_difference(E-A)@R[sh]
    cur=R[el]@(bl(J[wr])-bl(J[el]));R[el]=cur.rotation_difference(T2-E)@R[el]
    return (T-T2).length
def load(path):
    old=set(sc.objects);bpy.ops.import_scene.gltf(filepath=path)
    o=[o for o in set(sc.objects)-old if o.type=='MESH'][0];bpy.context.view_layer.update()
    o.data.transform(o.matrix_world);o.matrix_world=M();o.rotation_mode='QUATERNION';return o
objs={n:load(os.path.join(a.parts,n+'.glb')) for n in S['parts']}
g=load(a.gun)
C_=[v.co for v in g.data.vertices];c=(V(map(min,zip(*C_)))+V(map(max,zip(*C_))))/2
g.data.transform(M.Translation(-(c+V((0,0.269,-0.129)))));g.data.transform(M.Scale(k,4))
gp=g.copy();gp.data=g.data.copy();sc.collection.objects.link(gp);bpy.context.view_layer.objects.active=gp
m_=gp.modifiers.new('d','DECIMATE');m_.ratio=20000/max(1,len(g.data.polygons))
bpy.ops.object.modifier_apply(modifier=m_.name)
def tree(o,pos,q):
    o.data.calc_loop_triangles()
    return BVHTree.FromPolygons([q@v.co+pos for v in o.data.vertices],[tuple(t.vertices) for t in o.data.loop_triangles])
def hits(names,grip,Gq):
    P=positions();gt=tree(gp,grip,Gq)
    return {n:len(tree(objs[n],P[S['parts'][n]['bone']],R[S['parts'][n]['bone']]).overlap(gt)) for n in names}
moved=0;butt_gap=None
UPPER=[n for n in S['bones'] if n.startswith(('spine','neck','head','backpack','shoulder','elbow','wrist','weapon'))]
if a.upper:   # 上半身は保存した構えに固定し、脚と腰だけこの動きから取る
    U=json.load(open(a.upper))
    for n in UPPER: R[n]=Q(U['R'][n])
    P=positions();Gq=G0;grip=P['spine']+V(U['grip']);moved=0;short=0;FORE=V(U['fore'])
else:   # 床尾を右肩に当てて両腕を合わせる(向きは構えでは正面、ほかは右手首に従う)
    Gq=G0 if aiming else R['wrist_R']@Qoff
    left0=positions()['weapon_L']
    R['wrist_R']=Gq@Qoff.inverted()
    # 床尾を右肩の前に置き、胴に当たらない所まで前へ出す
    sh=positions()['shoulder_R'];found=None;FORE_=FORE
    # 肩の関節に近い順に試し、胴に当たらない最初の位置(dx<0 は外側、前は -Y)
    cand=sorted(((x,y,z) for x in (0.04,0,-0.04,-0.08,-0.12,-0.16) for y in (0.06,0.09,0.12,0.15,0.18,0.21,0.24) for z in (-0.08,-0.04,0,0.04)),
                key=lambda c:math.hypot(c[0],c[1],c[2]))
    def reach(s,target):   # 腕の長さに対して足りない分
        P=positions();T=target-R[f'wrist_{s}']@(bl(J[f'weapon_{s}'])-bl(J[f'wrist_{s}']))
        l=(bl(J[f'elbow_{s}'])-bl(J[f'shoulder_{s}'])).length+(bl(J[f'wrist_{s}'])-bl(J[f'elbow_{s}'])).length
        return max(0,(T-P[f'shoulder_{s}']).length-l*0.995)
    for slide in (1.0,0.85,0.7):           # 届かないときだけ左手を弾倉寄りへ
        fore_=V((0,FORE.y*slide,FORE.z))
        for dx,fw,dz in cand:
            butt=sh+V((dx,-fw,dz));grip=butt-Gq@BUTT
            if reach('L',grip+Gq@fore_)+reach('R',grip)>0.001: continue
            n=hits(['slot_torso'],grip,Gq)['slot_torso']
            if found is None or n<found[0]: found=(n,butt,grip,fw,dx,dz);FORE_=fore_
            if n==0: break
        if found and found[0]==0: break
    FORE=FORE_
    n,butt,grip,step,dx,dz=found
    print('SLIDE left_hand_mm',round(FORE.y*1000))
    print('BUTT forward_mm',round(1000*step),'side_mm',round(dx*1000),'up_mm',round(dz*1000),'torso_hits',n)
    short=max(ik('R',grip),ik('L',grip+Gq@FORE))
    moved=(positions()['weapon_L']-left0).length
    butt_gap=(butt-positions()['shoulder_R']).length
    neck0,head0=R['neck'].copy(),R['head'].copy()     # 頭が銃に当たるときは首の傾きを弱める
    base=R['spine'];side_=Gq@V((0,-1,0))      # 弱めるだけで足りなければ、銃の軸まわりに首を横へ倒す
    for w,a_ in [(i/10,0) for i in range(11)]+[(w,a_) for a_ in (12,-12,24,-24,36,-36) for w in (0,0.5,1)]:
        q=Q(side_,math.radians(a_))
        R['neck']=q@neck0.slerp(base,w);R['head']=q@head0.slerp(base,w)
        if hits(['slot_head'],grip,Gq)['slot_head']==0: break
P=positions()
if a.save: json.dump({'R':{n:list(R[n]) for n in UPPER},'grip':list(grip-P['spine']),'fore':list(FORE)},open(a.save,'w'))
fwd=Gq@V((0,-1,0));H_=hits(['slot_head','slot_torso'],grip,Gq)
print('HOLD',os.path.basename(a.anim)[:-4],a.frame,'short_mm',round(short*1000),'left_moved_mm',round(moved*1000),'pitch',round(math.degrees(math.asin(max(-1,min(1,fwd.z))))),'yaw',round(math.degrees(math.atan2(fwd.x,-fwd.y))),'hit_head',H_['slot_head'],'hit_torso',H_['slot_torso'],'butt_to_shoulder_mm',None if butt_gap is None else round(butt_gap*1000))
if a.noshot: sys.exit(0)
foot=min(P['ankle_L'].z,P['ankle_R'].z)-J['ankle_L'][1]
for o in list(sc.objects):
    if o.type!='MESH' or o==gp: bpy.data.objects.remove(o)
off=V((-(P['hips'].x),-(P['hips'].y),-foot))
def put(o,pos,q): o.location=pos+off;o.rotation_quaternion=q
for n,d in S['parts'].items(): put(objs[n],P[d['bone']],R[d['bone']])
put(g,grip,Gq)
# 内部の関節(contact.py と同じ球と円柱)
F=S['internal_frame'];mt=bpy.data.materials.new('frame');mt.use_nodes=True
b_=mt.node_tree.nodes['Principled BSDF'];b_.inputs['Base Color'].default_value=(0.01,0.01,0.012,1);b_.inputs['Roughness'].default_value=0.6
for n,p in S['bones'].items():
    if n.startswith(('root','weapon','backpack')): continue
    bpy.ops.mesh.primitive_uv_sphere_add(radius=F.get('joint_radii',{}).get(n.split('_')[0],F['joint_radius']),location=P[n]+off);bpy.context.object.data.materials.append(mt)
    if p in (None,'root') or n.startswith(('shoulder','hip')): continue
    d=P[n]-P[p];bpy.ops.mesh.primitive_cylinder_add(radius=F['bone_radius'],depth=d.length,location=P[p]+off+d/2)
    bpy.context.object.rotation_euler=d.to_track_quat('Z','Y').to_euler();bpy.context.object.data.materials.append(mt)
setup_render(900,900,S['height']*1.12)
for n,az in (('f',0),('q',-45),('s',-90)): shot(f'{a.out}_{n}.png',az,bl((0,1.0,0.3 if n=='s' else 0.1)))
cam=sc.camera.data;cam.ortho_scale=0.75
h=P['head']+off
for n,az in (('hf',0),('hs',-90),('ht',60)): shot(f'{a.out}_{n}.png',az,h+V((0,-0.1,-0.1)))
