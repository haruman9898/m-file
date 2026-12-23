"""銃の断面に合わせた機械式の握り手を作る(板状の節と軸。参考: 拳銃を握る産業ロボットの手)
python mech_hands.py -- --dir weapons/rifle01 --src out/high --dst <出力先> --variant high
指は銃の断面の外側を回るので、銃に埋まらない。形は銃の座標で作り、手首基準に直して書き出す。"""
import os,sys,json,math,shutil
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
from mathutils import Vector as V,Quaternion as Q,Matrix as M
a=args('dir','src','dst',variant='high');hi=a.variant=='high'
K=json.load(open(a.dir+'/hold.json',encoding='utf-8'));G=K['gun']
bpy.ops.wm.read_factory_settings(use_empty=True);sc=bpy.context.scene
bpy.ops.import_scene.gltf(filepath=a.dir+'/input/raw.glb')
gun=[o for o in sc.objects if o.type=='MESH'][0];bpy.context.view_layer.update();gun.data.transform(gun.matrix_world)
C=[v.co for v in gun.data.vertices];c=(V(map(min,zip(*C)))+V(map(max,zip(*C))))/2;k=G['length']/G['source_length']
P=np.array([v.co[:] for v in gun.data.vertices]);P=(P-np.array(c)-G['origin_from_bbox_center'])*k-(G['center_x'],0,0)
bpy.data.objects.remove(gun)
def mat(name,hexc,rough,metal):
    m=bpy.data.materials.new(name);m.use_nodes=True;b=m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=(*[(int(hexc[i:i+2],16)/255)**2.2 for i in (0,2,4)],1)
    b.inputs['Roughness'].default_value=rough;b.inputs['Metallic'].default_value=metal;return m
MATS=[mat('hand_frame','6d7074',0.45,0.8),mat('hand_pad','26272a',0.75,0.1),mat('hand_pin','b9bcc0',0.35,0.9),mat('hand_armor','a9acb0',0.4,0.75)]
FRAME,PAD,PIN,ARMOR=range(4)
def obj(bm,mi):
    me=bpy.data.meshes.new('p');bm.to_mesh(me);bm.free()
    for m in MATS: me.materials.append(m)
    for p in me.polygons: p.material_index=mi
    o=bpy.data.objects.new('p',me);sc.collection.objects.link(o);return o
parts=[]
def box(p0,p1,side,w,t,mi,bev=0.003):
    """p0→p1 を長さ、side を幅の向きにした角材"""
    z=(p1-p0);L=z.length;z.normalize();x=(side-z*side.dot(z)).normalized();y=z.cross(x)
    bm=bmesh.new();bmesh.ops.create_cube(bm,size=1)
    R=M((x,y,z)).transposed()
    for v in bm.verts: v.co=(p0+p1)/2+R@V((v.co.x*w,v.co.y*t,v.co.z*L))
    bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
    if hi and bev: bmesh.ops.bevel(bm,geom=list(bm.edges),offset=bev,segments=2,affect='EDGES',profile=0.5)
    parts.append(obj(bm,mi))
def pin(p,axis,r,L,mi=PIN):
    bm=bmesh.new();bmesh.ops.create_cone(bm,cap_ends=True,segments=16 if hi else 8,radius1=r,radius2=r,depth=L)
    R=axis.to_track_quat('Z','Y')
    for v in bm.verts: v.co=p+R@v.co
    parts.append(obj(bm,mi))
def finger(pts,side,w,t):
    """関節の点列から指を作る。内側(銃側)に黒い当て板、各関節に軸"""
    for i,(p0,p1) in enumerate(zip(pts,pts[1:])):
        d=(p1-p0).normalized();g=0.004
        box(p0+d*g,p1-d*g,side,w*(1-0.08*i),t*(1-0.1*i),FRAME)
        box(p0+d*(g*2),p1-d*(g*2),side,w*(0.78-0.06*i),t*(1.22-0.1*i),PAD,0.002)
    for i,p in enumerate(pts[:-1]): pin(p,side,t*0.46*(1-0.08*i),w*1.16)
def hull(pts):
    pts=sorted(set(map(tuple,np.round(pts,4))))
    def half(q):
        h=[]
        for p in q:
            while len(h)>1 and (h[-1][0]-h[-2][0])*(p[1]-h[-2][1])-(h[-1][1]-h[-2][1])*(p[0]-h[-2][0])<=0: h.pop()
            h.append(p)
        return h[:-1]
    return np.array(half(pts)+half(pts[::-1]))
def around(H,th0,th1,r,n=40):
    """凸形の断面の外側を、法線の向き th0→th1(度)で r だけ離れてなぞる"""
    out=[]
    for th in np.radians(np.linspace(th0,th1,n)):
        d=np.array((math.cos(th),math.sin(th)));out.append(H[np.argmax(H@d)]+d*r)
    return np.array(out)
def split(path,fr):
    s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))];acc=np.r_[0,np.cumsum(fr)]*s[-1]/sum(fr)
    return [np.array([np.interp(a_,s,path[:,i]) for i in range(path.shape[1])]) for a_ in acc]
AXIS=V(K['hold']['R']['axes'][1]).normalized()          # グリップの軸(下向き)
def rel(s):
    h=K['hold'][s];X,Y,Z=(V(x).normalized() for x in h['axes']);q=M((X,Y,Z)).transposed().to_quaternion()
    return q@Q((0,1,0),math.radians(-h['yaw'])) if s=='R' else Q((0,0,1),math.radians(h['yaw']))@q
def build(s):
    parts.clear();REL=rel(s);PALM=V(K['hold'][s]['palm']);PT=V(K['hold'][s]['point']);wrist=PT-REL@PALM
    W=0.025;T=0.021;r=T*0.62+0.002
    if s=='R':
        knuckles=[]
        for z in (0.030,0.003,-0.024):                   # 中指・薬指・小指: グリップの前を回る
            m=(np.abs(P[:,2]-z)<0.012)&(P[:,1]>-0.072)&(P[:,1]<0.08)&(np.abs(P[:,0])<0.05)
            path=around(hull(P[m][:,:2]),180,370,r)
            pts=[V((x,y,z)) for x,y in split(path,(0.45,0.33,0.22))]
            finger(pts,V((0,0,1)),W,T);knuckles.append(pts[0])
        # 人差し指: 右側面を前へ出て、引き金にかける
        idx=[V((-0.044,0.000,0.066)),V((-0.038,-0.058,0.070)),V((-0.024,-0.098,0.069)),V((-0.002,-0.108,0.067))]   # 指先は引き金の前
        finger(idx,V((0,0,1)),W*0.8,T*0.75);knuckles.insert(0,idx[0])
        # 親指: グリップの背を越えて左側面を前へ
        th=[V((-0.036,0.038,0.062)),V((-0.004,0.028,0.092)),V((0.032,-0.002,0.090)),V((0.037,-0.046,0.084))]
        finger(th,V((0,0.2,1)),W*1.05,T*1.05)
        base=th[0];back=V((-1,0,0))
    else:
        knuckles=[]
        for y in (-0.384,-0.357,-0.330,-0.303):          # 人差し指から小指: 銃身の下を回って右側面へ
            m=(np.abs(P[:,1]-y)<0.012)&(P[:,2]>0.097)&(P[:,2]<0.19)
            H=hull(P[m][:,[0,2]]);path=around(H,270,162,r)
            start=np.array((H[:,0].max()*0.55,H[:,1].min()-r));path=np.vstack([start,path[path[:,0]<start[0]-0.004]])
            pts=[V((x,y,z)) for x,z in split(path,(0.45,0.33,0.22))]
            finger(pts,V((0,1,0)),W,T);knuckles.append(pts[0])
        m=(np.abs(P[:,1]+0.34)<0.05)&(P[:,2]>0.097)&(P[:,2]<0.19);xl=P[m][:,0].max()
        th=[V((xl*0.55,-0.292,0.078)),V((xl+r,-0.305,0.112)),V((xl+r+0.002,-0.340,0.132)),V((xl+r,-0.376,0.138))]
        finger(th,V((0,0.25,1)),W*1.05,T*1.05)
        base=th[0];back=V((0,0,-1))
    # 掌: 指の付け根を結ぶ土台と、手首までの腕
    a0,a1=knuckles[0],knuckles[-1];mid=sum(knuckles,V())/len(knuckles);root=(wrist*0.45+mid*0.55)
    across=(a1-a0).normalized()
    for p in knuckles+[base]:
        box(root,p,across,0.026,0.017,FRAME)
    pin((a0+a1)/2,across,T*0.34,(a1-a0).length+W*0.8)
    for p in knuckles:                                   # 指の付け根ごとの装甲
        d=(p-root).normalized();box(p-d*0.020+back*0.010,p+d*0.006+back*0.010,across,0.021,0.012,ARMOR,0.004)
    box(mid-across*(a1-a0).length*0.5,mid+across*(a1-a0).length*0.5,(root-mid),0.024,0.020,FRAME,0.004)
    fw=(root-wrist).normalized()
    box(wrist+fw*0.012,root+fw*0.01,across,0.052,0.028,FRAME,0.006)
    box(wrist+fw*0.024+back*0.016,root-fw*0.006+back*0.012,across,0.036,0.009,ARMOR)
    axis=(REL@V((0,0,1))).normalized()                   # 前腕との継ぎ目
    pin(wrist,axis,0.028,0.030,FRAME);pin(wrist+axis*0.012,axis,0.034,0.008,PIN)
    bpy.ops.object.select_all(action='DESELECT')
    for o in parts: o.select_set(True)
    bpy.context.view_layer.objects.active=parts[0];bpy.ops.object.join()
    o=parts[0];o.name=o.data.name=f'slot_arm_{s}_hand'
    inv=REL.inverted().to_matrix().to_4x4()
    o.data.transform(M.Translation(PALM)@inv@M.Translation(-PT))   # 銃の座標 → 手首基準
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35))
    bpy.ops.export_scene.gltf(filepath=f'{a.dst}/{o.name}.glb',use_selection=True,export_yup=True,export_format='GLB')
    o.data.calc_loop_triangles();print('HAND',s,a.variant,len(o.data.loop_triangles))
    bpy.data.objects.remove(o)
os.makedirs(a.dst,exist_ok=True)
for f in os.listdir(a.src):
    if f.endswith('.glb') and not f.endswith('_hand.glb') and not os.path.exists(f'{a.dst}/{f}'): os.symlink(os.path.abspath(f'{a.src}/{f}'),f'{a.dst}/{f}')
for s in 'RL': build(s)
