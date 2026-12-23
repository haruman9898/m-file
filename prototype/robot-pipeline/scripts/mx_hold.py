"""Mixamo の動きを機体の骨へ移し、ライフルを持たせて撮る。
python mx_hold.py -- --anim "idle aiming.fbx" --parts out/high --spec rig_spec.json --gun rifle.glb --out prefix [--frame 1 --grip weapons/rifle01/hold.json]
FBX はリポジトリに入れない。握り手と銃の位置関係は weapons/rifle01/hold.json で固定。銃は正面、床尾は右肩、両腕を2関節IKで合わせる。
--parts には mech_hands.py で作った握り手入りのフォルダを指定する。
--save で構えの上半身を書き出し、歩き・走りは --upper でそれを使う(脚と腰だけその動き)。"""
import os,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
from mathutils import Vector as V,Quaternion as Q,Matrix as M
a=args('anim','parts','spec','gun','out',frame='1',grip='weapons/rifle01/hold.json',noshot='',upper='',save='')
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
# 手の向きと掌の位置は銃を基準に固定(weapons/rifle01/hold.json)。構えでは銃身を正面に向け、床尾を右肩に当てる
from mathutils.bvhtree import BVHTree
K=json.load(open(a.grip,encoding='utf-8'));GN=K['gun'];k=GN['length']/GN['source_length']
def hand_rel(s):
    h=K['hold'][s];X,Y,Z=(V(c).normalized() for c in h['axes']);q=M((X,Y,Z)).transposed().to_quaternion()
    if s=='R': return q@Q((0,1,0),math.radians(-h['yaw']))        # 握りの軸まわりに手首を外へ
    return Q((0,0,1),math.radians(h['yaw']))@q                   # 前腕が後ろから来るように
REL={s:hand_rel(s) for s in 'RL'}
PALM={s:V(K['hold'][s]['palm']) for s in 'RL'}
PT={s:V(K['hold'][s]['point']) for s in 'RL'}
BUTT=V(GN['butt']);Gq=Q()                                        # 銃の -Y が前
UPPER=[n for n in S['bones'] if n.startswith(('spine','neck','head','backpack','shoulder','elbow','wrist','weapon'))]
def wrist_target(s,grip,pt=None): return grip+Gq@(PT[s] if pt is None else pt)-R[f'wrist_{s}']@PALM[s]
def reach(s,T):
    l=(bl(J[f'elbow_{s}'])-bl(J[f'shoulder_{s}'])).length+(bl(J[f'wrist_{s}'])-bl(J[f'elbow_{s}'])).length
    return max(0,(T-positions()[f'shoulder_{s}']).length-l*0.995)
def ik(s,T):
    sh,el,wr=(f'{n}_{s}' for n in ('shoulder','elbow','wrist'));P=positions()
    l1=(bl(J[el])-bl(J[sh])).length;l2=(bl(J[wr])-bl(J[el])).length
    A=P[sh];d=T-A;dist=min(d.length,(l1+l2)*0.999);d.normalize()
    x=(l1*l1-l2*l2+dist*dist)/(2*dist);h=math.sqrt(max(l1*l1-x*x,0))
    pole=V(K['pole'][s]);pole-=d*pole.dot(d);pole.normalize()   # ひじの向き(外・下・後ろ)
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
g.data.transform(M.Translation(-(c+V(GN['origin_from_bbox_center']))));g.data.transform(M.Scale(k,4))
g.data.transform(M.Translation((-GN['center_x'],0,0)))
gp=g.copy();gp.data=g.data.copy();sc.collection.objects.link(gp);bpy.context.view_layer.objects.active=gp   # 当たり判定用に間引く
m_=gp.modifiers.new('d','DECIMATE');m_.ratio=20000/max(1,len(g.data.polygons));bpy.ops.object.modifier_apply(modifier=m_.name)
def tree(o,pos,q):
    o.data.calc_loop_triangles()
    return BVHTree.FromPolygons([q@v.co+pos for v in o.data.vertices],[tuple(t.vertices) for t in o.data.loop_triangles])
def hits(n,grip):
    P=positions();return len(tree(objs[n],P[S['parts'][n]['bone']],R[S['parts'][n]['bone']]).overlap(tree(gp,grip,Gq)))
if a.upper:   # 上半身は保存した構えに固定し、脚と腰だけこの動きから取る
    U=json.load(open(a.upper))
    for n in UPPER: R[n]=Q(U['R'][n])
    grip=positions()['spine']+V(U['grip'])
else:
    for s in 'RL': R[f'wrist_{s}']=Gq@REL[s]
    sh=positions()['shoulder_R'];found=None
    cand=sorted(((x,y,z) for x in (0.04,0,-0.04,-0.08,-0.12,-0.16) for y in (0.06,0.09,0.12,0.15,0.18,0.21,0.24) for z in (-0.08,-0.04,0,0.04)),
                key=lambda c:math.hypot(*c))
    for slide in (1.0,0.85,0.7):           # 届かないときだけ左手を弾倉寄りへ
        ptl=V((PT['L'].x,PT['L'].y*slide,PT['L'].z))
        for dx,fw,dz in cand:
            grip=sh+V((dx,-fw,dz))-Gq@BUTT
            if reach('R',wrist_target('R',grip))+reach('L',wrist_target('L',grip,ptl))>0.001: continue
            n=hits('slot_torso',grip)
            if found is None or n<found[0]: found=(n,grip,fw,dx,dz,ptl)
            if n==0: break
        if found and found[0]==0: break
    if not found: sys.exit('ERROR どの位置でも腕が届かない')
    n,grip,fw,dx,dz,ptl=found;PT['L']=ptl
    print('BUTT forward_mm',round(fw*1000),'side_mm',round(dx*1000),'up_mm',round(dz*1000),'torso_hits',n,'left_y_mm',round(ptl.y*1000))
    ik('R',wrist_target('R',grip));ik('L',wrist_target('L',grip))
    neck0,head0,base=R['neck'].copy(),R['head'].copy(),R['spine']
    for w,a_ in [(i/10,0) for i in range(11)]+[(w,a_) for a_ in (12,-12,24,-24,36,-36) for w in (0,0.5,1)]:
        q=Q((0,-1,0),math.radians(a_));R['neck']=q@neck0.slerp(base,w);R['head']=q@head0.slerp(base,w)
        if hits('slot_head',grip)==0: break
P=positions()
if a.save: json.dump({'R':{n:list(R[n]) for n in UPPER},'grip':list(grip-P['spine'])},open(a.save,'w'))
bend_={s:round(math.degrees((R[f'wrist_{s}']@(bl(J[f'weapon_{s}'])-bl(J[f'wrist_{s}']))).angle(P[f'wrist_{s}']-P[f'elbow_{s}']))) for s in 'RL'}
print('HOLD',os.path.basename(a.anim)[:-4],a.frame,'hit_head',hits('slot_head',grip),'hit_torso',hits('slot_torso',grip),'wrist_bend_deg',bend_,
      'palm_gap_mm',{s:round((P[f'wrist_{s}']+R[f'wrist_{s}']@PALM[s]-grip-Gq@PT[s]).length*1000) for s in 'RL'})
print('ARM_vs_GUN',{n:hits(n,grip) for n in S['parts'] if n.startswith('slot_arm') and not n.endswith('_hand')})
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
for n,s,az in (('gr','R',-90),('gq','R',-35),('gl','L',90),('lq','L',35),('gf','R',0),('lb','L',-35)):
    cam.ortho_scale=0.42;shot(f'{a.out}_{n}.png',az,P[f'wrist_{s}']+off+R[f'wrist_{s}']@PALM[s])
