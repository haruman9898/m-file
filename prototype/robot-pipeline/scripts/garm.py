"""敵ガルム: 一体のGLBを部位に切り分け、切り口をふさぎ、1枚のアトラスに焼き直して書き出す。
python garm.py -- --dir enemies/garm01 --spec rig_spec.json [--only game]
出力: <dir>/out/{game,high}/garm.glb と <dir>/garm_spec.json(部位の親・回転軸・脚の長さ・発射位置。three.js の座標)
向き: 胴と脚を90度回してコア(とシャッター)を正面(+Z)へ。砲塔はそのまま正面。名前の L/R は現行の garm.js と同じで L が x<0。"""
import os,sys,json,math
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
from weapon_common import select,ntris
from mathutils import Vector as V,Matrix as M,kdtree
from mathutils.bvhtree import BVHTree
only=None
if '--only' in sys.argv: i=sys.argv.index('--only');only=sys.argv[i+1];del sys.argv[i:i+2]
a=args('dir','spec')
B=json.load(open(a.spec,encoding='utf-8'))['bake']
G=json.load(open(a.dir+'/parts.json',encoding='utf-8'));K=G['scale'];C=V(G['core']['center']);CR=G['core']['radius']
ROT=M.Rotation(math.radians(-90),4,'Z')          # 元の +X が正面(-Y)になる
def srgb_lin(c): return tuple((x/255)**2.2 for x in c)
# ---------- 部位の判定(面ごと) ----------
LEG=G['leg'];SH=G['shutter'];MS=G['missile']
def read(o):
    me=o.data;n=len(me.vertices);co=np.empty(n*3,np.float32);me.vertices.foreach_get('co',co);co=co.reshape(-1,3).astype(np.float64)
    nl=len(me.loops);lv=np.empty(nl,np.int32);me.loops.foreach_get('vertex_index',lv);return co,lv.reshape(-1,3)
def face_color(o):
    me=o.data;nl=len(me.loops);uv=np.empty(nl*2,np.float32);me.uv_layers.active.data.foreach_get('uv',uv);uv=uv.reshape(-1,3,2).mean(1)%1
    nt=me.materials[0].node_tree;b=[n for n in nt.nodes if n.type=='BSDF_PRINCIPLED'][0];im=b.inputs['Base Color'].links[0].from_node.image
    w,h=im.size;px=np.empty(w*h*4,np.float32);im.pixels.foreach_get(px);px=px.reshape(h,w,4)
    return px[(uv[:,1]*(h-1)).astype(int),(uv[:,0]*(w-1)).astype(int),:3]
NAMES=['body','turret','barrel','core','shutter_F','shutter_B','missile']+[f'leg{i}_{s}' for i in range(4) for s in ('upper','lower','foot')]
FEET=[]
def classify(co,fv,col):
    p=co[fv].mean(1);x,y,z=p.T;L=np.zeros(len(p),np.int32)
    orange=(col[:,0]>0.22)&(col[:,0]>col[:,2]*1.6)
    d=np.linalg.norm(p-np.array(C),axis=1)
    core=(np.abs(d-CR)<0.007)|((np.abs(d-CR)<0.016)&orange)
    core&=z<0.452
    # 脚: 斜め45度の縦の面の中で、付け根から先
    low=co[co[:,2]<0.02];FEET.clear()
    for sx,sy in ((1,-1),(-1,-1),(1,1),(-1,1)):
        c=low[(low[:,0]*sx>0)&(low[:,1]*sy>0)][:,:2].mean(0);u=c/np.linalg.norm(c);FEET.append(u)
    hip,knee,ank=(np.array(LEG[k]) for k in ('hip','knee','ankle'))
    d1=(knee-hip)/np.linalg.norm(knee-hip);d2=(ank-knee)/np.linalg.norm(ank-knee);nb=d1+d2;nb/=np.linalg.norm(nb)
    for i,u in enumerate(FEET):
        r=p[:,:2]@u;t=p[:,:2]@np.array([-u[1],u[0]])
        m=(np.abs(t)<np.where(z<LEG['foot_z']+0.02,0.1,LEG['half_width']))&(r>hip[0])&(z<LEG['top_z'])
        rz=np.stack([r,z],1)
        low_=(rz-knee)@nb>0
        foot=(z<LEG['foot_z'])&(r>0.3)
        L[m]=7+i*3;L[m&low_]=8+i*3;L[m&foot]=9+i*3
    # シャッター(元の +X 側が正面)
    q=np.stack([np.abs(x),z-SH['bulge']*np.clip(np.abs(y)/0.12,0,1.3)**2],1)
    h,tp=np.array(SH['hinge']),np.array(SH['tip']);s=tp-h;t=((q-h)@s)/(s@s);dist=np.linalg.norm(q-h-np.clip(t,0,1.1)[:,None]*s,axis=1)
    sh=(dist<SH['thick'])&(t>0.04)&(np.abs(y)<SH['half_width'])&~core
    sh|=(np.abs(x)>0.163)&(z>0.26)&(z<0.47)&(np.abs(y)<0.24)&~core      # 胴より外に出た板の端
    L[sh&(x>0)]=4;L[sh&(x<0)]=5
    ms=(x>MS['x_min'])&(z>MS['z'][0])&(z<MS['z'][1])&(np.abs(y)<MS['half_depth']);L[ms]=6
    tu=z>G['turret_cut_z'];L[tu]=1;L[tu&(y<G['barrel_cut_y'])&(np.abs(x)<0.05)]=2
    L[core]=3
    near=(L==0)&(dist<0.055)&(t>0.04)&(np.abs(x)>0.1)&(z<0.452)&(np.abs(y)<SH['half_width'])   # 板の裏側や端の面は板と一緒に動かす
    L[near&(x>0)]=4;L[near&(x<0)]=5
    # 開口の内側(球の手前)に残る面は板に付ける。閉じれば元の形、開けば板と一緒に上へ逃げる
    inner=(L==0)&((d<CR+0.022)|((np.hypot(y,z-C.z)<CR+0.012)&(np.abs(x)>0.07)))&(z<0.452)
    L[inner&(z>0.3)&(x>0)]=4;L[inner&(z>0.3)&(x<0)]=5;L[inner&(z>0.2)&(z<=0.3)]=-1
    return L
def clean(L,fv):
    """部位ごとに大きな塊だけを残し、飛び地は胴へ戻す"""
    edges=np.sort(np.concatenate([fv[:,[0,1]],fv[:,[1,2]],fv[:,[2,0]]]),1);fid=np.tile(np.arange(len(fv)),3)
    key=edges[:,0].astype(np.int64)*10_000_000+edges[:,1];o=np.argsort(key,kind='stable');key=key[o];fid=fid[o]
    same=key[1:]==key[:-1];pa,pb=fid[:-1][same],fid[1:][same];k=L[pa]==L[pb];pa,pb=pa[k],pb[k]
    root=np.arange(len(fv))
    while True:
        m=np.minimum(root[pa],root[pb]);new=root.copy();np.minimum.at(new,pa,m);np.minimum.at(new,pb,m);new=new[new]
        if np.array_equal(new,root): break
        root=new
    size=np.bincount(root,minlength=len(fv))
    for lab in range(len(NAMES)):
        if lab in (0,3): continue
        ids=np.where(L==lab)[0]
        if len(ids)==0: continue
        big=size[root[ids]].max();L[ids[size[root[ids]]<big*(0.005 if NAMES[lab].startswith('shutter') else 0.12)]]=0
    # 胴側の小さなかけら(部位に囲まれて残った面)は捨てる
    drop=(size[root]<300)&(L!=3)
    body_=np.where(L==0)[0];drop[body_[size[root[body_]]<size[root[body_]].max()*0.03]]=True   # 胴は元が一体なので、離れた小片は切れ残り
    L[drop]=-1
    return L
# ---------- 読み込みと切り分け ----------
bpy.ops.wm.read_factory_settings(use_empty=True);sc=bpy.context.scene;sc.render.engine='CYCLES'
def load():
    old=set(sc.objects);bpy.ops.import_scene.gltf(filepath=a.dir+'/input/raw.glb')
    o=[o for o in set(sc.objects)-old if o.type=='MESH'][0];bpy.context.view_layer.update();o.data.transform(o.matrix_world);o.matrix_world=M();return o
hi=load();hi.name='hi'
work=hi.copy();work.data=hi.data.copy();sc.collection.objects.link(work);select(work,active=work)
bm=bmesh.new();bm.from_mesh(work.data);bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=1e-5);bmesh.ops.triangulate(bm,faces=bm.faces);bm.to_mesh(work.data);bm.free()
co,fv=read(work);col=face_color(work)
L=clean(classify(co,fv,col),fv)
print('LABEL',{NAMES[i]:int((L==i).sum()) for i in range(len(NAMES))})
# コアの色(球に貼り直すため、橙の面を覚える)
cen=co[fv].mean(1);ok=(L==3)&(col[:,0]>0.22)&(col[:,0]>col[:,2]*1.6)
CP,CC=cen[ok],col[ok]
while work.data.uv_layers: work.data.uv_layers.remove(work.data.uv_layers[0])
work.data.materials.clear()
def part_mesh(lab):
    ids=np.where(L==lab)[0];f=fv[ids];u,inv=np.unique(f,return_inverse=True)
    me=bpy.data.meshes.new(NAMES[lab]);me.from_pydata(co[u].tolist(),[],inv.reshape(-1,3).tolist());me.update()
    o=bpy.data.objects.new(NAMES[lab],me);sc.collection.objects.link(o);return o
BASE={n:part_mesh(i) for i,n in enumerate(NAMES) if n!='core' and (L==i).any()}
bpy.data.objects.remove(work)
for n,o in BASE.items(): o.name='src_'+n;o.hide_render=True      # 焼き込み(陰影)に写り込ませない
def kind(n): return n.split('_')[-1] if n.startswith('leg') else ('shutter' if n.startswith('shutter') else n)
def mat(name,rgb,rough,metal,emit=None):
    m=bpy.data.materials.new(name);m.use_nodes=True;b=m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=(*srgb_lin(rgb),1);b.inputs['Roughness'].default_value=rough;b.inputs['Metallic'].default_value=metal;return m
DARK=mat('garm_dark',(46,47,49),0.6,0.4);PIN=mat('garm_pin',(78,80,84),0.45,0.7)
def bake_source(sock):
    n=sock.links[0].from_node
    while n.type!='TEX_IMAGE': n=[i for i in n.inputs if i.links][0].links[0].from_node
    return n.outputs[0]
def core_texture(w,h):
    kd=kdtree.KDTree(len(CP))
    for i,p in enumerate(CP): kd.insert(p,i)
    kd.balance();W2,H2=256,128;t=np.zeros((H2,W2,3),np.float32)
    for j in range(H2):
        th=math.pi*((j+0.5)/H2-0.5)
        for i in range(W2):
            ph=2*math.pi*(i+0.5)/W2-math.pi
            d=V((math.cos(th)*math.cos(ph),math.cos(th)*math.sin(ph),math.sin(th)))
            # 胴に隠れていた向きは、見えていた下半分・左右の面に折り返して色を取る
            sx=math.copysign(max(abs(d.x),abs(d.y)),d.x);q=C+V((sx,math.copysign(min(abs(d.x),abs(d.y)),d.y),-min(abs(d.z),0.5)))*CR
            t[j,i]=np.mean([CC[k] for _,k,_ in kd.find_n(q,24)],axis=0)
    img=bpy.data.images.new('core',w,h,alpha=True)
    yi=np.clip((np.arange(h)+0.5)/h*H2-0.5,0,H2-1);xi=(np.arange(w)+0.5)/w*W2-0.5
    y0=yi.astype(int);y1=np.minimum(y0+1,H2-1);x0=np.floor(xi).astype(int)%W2;x1=(x0+1)%W2;fy=(yi-y0)[:,None,None];fx=(xi-np.floor(xi))[None,:,None]
    up=(t[y0][:,x0]*(1-fx)+t[y0][:,x1]*fx)*(1-fy)+(t[y1][:,x0]*(1-fx)+t[y1][:,x1]*fx)*fy
    px=np.ones((h,w,4),np.float32);px[:,:,:3]=up*np.array([0.92,0.72,0.6],np.float32);img.pixels.foreach_set(px.ravel());img.pack();return img
def core_object(var):
    seg,ring=(32,20) if var=='game' else (72,48)
    vs=[];uvs=[];fs=[]
    for j in range(ring+1):
        th=math.pi*(j/ring-0.5)
        for i in range(seg+1):
            ph=2*math.pi*i/seg-math.pi;vs.append(C+V((math.cos(th)*math.cos(ph),math.cos(th)*math.sin(ph),math.sin(th)))*CR*0.995);uvs.append((i/seg,j/ring))
    for j in range(ring):
        for i in range(seg):
            a_=j*(seg+1)+i;q=[a_,a_+1,a_+seg+2,a_+seg+1]
            if j==0: q=[a_,a_+seg+2,a_+seg+1]
            elif j==ring-1: q=[a_,a_+1,a_+seg+1]
            fs.append(q)
    me=bpy.data.meshes.new('core');me.from_pydata(vs,[],fs);me.update()
    layer=me.uv_layers.new(name='UVMap')
    for p in me.polygons:
        p.use_smooth=True
        for li in p.loop_indices: layer.data[li].uv=uvs[me.loops[li].vertex_index]
    img=core_texture(*((1024,512) if var=='game' else (2048,1024)))
    m=bpy.data.materials.new('garm_core');m.use_nodes=True;nt=m.node_tree;b=nt.nodes['Principled BSDF']
    t=nt.nodes.new('ShaderNodeTexImage');t.image=img;nt.links.new(t.outputs[0],b.inputs['Base Color']);nt.links.new(t.outputs[0],b.inputs['Emission Color'])
    b.inputs['Emission Strength'].default_value=0.45;b.inputs['Roughness'].default_value=0.6;b.inputs['Metallic'].default_value=0
    me.materials.append(m);o=bpy.data.objects.new('core',me);sc.collection.objects.link(o);return o
# ---------- 関節(回転前の座標) ----------
def legpt(i,key): r,z=LEG[key];u=FEET[i];return V((u[0]*r,u[1]*r,z))
def pivot(n):
    if n.startswith('leg'): return legpt(int(n[3]),{'upper':'hip','lower':'knee','foot':'ankle'}[n.split('_')[1]])
    if n in ('turret',): return V((0,0,G['turret_cut_z']))
    if n=='barrel': return V((0,G['barrel_cut_y'],0.662))
    if n=='core': return C.copy()
    if n.startswith('shutter'): return V(((1 if n=='shutter_F' else -1)*SH['hinge'][0],0,SH['hinge'][1]))
    return V((0,0,0))
def cap(o):
    """切り口を暗い面でふさぐ(焼き込みの後。新しい面だけ材質1)"""
    o.data.materials.append(DARK)
    bm=bmesh.new();bm.from_mesh(o.data)
    edges=[e for e in bm.edges if len(e.link_faces)==1]
    res=bmesh.ops.holes_fill(bm,edges=edges,sides=0)
    for f in res['faces']: f.material_index=len(o.data.materials)-1
    bm.to_mesh(o.data);bm.free();return len(res['faces'])
def pin(name,center,axis,r,length,m,seg):
    bm=bmesh.new();bmesh.ops.create_cone(bm,cap_ends=True,segments=seg,radius1=r,radius2=r,depth=length)
    q=V(axis).to_track_quat('Z','Y')
    for v in bm.verts: v.co=V(center)+q@v.co
    me=bpy.data.meshes.new(name);bm.to_mesh(me);bm.free();me.materials.append(m)
    o=bpy.data.objects.new(name,me);sc.collection.objects.link(o);return o
def join(obs):
    select(*obs,active=obs[0]);bpy.ops.object.join();return obs[0]

errors=[]
for var in (['game','high'] if not only else [only]):
    size=G['atlas'][var];parts={}
    img=None;mats=[]
    for n,src in BASE.items():
        lo=src.copy();lo.data=src.data.copy();sc.collection.objects.link(lo);lo.name=n+'_lo';lo.hide_render=False;select(lo,active=lo)
        target=G['tris'][var][kind(n)]
        for _ in range(3):
            t=ntris(lo)
            if t<=target: break
            md=lo.modifiers.new('d','DECIMATE');md.ratio=target*0.98/t;md.use_collapse_triangulate=True;bpy.ops.object.modifier_apply(modifier=md.name)
        m=bpy.data.materials.new('p_'+n);m.use_nodes=True;lo.data.materials.append(m);mats.append(m);parts[n]=lo
    img={k:bpy.data.images.new(f'{var}_{k}',size,size,alpha=True) for k in ('alb','orm','nrm','ao')}
    for k in ('orm','nrm','ao'): img[k].colorspace_settings.name='Non-Color'
    lo=join(list(parts.values()));lo.name='lo'
    lo.data.uv_layers.new(name='UVMap')
    bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66),island_margin=0.001);bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(45))
    nodes=[]
    for m in mats:
        nd=m.node_tree.nodes.new('ShaderNodeTexImage');m.node_tree.nodes.active=nd;nodes.append((m,nd))
    st=hi.data.materials[0].node_tree
    bsdf=[n for n in st.nodes if n.type=='BSDF_PRINCIPLED'][0];out=[n for n in st.nodes if n.type=='OUTPUT_MATERIAL'][0]
    em=st.nodes.new('ShaderNodeEmission')
    for key,typ,samples in (('alb','EMIT',4),('orm','EMIT',4),('nrm','NORMAL',4),('ao','AO',B['ao_samples'])):
        for m,nd in nodes: nd.image=img[key];m.node_tree.nodes.active=nd
        sc.cycles.samples=samples
        if typ=='EMIT': st.links.new(bake_source(bsdf.inputs['Base Color' if key=='alb' else 'Roughness']),em.inputs[0]);st.links.new(em.outputs[0],out.inputs[0])
        else: st.links.new(bsdf.outputs[0],out.inputs[0])
        if typ=='AO':
            hi.hide_render=True;select(lo,active=lo);bpy.ops.object.bake(type='AO',margin=4,use_selected_to_active=False);hi.hide_render=False
        else:
            select(hi,lo,active=lo);bpy.ops.object.bake(type=typ,margin=4,use_selected_to_active=True,cage_extrusion=B['cage_extrusion'],max_ray_distance=B['max_ray_distance'])
        print('BAKED',var,key)
    def arr(i): v=np.empty(size*size*4,np.float32);i.pixels.foreach_get(v);return v.reshape(-1,4)
    orm=arr(img['orm']);orm[:,0]=arr(img['ao'])[:,0];orm[:,3]=1;img['orm'].pixels.foreach_set(orm.ravel())
    for k in ('alb','orm','nrm'): img[k].pack()
    for m in mats:                                   # 部位ごとの材質(画像は共有)
        t=m.node_tree;t.nodes.clear()
        o_=t.nodes.new('ShaderNodeOutputMaterial');p=t.nodes.new('ShaderNodeBsdfPrincipled');t.links.new(p.outputs[0],o_.inputs[0])
        def tex(i): n_=t.nodes.new('ShaderNodeTexImage');n_.image=i;return n_
        t.links.new(tex(img['alb']).outputs[0],p.inputs['Base Color'])
        sep=t.nodes.new('ShaderNodeSeparateColor');t.links.new(tex(img['orm']).outputs[0],sep.inputs[0])
        t.links.new(sep.outputs[1],p.inputs['Roughness']);t.links.new(sep.outputs[2],p.inputs['Metallic'])
        nm=t.nodes.new('ShaderNodeNormalMap');t.links.new(tex(img['nrm']).outputs[0],nm.inputs['Color']);t.links.new(nm.outputs[0],p.inputs['Normal'])
        g=bpy.data.node_groups.get('glTF Material Output')
        if not g: g=bpy.data.node_groups.new('glTF Material Output','ShaderNodeTree');g.interface.new_socket('Occlusion',in_out='INPUT',socket_type='NodeSocketFloat')
        gn=t.nodes.new('ShaderNodeGroup');gn.node_tree=g;t.links.new(sep.outputs[0],gn.inputs['Occlusion'])
    select(lo,active=lo);bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT');bpy.ops.mesh.separate(type='MATERIAL');bpy.ops.object.mode_set(mode='OBJECT')
    parts={}
    for o in [o for o in sc.objects if o.type=='MESH' and o!=hi and not o.name.startswith('src_')]:
        idx=o.data.polygons[0].material_index;m=o.data.materials[idx]
        o.data.materials.clear();o.data.materials.append(m)
        for p in o.data.polygons: p.material_index=0
        parts[m.name.split('.')[0][2:]]=o
    for n,o in parts.items(): o.name=n+'_tmp';print('CAP',n,cap(o))
    parts['core']=core_object(var)
    # 関節の軸(切り口を隠す)
    seg=12 if var=='game' else 24
    for i,u in enumerate(FEET):
        ax=V((-u[1],u[0],0))
        parts[f'leg{i}_upper']=join([parts[f'leg{i}_upper'],pin('p',legpt(i,'hip'),ax,0.030,0.085,PIN,seg)])
        parts[f'leg{i}_lower']=join([parts[f'leg{i}_lower'],pin('p',legpt(i,'knee'),ax,0.030,0.078,PIN,seg)])
        parts[f'leg{i}_foot']=join([parts[f'leg{i}_foot'],pin('p',legpt(i,'ankle'),ax,0.028,0.072,PIN,seg)])
    parts['turret']=join([parts['turret'],pin('p',(0,0,G['turret_cut_z']),(0,0,1),0.062,0.03,DARK,seg*2)])
    for n,o in parts.items(): o.name=n
    # ---------- 配置: 胴・脚・コア・シャッターを90度回し、ミサイルは正面向きのまま左(x<0)の端へ ----------
    piv={n:pivot(n) for n in parts}
    for n,o in parts.items():
        if n in ('turret','barrel','missile'): continue
        o.data.transform(ROT);piv[n]=ROT@piv[n]
    mo=parts['missile'];mo.data.transform(M.Scale(-1,4,(1,0,0)));mo.data.flip_normals()
    cos=[v.co for v in mo.data.vertices];lo_=V(map(min,zip(*cos)));hi_=V(map(max,zip(*cos)))
    body=parts['body'];body.data.calc_loop_triangles()
    tree=BVHTree.FromPolygons([v.co for v in body.data.vertices],[tuple(t.vertices) for t in body.data.loop_triangles])
    hit=tree.ray_cast(V((-1,0,MS['mount_z'])),V((1,0,0)))[0]
    anchor=V((hit.x,0,MS['mount_z']))
    move=anchor+V((0.006,0,0))-V((hi_.x,(lo_.y+hi_.y)/2,(lo_.z+hi_.z)/2))
    mo.data.transform(M.Translation(move));piv['missile']=anchor
    parts['body']=join([parts['body'],pin('p',anchor+V((-0.004,0,0)),(1,0,0),0.03,0.03,DARK,seg)])
    # 左右・前後の名前を付ける
    final={}
    for i in range(4):
        u=ROT@V((FEET[i][0],FEET[i][1],0));tag=('F' if u.y<0 else 'B')+('L' if u.x<0 else 'R')
        for s in ('upper','lower','foot'): final[f'leg{i}_{s}']=f'leg{tag}_{s}'
    nm=lambda n: final.get(n,n)
    PARENT={n:'garm' for n in parts};PARENT['barrel']='turret'
    for i in range(4): PARENT[f'leg{i}_lower']=f'leg{i}_upper';PARENT[f'leg{i}_foot']=f'leg{i}_lower'
    root=bpy.data.objects.new('garm',None);sc.collection.objects.link(root)
    for n,o in parts.items():
        o.data.transform(M.Translation(-piv[n]));o.data.transform(M.Scale(K,4));o.name=nm(n);o.data.name=nm(n)
    for n,o in parts.items():
        par=root if PARENT[n]=='garm' else parts[PARENT[n]];o.parent=par
        o.location=(piv[n]-(V() if PARENT[n]=='garm' else piv[PARENT[n]]))*K
    bpy.context.view_layer.update()
    for n_,o in parts.items():
        if o.name!=nm(n_): errors.append(f'名前が重複: {o.name}')
    for s_ in BASE.values(): s_.hide_set(True)
    os.makedirs(f'{a.dir}/out/{var}',exist_ok=True)
    select(root,*parts.values(),active=root)
    bpy.ops.export_scene.gltf(filepath=f'{a.dir}/out/{var}/garm.glb',use_selection=True,export_yup=True,export_format='GLB',export_image_format='WEBP',export_image_quality=90)
    tris={o.name:ntris(o) for o in parts.values()};print('DONE',var,sum(tris.values()),tris)
    if sum(tris.values())>{'game':22000,'high':105000}[var]: errors.append(f'{var}: 三角形 {sum(tris.values())} が上限超過')
    # 仕様(three.js の座標)
    y3=lambda v:[round(float(c),4) for c in (v[0]*K,v[2]*K,-v[1]*K)]
    mc=[V(c)*(1/K)+piv['missile'] for c in parts['missile'].bound_box]
    bar=[V(c)*(1/K)+piv['barrel'] for c in parts['barrel'].bound_box]
    spec={'_':'座標は three.js(Y上, +Z正面)、単位は現行 garm.js のローカル単位。position は garm 直下から見た各部位の原点。',
          'nodes':{nm(n):{'parent':nm(PARENT[n]) if PARENT[n]!='garm' else 'garm','position':y3(piv[n])} for n in parts},
          'shutter':{'axis':[1,0,0],'open_deg':{'shutter_F':-SH['open_deg'],'shutter_B':SH['open_deg']}},
          'muzzle':{'barrel':y3(V((0,min(c.y for c in bar),piv['barrel'].z))),'missile':y3(V((sum(c.x for c in mc)/8,min(c.y for c in mc),sum(c.z for c in mc)/8)))},
          'legs':{nm(f'leg{i}_upper')[:5]:{k:y3(ROT@legpt(i,k)) for k in ('hip','knee','ankle')} for i in range(4)}}
    json.dump(spec,open(a.dir+'/garm_spec.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
    for o in list(parts.values())+[root]: bpy.data.objects.remove(o)
for e in errors: print('ERROR',e)
if errors: sys.exit(1)
