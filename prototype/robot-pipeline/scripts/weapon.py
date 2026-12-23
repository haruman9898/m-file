"""武器の軽量版を作る: python weapon.py -- --dir weapons/rifle01 --spec rig_spec.json
<dir>/input/raw.glb と hold.json から out/{game,high}/rifle.glb(原点=握り点、+Z が銃口)と、
手首の子にするための取り付け値 attach.json を書き出す。"""
import os,sys,json,math
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
from weapon_common import lowpoly_bake
from mathutils import Vector as V,Quaternion as Q,Matrix as M
a=args('dir','spec',pose='')
if not a.pose: a.pose=a.dir+'/pose.json'   # mx_hold.py --save で作る構え
S=json.load(open(a.spec,encoding='utf-8'));B=S['bake'];K=json.load(open(a.dir+'/hold.json',encoding='utf-8'));G=K['gun']
bpy.ops.wm.read_factory_settings(use_empty=True);sc=bpy.context.scene;sc.render.engine='CYCLES'
bpy.ops.import_scene.gltf(filepath=a.dir+'/input/raw.glb')
hi=[o for o in sc.objects if o.type=='MESH'][0];bpy.context.view_layer.update()
hi.data.transform(hi.matrix_world);hi.matrix_world=M()
C=[v.co for v in hi.data.vertices];c=(V(map(min,zip(*C)))+V(map(max,zip(*C))))/2;k=G['length']/G['source_length']
hi.data.transform(M.Translation(-(c+V(G['origin_from_bbox_center']))));hi.data.transform(M.Scale(k,4))
hi.data.transform(M.Translation((-G['center_x'],0,0)))
errors=[]
for var in ('game','high'):
    n=lowpoly_bake(hi,'rifle',var,G['tris'][var],G['texture'][var],B,f'{a.dir}/out/{var}/rifle.glb')
    if n>G['tris'][var]: errors.append(f'{var}: 三角形 {n} が上限超過')

# 取り付け値(手の向きと掌の位置は銃が基準なので、姿勢によらず一定)。座標は three.js と同じ Y-up
def rel(s):
    return Q(K['hold'][s]['rel'])            # grip_hands.py が逆算した手の向き
inv=rel('R').inverted();pos=V(K['hold']['R']['palm'])-inv@V(K['hold']['R']['point'])
yup=lambda v:[round(x,5) for x in (v[0],v[2],-v[1])]
quat=lambda q:[round(x,5) for x in (q.x,q.z,-q.y,q.w)]                   # three.js の (x,y,z,w)
out={'_':'銃は bone の子にして position と quaternion を入れる。grip_hands の手を使う。','length_m':G['length'],
     'attach':{'bone':'wrist_R','position':yup(pos),'quaternion':quat(inv)}}
if os.path.exists(a.pose):   # 構え(mx_hold.py --save)を、親骨基準の回転にして入れる
    R={n:Q(v) for n,v in json.load(open(a.pose))['R'].items()}
    out['aim_pose']={'_':'各骨のローカル回転(x,y,z,w)。spine は世界基準の回転。腰と脚は含まない',
        'bones':{n:quat(q if n=='spine' else R[S['bones'][n]].inverted()@q) for n,q in R.items() if not n.startswith('weapon')}}
json.dump(out,open(a.dir+'/attach.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
if 'aim_pose' not in out: errors.append(f'構えが無い: {a.pose}')
for e in errors: print('ERROR',e)
if errors: sys.exit(1)
