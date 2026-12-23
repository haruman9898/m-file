"""Mixamo の動きを機体の骨へ移し、ライフルを持たせて撮る。
python mx_hold.py -- --anim "idle aiming.fbx" --parts out/high --spec rig_spec.json --gun rifle.glb --out prefix [--frame 1 --len 1.1]
FBX はリポジトリに入れない。右手の位置を基準に銃を置き、左手は銃身の下へ2関節IKで合わせる。"""
import os,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
from mathutils import Vector as V,Quaternion as Q,Matrix as M
a=args('anim','parts','spec','gun','out',frame='1',len='1.1')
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
# 銃: 右手の握り点を基準に、向きは Mixamo の右手→左手(水平寄りに)
fwd=head('LeftHand')-head('RightHand');aim=fwd.length>0.12 and fwd.y<0
fwd=fwd.normalized() if aim else (R['wrist_R']@V((0,-1,0))).normalized()
up=(V((0,0,1))-fwd*fwd.z).normalized();side=(-fwd).cross(up)
G=M((side,-fwd,up)).transposed()          # 銃の +Y が後ろ、+Z が上
L=float(a.len);k=L/1.175
grip=P['weapon_R']
fore=grip+G@(V((0,-0.369,0.108))*k)       # 左の掌を置く点(銃身の下)
def ik(s,target):
    sh,el,wr,wp=(f'{n}_{s}' for n in ('shoulder','elbow','wrist','weapon'))
    T=target-R[wr]@(bl(J[wp])-bl(J[wr]))
    l1=(bl(J[el])-bl(J[sh])).length;l2=(bl(J[wr])-bl(J[el])).length
    A=P[sh];d=T-A;dist=min(d.length,(l1+l2)*0.999);d.normalize()
    x=(l1*l1-l2*l2+dist*dist)/(2*dist);h=math.sqrt(max(l1*l1-x*x,0))
    pole=P[el]-A;pole-=d*pole.dot(d);pole.normalize()
    E=A+d*x+pole*h;T2=A+d*dist
    R[sh]=(P[el]-A).rotation_difference(E-A)@R[sh]
    cur=R[el]@(bl(J[wr])-bl(J[el]));R[el]=cur.rotation_difference(T2-E)@R[el]
    return (T-T2).length
short=ik('L',fore) if aim else 0
P=positions()
foot=min(P['ankle_L'].z,P['ankle_R'].z)-J['ankle_L'][1]
print('HOLD aim',aim,'left_short_mm',round(short*1000),'left_palm_gap_mm',round((P['weapon_L']-fore).length*1000) if aim else '-','gun_pitch_deg',round(math.degrees(math.asin(fwd.z))),'yaw_deg',round(math.degrees(math.atan2(fwd.x,-fwd.y))))
for o in list(sc.objects): bpy.data.objects.remove(o)
off=V((-(P['hips'].x),-(P['hips'].y),-foot))
def put(o,pos,q): o.matrix_world=M.LocRotScale(pos+off,q,o.scale)
for n,d in S['parts'].items():
    old=set(sc.objects);bpy.ops.import_scene.gltf(filepath=os.path.join(a.parts,n+'.glb'))
    for o in set(sc.objects)-old:
        if o.type=='MESH': o.rotation_mode='QUATERNION';put(o,P[d['bone']],R[d['bone']])
old=set(sc.objects);bpy.ops.import_scene.gltf(filepath=a.gun)
g=[o for o in set(sc.objects)-old if o.type=='MESH'][0];bpy.context.view_layer.update()
g.data.transform(g.matrix_world);g.matrix_world=M()
C_=[v.co for v in g.data.vertices];c=(V(map(min,zip(*C_)))+V(map(max,zip(*C_))))/2
g.data.transform(M.Translation(-(c+V((0,0.269,-0.129)))));g.data.transform(M.Scale(k,4))
g.rotation_mode='QUATERNION';put(g,grip,G.to_quaternion())
setup_render(700,900,S['height']*1.04)
for n,az in (('f',0),('q',-45),('s',-90)): shot(f'{a.out}_{n}.png',az,bl((0,1.0,0.15)))
