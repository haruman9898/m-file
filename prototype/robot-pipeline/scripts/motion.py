"""Mixamo の歩き・走りから脚と腰の動きを作り、three.js の AnimationClip 用 JSON に書き出す
python motion.py -- --dir weapons/rifle01 --fbx <FBXのフォルダ> --spec rig_spec.json --parts <握り手入りの部位フォルダ>
上半身は <dir>/pose.json の構えのまま(spine だけ毎フレーム 腰の回転の逆×構え を焼き込む)。前進分は除く。"""
import os,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
from mx_common import retarget
from mathutils import Vector as V,Quaternion as Q,Matrix as M
from mathutils.bvhtree import BVHTree
a=args('dir','fbx','spec','parts')
S=json.load(open(a.spec,encoding='utf-8'));J=S['joints'];K=json.load(open(a.dir+'/hold.json',encoding='utf-8'))
U=json.load(open(a.dir+'/pose.json'));ATT=json.load(open(a.dir+'/attach.json',encoding='utf-8'))
LEG=[f'{n}_{s}' for s in 'LR' for n in ('hip','knee','ankle')];errors=[]
os.makedirs(a.dir+'/motion',exist_ok=True)
for name,clip in (('walk','walk forward'),('run','run forward')):
    bpy.ops.wm.read_factory_settings(use_empty=True);sc=bpy.context.scene
    bpy.ops.import_scene.fbx(filepath=f'{a.fbx}/{clip}.fbx')
    arm=[o for o in sc.objects if o.type=='ARMATURE'][0];W=arm.matrix_world.copy()
    f0,f1=(int(x) for x in arm.animation_data.action.frame_range);fps=sc.render.fps/sc.render.fps_base;N=f1-f0+1
    rest=lambda n:W@arm.data.bones['mixamorig:'+n].head_local
    k=(J['hips'][1]-J['ankle_L'][1])/(rest('Hips').z-rest('LeftFoot').z)      # 脚の長さの比
    R_=[];P_=[];F_={'L':[],'R':[]}
    for f in range(f0,f1+1):
        sc.frame_set(f);bpy.context.view_layer.update();R_.append(retarget(arm,S));P_.append(W@arm.pose.bones['mixamorig:Hips'].head)
        for s,n in (('L','LeftFoot'),('R','RightFoot')): F_[s].append(W@arm.pose.bones['mixamorig:'+n].head)
    travel=P_[-1]-P_[0];travel.z=0
    speed=travel.length*k/((N-1)/fps)
    hips=[bl(J['hips'])+V((p.x-rest('Hips').x-travel.x*i/(N-1),p.y-rest('Hips').y-travel.y*i/(N-1),p.z-rest('Hips').z))*k for i,p in enumerate(P_)]
    seam=max(math.degrees(R_[0][b].rotation_difference(R_[-1][b]).angle) for b in ['hips']+LEG);seam_p=(hips[0]-hips[-1]).length
    R_[-1]=R_[0];hips[-1]=hips[0]                                           # 継ぎ目を一致させる
    for R in R_:
        for n,q in U['R'].items(): R[n]=Q(q)
    def positions(i):
        P={'root':V(),'hips':hips[i]}
        def pos(n):
            if n not in P:
                p=S['bones'][n];P[n]=pos(p)+R_[i][p]@(bl(J[n])-bl(J[p]))
            return P[n]
        for n in S['bones']: pos(n)
        return P
    def load(path):
        old=set(sc.objects);bpy.ops.import_scene.gltf(filepath=path)
        o=[o for o in set(sc.objects)-old if o.type=='MESH'][0];bpy.context.view_layer.update()
        o.data.transform(o.matrix_world);o.matrix_world=M();o.data.calc_loop_triangles();return o
    objs={n:load(f'{a.parts}/{n}.glb') for n in S['parts'] if n.startswith(('slot_legs','slot_arm'))}
    gun=load(a.dir+'/input/raw.glb')
    G=K['gun'];C=[v.co for v in gun.data.vertices];c=(V(map(min,zip(*C)))+V(map(max,zip(*C))))/2
    gun.data.transform(M.Translation(-(c+V(G['origin_from_bbox_center']))));gun.data.transform(M.Scale(G['length']/G['source_length'],4));gun.data.transform(M.Translation((-G['center_x'],0,0)))
    m_=gun.modifiers.new('d','DECIMATE');m_.ratio=20000/len(gun.data.polygons);bpy.context.view_layer.objects.active=gun;bpy.ops.object.modifier_apply(modifier=m_.name);gun.data.calc_loop_triangles()
    def world(n,i,P):
        b=S['parts'][n]['bone'];return [R_[i][b]@v.co+P[b] for v in objs[n].data.vertices]
    def tree(pts,o): return BVHTree.FromPolygons(pts,[tuple(t.vertices) for t in o.data.loop_triangles])
    # 足首は Mixamo の足の軌跡(静止位置からのずれを脚の長さの比で縮尺)へ、2関節IKで合わせる。足の向きは写したまま
    target={s:[bl(J[f'ankle_{s}'])+V((p.x-travel.x*i/(N-1),p.y-travel.y*i/(N-1),p.z))*k-rest(n+'Foot')*k for i,p in enumerate(F_[s])]
            for s,n in (('L','Left'),('R','Right'))}
    for s in 'LR': target[s][-1]=target[s][0]
    def ik(i,s,T):
        hp,kn,an=(f'{n}_{s}' for n in ('hip','knee','ankle'));P=positions(i);R=R_[i]
        l1=(bl(J[kn])-bl(J[hp])).length;l2=(bl(J[an])-bl(J[kn])).length
        A=P[hp];d=T-A;dist=max(min(d.length,(l1+l2)*0.999),abs(l1-l2)+1e-4);d.normalize()
        x=(l1*l1-l2*l2+dist*dist)/(2*dist);h=math.sqrt(max(l1*l1-x*x,0))
        pole=P[kn]-A;pole-=d*pole.dot(d)
        if pole.length<0.02: pole=V((0,-1,0));pole-=d*pole.dot(d)
        E=A+d*x+pole.normalized()*h;T2=A+d*dist
        R[hp]=(P[kn]-A).rotation_difference(E-A)@R[hp]
        cur=R[kn]@(bl(J[an])-bl(J[kn]));R[kn]=cur.rotation_difference(T2-E)@R[kn]
        return (T-T2).length
    foot_low=lambda i,s:min(v.z for v in world(f'slot_legs_{s}_foot',i,positions(i)))
    short=0;low=[]
    for i in range(N):
        v=[]
        for s in 'LR':
            T=target[s][i].copy();e=ik(i,s,T);m=foot_low(i,s)
            # 機体の足は爪先が長く曲がらないので、床をこする姿勢では足首を水平に近づける(振り足は少し浮かせる)
            need=min(0.03,max(0,(T.z-J[f'ankle_{s}'][1]-0.03)*0.3));D0=R_[i][f'ankle_{s}'].copy()
            if m<need-1e-4:
                lo,hi_=0.0,1.0
                for _ in range(8):
                    w=(lo+hi_)/2;R_[i][f'ankle_{s}']=D0.slerp(Q(),w)
                    if foot_low(i,s)<need: lo=w
                    else: hi_=w
                R_[i][f'ankle_{s}']=D0.slerp(Q(),hi_);m=foot_low(i,s)
            if m<0: T.z-=m;e=ik(i,s,T);m=foot_low(i,s)          # それでも潜る分は持ち上げる
            short=max(short,e);v.append(m)
        low.append(v)
    hit_gun=hit_arm=0
    for i in range(N):
        P=positions(i);grip=P['spine']+V(U['grip']);gt=tree([v.co+grip for v in gun.data.vertices],gun)
        arms=[tree(world(f'slot_arm_{s}_{x}',i,P),objs[f'slot_arm_{s}_{x}']) for s in 'LR' for x in ('fore','hand')]
        for n in objs:
            if not n.startswith('slot_legs') or n.endswith('pelvis'): continue
            t=tree(world(n,i,P),objs[n]);hit_gun=max(hit_gun,len(t.overlap(gt)));hit_arm=max(hit_arm,sum(len(t.overlap(x)) for x in arms))
    # 接地中(3cm以内)の足首が、地面(後ろへ speed で流れる)に対してどれだけ動くか
    slide=0;fwd=V((0,-1,0))
    for s,idx in (('L',0),('R',1)):
        run_=[]
        for i in range(N):
            if target[s][i].z<J[f'ankle_{s}'][1]+0.015: run_.append(positions(i)[f'ankle_{s}']+fwd*speed*i/fps)
            if (target[s][i].z>=J[f'ankle_{s}'][1]+0.015 or i==N-1) and run_:
                slide=max(slide,max(((p-q).xy.length for p in run_ for q in run_),default=0));run_=[]
    airborne=sum(min(v)>0.02 for v in low)
    yq=lambda q:[q.x,q.z,-q.y,q.w]
    def track(bone,qs):
        out=[qs[0]]
        for q in qs[1:]:
            q=q.copy();q.make_compatible(out[-1]);out.append(q)
        return {'name':bone+'.quaternion','type':'quaternion','times':times,'values':[round(x,5) for q in out for x in yq(q)]}
    times=[round(i/fps,5) for i in range(N)]
    tracks=[{'name':'hips.position','type':'vector','times':times,'values':[round(x,5) for h in hips for x in (h.x,h.z,-h.y)]}]
    for b in ['hips']+LEG+['spine']:
        tracks.append(track(b,[R_[i][S['bones'][b]].inverted()@R_[i][b] if S['bones'][b]!='root' else R_[i][b] for i in range(N)]))
    info={'speed_mps':round(speed,3),'fps':fps,'frames':N,'source':clip}
    json.dump({'name':name,'duration':times[-1],'tracks':tracks,'userData':json.dumps(info)},open(f'{a.dir}/motion/{name}.json','w'),separators=(',',':'))   # userData は AnimationClip.parse が文字列を期待する
    print('MOTION',name,'frames',N,'dur',times[-1],'speed_mps',info['speed_mps'],'seam_deg',round(seam,2),'seam_mm',round(seam_p*1000),
          'slide_mm',round(slide*1000),'airborne_frames',airborne,'max_low_mm',round(max(min(v) for v in low)*1000),'reach_short_mm',round(short*1000),'leg_gun_tris',hit_gun,'leg_arm_tris',hit_arm)
