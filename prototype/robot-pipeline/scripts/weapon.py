"""武器の軽量版を作る: python weapon.py -- --dir weapons/rifle01 --spec rig_spec.json
<dir>/input/raw.glb と hold.json から out/{game,high}/rifle.glb(原点=握り点、+Z が銃口)と、
手首の子にするための取り付け値 attach.json を書き出す。"""
import os,sys,json,math
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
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
def select(*obs,active):
    bpy.ops.object.select_all(action='DESELECT')
    for x in obs: x.select_set(True)
    bpy.context.view_layer.objects.active=active
def ntris(o): o.data.calc_loop_triangles();return len(o.data.loop_triangles)
errors=[]
for var in ('game','high'):
    target,size=G['tris'][var],G['texture'][var]
    lo=hi.copy();lo.data=hi.data.copy();sc.collection.objects.link(lo);lo.name='rifle_'+var;select(lo,active=lo)
    bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT');bpy.ops.mesh.remove_doubles(threshold=1e-5);bpy.ops.object.mode_set(mode='OBJECT')
    for _ in range(3):
        n=ntris(lo)
        if n<=target: break
        m=lo.modifiers.new('d','DECIMATE');m.ratio=target*0.98/n;m.use_collapse_triangulate=True;bpy.ops.object.modifier_apply(modifier=m.name)
    lo.data.materials.clear()
    while lo.data.uv_layers: lo.data.uv_layers.remove(lo.data.uv_layers[0])
    lo.data.uv_layers.new(name='UVMap')
    bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66),island_margin=0.003);bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(45))
    m=bpy.data.materials.new('rifle_'+var);m.use_nodes=True;t=m.node_tree;lo.data.materials.append(m)
    node=t.nodes.new('ShaderNodeTexImage');t.nodes.active=node
    src=hi.data.materials[0];st=src.node_tree
    bsdf=[n for n in st.nodes if n.type=='BSDF_PRINCIPLED'][0];out=[n for n in st.nodes if n.type=='OUTPUT_MATERIAL'][0]
    def source(sock):
        n=sock.links[0].from_node
        while n.type!='TEX_IMAGE': n=[i for i in n.inputs if i.links][0].links[0].from_node
        return n.outputs[0]
    em=st.nodes.new('ShaderNodeEmission');maps={}
    for key,typ,samples,data in (('alb','EMIT',4,False),('orm','EMIT',4,True),('nrm','NORMAL',4,True),('ao','AO',B['ao_samples'],True)):
        img=bpy.data.images.new(f'{var}_{key}',size,size,alpha=True)
        if data: img.colorspace_settings.name='Non-Color'
        node.image=img;sc.cycles.samples=samples
        if typ=='EMIT': st.links.new(source(bsdf.inputs['Base Color' if key=='alb' else 'Roughness']),em.inputs[0]);st.links.new(em.outputs[0],out.inputs[0])
        else: st.links.new(bsdf.outputs[0],out.inputs[0])
        if typ=='AO':
            hi.hide_render=True;select(lo,active=lo);bpy.ops.object.bake(type='AO',margin=B['margin'],use_selected_to_active=False);hi.hide_render=False
        else:
            select(hi,lo,active=lo)
            bpy.ops.object.bake(type=typ,margin=B['margin'],use_selected_to_active=True,cage_extrusion=B['cage_extrusion'],max_ray_distance=B['max_ray_distance'])
        maps[key]=img
    def arr(i): v=np.empty(size*size*4,np.float32);i.pixels.foreach_get(v);return v.reshape(-1,4)
    orm=arr(maps['orm']);orm[:,0]=arr(maps['ao'])[:,0];orm[:,3]=1;maps['orm'].pixels.foreach_set(orm.ravel())
    for key in ('alb','orm','nrm'): maps[key].pack()
    t.nodes.clear()
    o_=t.nodes.new('ShaderNodeOutputMaterial');p=t.nodes.new('ShaderNodeBsdfPrincipled');t.links.new(p.outputs[0],o_.inputs[0])
    def tex(i): n=t.nodes.new('ShaderNodeTexImage');n.image=i;return n
    t.links.new(tex(maps['alb']).outputs[0],p.inputs['Base Color'])
    sep=t.nodes.new('ShaderNodeSeparateColor');t.links.new(tex(maps['orm']).outputs[0],sep.inputs[0])
    t.links.new(sep.outputs[1],p.inputs['Roughness']);t.links.new(sep.outputs[2],p.inputs['Metallic'])
    nm=t.nodes.new('ShaderNodeNormalMap');t.links.new(tex(maps['nrm']).outputs[0],nm.inputs['Color']);t.links.new(nm.outputs[0],p.inputs['Normal'])
    g=bpy.data.node_groups.get('glTF Material Output')
    if not g:
        g=bpy.data.node_groups.new('glTF Material Output','ShaderNodeTree');g.interface.new_socket('Occlusion',in_out='INPUT',socket_type='NodeSocketFloat')
    gn=t.nodes.new('ShaderNodeGroup');gn.node_tree=g;t.links.new(sep.outputs[0],gn.inputs['Occlusion'])
    d=f'{a.dir}/out/{var}';os.makedirs(d,exist_ok=True);lo.name='rifle';lo.data.name='rifle';select(lo,active=lo)
    bpy.ops.export_scene.gltf(filepath=d+'/rifle.glb',use_selection=True,export_yup=True,export_format='GLB',export_image_format='WEBP',export_image_quality=92)
    n=ntris(lo);print('DONE',var,n)
    if n>target: errors.append(f'{var}: 三角形 {n} が上限超過')
    bpy.data.objects.remove(lo)

# 取り付け値(手の向きと掌の位置は銃が基準なので、姿勢によらず一定)。座標は three.js と同じ Y-up
def rel(s):
    h=K['hold'][s];X,Y,Z=(V(x).normalized() for x in h['axes']);q=M((X,Y,Z)).transposed().to_quaternion()
    return q@Q((0,1,0),math.radians(-h['yaw'])) if s=='R' else Q((0,0,1),math.radians(h['yaw']))@q
inv=rel('R').inverted();pos=V(K['hold']['R']['palm'])-inv@V(K['hold']['R']['point'])
yup=lambda v:[round(x,5) for x in (v[0],v[2],-v[1])]
quat=lambda q:[round(x,5) for x in (q.x,q.z,-q.y,q.w)]                   # three.js の (x,y,z,w)
out={'_':'銃は bone の子にして position と quaternion を入れる。mech_hands の手を使う。','length_m':G['length'],
     'attach':{'bone':'wrist_R','position':yup(pos),'quaternion':quat(inv)}}
if os.path.exists(a.pose):   # 構え(mx_hold.py --save)を、親骨基準の回転にして入れる
    R={n:Q(v) for n,v in json.load(open(a.pose))['R'].items()}
    out['aim_pose']={'_':'各骨のローカル回転(x,y,z,w)。spine は世界基準の回転。腰と脚は含まない',
        'bones':{n:quat(q if n=='spine' else R[S['bones'][n]].inverted()@q) for n,q in R.items() if not n.startswith('weapon')}}
json.dump(out,open(a.dir+'/attach.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
if 'aim_pose' not in out: errors.append(f'構えが無い: {a.pose}')
for e in errors: print('ERROR',e)
if errors: sys.exit(1)
