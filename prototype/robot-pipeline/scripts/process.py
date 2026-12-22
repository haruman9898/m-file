"""工程4: 対称化・部位分割・蓋・ローポリ化・ベイク・原点合わせ・GLB書き出し・検査
blender -b -P process.py -- --input raw.glb --spec rig_spec.json --outdir out [--variants game,high]
"""
import os,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
from common import _cut
a=args('input','spec','outdir',variants='game,high')
S=json.load(open(a.spec,encoding='utf-8'));B=S['bake']
o,bm=load_source(a.input,S)
symmetrize(bm)
for R_ in S.get('rebuild',[]):
    q=R_.get('remove')
    if not q: continue
    def hit(c,pad=0): x,y,z=abs(c.x),c.z,-c.y; return all(q[k][0]-pad<=v<q[k][1]+pad for k,v in (('ax',x),('y',y),('z',z)))
    for key,axis,sg in (('ax',0,(1,-1)),('y',2,(1,)),('z',1,(-1,))):   # 箱の面で割ってから消す(縁をそろえる)
        for v in q[key]:
            for s_ in sg: _cut(bm,axis,s_*v,near=lambda c:hit(c,0.02))
    bmesh.ops.delete(bm,geom=[f for f in bm.faces if hit(f.calc_center_median())],context='FACES')
    seen=set();junk=[]   # 消した後に残る小さな切れ端
    for f in bm.faces:
        if f in seen or not hit(f.calc_center_median(),0.02): continue
        st=[f];seen.add(f);g=[]
        while st:   # かたまりは最後までたどる(途中で止めると残りが小片に見える)
            a_=st.pop();g.append(a_)
            for e in a_.edges:
                for h in e.link_faces:
                    if h not in seen: seen.add(h);st.append(h)
        if len(g)<3000: junk+=g
    bmesh.ops.delete(bm,geom=junk,context='FACES')
precut(bm,S);names,lab=classify(bm,S)
for f in bm.faces: f.material_index=int(lab[f.index]);f.smooth=True
src_mat=o.data.materials[0]
bm.to_mesh(o.data);bm.free()
sc=bpy.context.scene;sc.render.engine="CYCLES"

# 元テクスチャ
def img_of(sock):
    n=sock.links[0].from_node
    while n.type!='TEX_IMAGE': n=[i for i in n.inputs if i.links][0].links[0].from_node
    return n.image
bsdf=[n for n in src_mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED'][0]
ALB=img_of(bsdf.inputs['Base Color']);NRM=img_of(bsdf.inputs['Normal']);ORM=img_of(bsdf.inputs['Roughness'])
def hexlin(h): return tuple((int(h[i:i+2],16)/255)**2.2 for i in (1,3,5))+(1,)
def bake_mat(name,cap):
    m=bpy.data.materials.new(name);m.use_nodes=True;t=m.node_tree;t.nodes.clear()
    out=t.nodes.new('ShaderNodeOutputMaterial');p=t.nodes.new('ShaderNodeBsdfPrincipled');e=t.nodes.new('ShaderNodeEmission')
    srcs={}
    for key,img,const in (('alb',ALB,hexlin(S['internal_frame']['color'])),('orm',ORM,(1,0.7,0.3,1))):
        if cap: n=t.nodes.new('ShaderNodeRGB');n.outputs[0].default_value=const
        else: n=t.nodes.new('ShaderNodeTexImage');n.image=img
        srcs[key]=n.outputs[0]
    if not cap:
        n=t.nodes.new('ShaderNodeTexImage');n.image=NRM;nm=t.nodes.new('ShaderNodeNormalMap')
        t.links.new(n.outputs[0],nm.inputs['Color']);t.links.new(nm.outputs[0],p.inputs['Normal'])
    return m,(t,out,p,e,srcs)
skin,skin_h=bake_mat('src',False);cap,cap_h=bake_mat('cap',True)
def set_mode(mode):
    for t,out,p,e,srcs in (skin_h,cap_h):
        if mode=='normal': t.links.new(p.outputs[0],out.inputs[0])
        else: t.links.new(srcs[mode],e.inputs[0]);t.links.new(e.outputs[0],out.inputs[0])

def orient_to(b,fixed):
    """蓋の面の向きを隣の面に合わせる。元の面は向きが正しいので変えない
    (recalc_face_normals は開いた形だと元の面まで裏返し、ブラウザでAOが黒くなる)"""
    seen=set(fixed);st=list(fixed)
    while st:
        f=st.pop()
        for e in list(f.edges):   # normal_flip は巡回順を変えるので、先に一覧にする
            if len(e.link_faces)!=2: continue
            for g in list(e.link_faces):
                if g in seen: continue
                if not e.is_contiguous: g.normal_flip()
                seen.add(g);st.append(g)
    b.normal_update()

def obj_from(name,keep):
    me=o.data.copy();ob=bpy.data.objects.new(name,me);sc.collection.objects.link(ob)
    b=bmesh.new();b.from_mesh(me)
    V=S['overlap'];pname=name[:-4];extra=set()
    parent=V['parent'].get(pname)
    if parent:   # 親の部位との境目から length 以内の親の面も取り込む
        pi=names.index(parent)
        seam=[v for v in b.verts if {keep,pi}<={f.material_index for f in v.link_faces}]
        if seam:
            kd=mathutils.kdtree.KDTree(len(seam))
            for i,v in enumerate(seam): kd.insert(v.co,i)
            kd.balance()
            extra={f for f in b.faces if f.material_index==pi and kd.find(f.calc_center_median())[2]<V['length']}
            b.normal_update()
            sunk={v for f in extra for v in f.verts if all(g.material_index!=keep for g in v.link_faces)}
            for v,n in [(v,v.normal.copy()) for v in sunk]: v.co-=n*V['inset']
    bmesh.ops.delete(b,geom=[f for f in b.faces if f.material_index!=keep and f not in extra],context='FACES')
    for f in b.faces: f.material_index=0
    # 切り口に蓋
    old=set(b.faces)
    edges=[e for e in b.edges if e.is_boundary]
    bmesh.ops.holes_fill(b,edges=edges,sides=0)
    rest=[e for e in b.edges if e.is_boundary]
    if rest: bmesh.ops.triangle_fill(b,edges=rest,use_beauty=True,use_dissolve=False)
    caps=[f for f in b.faces if f not in old]
    for f in caps: f.material_index=1;f.smooth=False
    bmesh.ops.triangulate(b,faces=b.faces[:])
    orient_to(b,[f for f in b.faces if f.material_index==0])
    open_edges=sum(e.is_boundary for e in b.edges)
    me.materials.clear();me.materials.append(skin);me.materials.append(cap)
    b.to_mesh(me);b.free()
    return ob,open_edges

def select(*obs,active):
    bpy.ops.object.select_all(action='DESELECT')
    for x in obs: x.select_set(True)
    bpy.context.view_layer.objects.active=active

def ntris(ob): ob.data.calc_loop_triangles();return len(ob.data.loop_triangles)

def tube(b,path,radius,sides):
    pts=[bl(p) for p in path];rings=[];n=None
    for i,p in enumerate(pts):
        d=(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
        n=d.orthogonal().normalized() if n is None else (n-d*n.dot(d)).normalized()
        m=d.cross(n)
        rings.append([b.verts.new(p+(n*math.cos(k*math.tau/sides)+m*math.sin(k*math.tau/sides))*radius) for k in range(sides)])
    fs=[b.faces.new((r0[k],r0[(k+1)%sides],r1[(k+1)%sides],r1[k])) for r0,r1 in zip(rings,rings[1:]) for k in range(sides)]
    fs+=[b.faces.new(list(reversed(rings[0]))),b.faces.new(rings[-1])]
    return fs

def plate(b,R_):
    """背面へ張り出す六角の板。奥(back+depth)は元の形に埋め、背面の縁を面取りする"""
    cx,cy=R_['center'];w=R_['width']/2;wb=R_.get('bottom_width',R_['width'])/2;h=R_['height']/2;c=R_['chamfer'];z0=R_['back'];z1=z0+R_['depth']
    def ring(z,i):   # 上が広い台形(角を落とした六角)
        return [b.verts.new(bl((cx+x,cy+y,z))) for x,y in ((-w+i,h-i-c),(-w+i+c,h-i),(w-i-c,h-i),(w-i,h-i-c),(wb-i,-h+i),(-wb+i,-h+i))]
    r0,r1,r2=ring(z1,0),ring(z0+c,0),ring(z0,c)
    fs=[b.faces.new((p[k],p[(k+1)%6],q[(k+1)%6],q[k])) for p,q in ((r0,r1),(r1,r2)) for k in range(6)]
    return fs+[b.faces.new(r0),b.faces.new(r2)]

def rebuild_items(part):
    """(番号, 設定, 鏡映の符号)。右の部位は左の部位を鏡映して作るのでここには出ない"""
    for j,R_ in enumerate(S.get('rebuild',[])):
        if R_['part']!=part: continue
        for sx in ((1,-1) if R_.get('mirror') else (1,)): yield j,R_,sx

def build_rebuilt(b,part):
    for j,R_,sx in rebuild_items(part):
        if R_['type']=='plate': fs=plate(b,R_)
        else: fs=tube(b,[[sx*p[0],p[1],p[2]] for p in R_['path']],R_['radius'],R_['sides'])
        bmesh.ops.recalc_face_normals(b,faces=fs)
        for f in fs: f.material_index=2+j;f.smooth=R_['type']=='tube'

def add_rebuilt(ob,part):
    b=bmesh.new();b.from_mesh(ob.data);build_rebuilt(b,part)
    bmesh.ops.triangulate(b,faces=b.faces[:]);b.to_mesh(ob.data);b.free()

def rebuilt_info(part):
    b=bmesh.new();build_rebuilt(b,part);bmesh.ops.triangulate(b,faces=b.faces[:])
    n=len(b.faces);V_=np.array([v.co[:] for v in b.verts]).reshape(-1,3);b.free()
    return n,V_

def lowpoly(high,name,target,part):
    target-=rebuilt_info(part)[0]
    lo=high.copy();lo.data=high.data.copy();lo.name=name;sc.collection.objects.link(lo)
    select(lo,active=lo)
    for _ in range(3):
        n=ntris(lo)
        if n<=target: break
        m=lo.modifiers.new('d','DECIMATE');m.ratio=target*0.98/n;m.use_collapse_triangulate=True
        bpy.ops.object.modifier_apply(modifier=m.name)
    add_rebuilt(lo,part)
    cap_faces={}   # 単色で塗る面: 1=切り口の蓋、2以上=作り直した部品
    for p in lo.data.polygons:
        if p.material_index>=1: cap_faces.setdefault(p.material_index,[]).append(p.index)
    lo.data.materials.clear()
    while lo.data.uv_layers: lo.data.uv_layers.remove(lo.data.uv_layers[0])
    lo.data.uv_layers.new(name='UVMap')
    bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66),island_margin=0.004)
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(45))
    return lo,cap_faces

def paint_caps(lo,groups,imgs,size):
    """蓋と作り直した部品を単色にする(ベイクだと周りを拾ってざらつく)"""
    uv=lo.data.uv_layers[0].data
    arrs={}
    for k,img in imgs.items():
        v=np.empty(size*size*4,np.float32);img.pixels.foreach_get(v);arrs[k]=v.reshape(size,size,4)
    for mi,faces in groups.items():
        mask=np.zeros((size,size),bool)
        for i in faces:
            P=np.array([uv[l].uv[:] for l in lo.data.polygons[i].loop_indices])*size-0.5
            x0,y0=np.clip(np.floor(P.min(0)).astype(int)-2,0,size-1);x1,y1=np.clip(np.ceil(P.max(0)).astype(int)+3,0,size)
            X,Y=np.meshgrid(np.arange(x0,x1),np.arange(y0,y1))
            area=(P[1,0]-P[0,0])*(P[2,1]-P[0,1])-(P[1,1]-P[0,1])*(P[2,0]-P[0,0])
            if abs(area)<1e-9: continue
            inside=np.ones(X.shape,bool)
            for k in range(3):
                p0,p1=P[k],P[(k+1)%3];d=p1-p0;e=(d[0]*(Y-p0[1])-d[1]*(X-p0[0]))*np.sign(area)
                inside&=e>=-1.5*np.linalg.norm(d)   # 1.5px の余白
            mask[y0:y1,x0:x1]|=inside
        R_=None if mi==1 else S['rebuild'][mi-2]
        h=S['internal_frame']['color'] if R_ is None else R_['color']
        arrs['alb'][mask]=[int(h[i:i+2],16)/255 for i in (1,3,5)]+[1]
        arrs['nrm'][mask]=[0.5,0.5,1,1]
        if R_ is None: arrs['orm'][mask]=[0.6,0.7,0.3,1]
        else: arrs['orm'][mask,1]=R_['rough'];arrs['orm'][mask,2]=R_['metal']   # AOは焼いた値を残す
    for k,img in imgs.items(): img.pixels.foreach_set(arrs[k].ravel())

def bake(high,lo,size,cap_faces):
    m=bpy.data.materials.new(lo.name);m.use_nodes=True;t=m.node_tree;lo.data.materials.append(m)
    node=t.nodes.new('ShaderNodeTexImage');t.nodes.active=node
    for x in sc.objects: x.hide_render = x not in (high,lo)
    maps={}
    for key,typ,mode,samples,data in (('alb','EMIT','alb',4,False),('orm','EMIT','orm',4,True),('nrm','NORMAL','normal',4,True),('ao','AO','normal',B['ao_samples'],True)):
        img=bpy.data.images.new(f'{lo.name}_{key}',size,size,alpha=True)
        if data: img.colorspace_settings.name='Non-Color'
        node.image=img;set_mode(mode);sc.cycles.samples=samples
        if typ=='AO':   # AOはローポリ自身の形から
            select(lo,active=lo);high.hide_render=True
            bpy.ops.object.bake(type='AO',margin=B['margin'],use_selected_to_active=False)
        else:
            select(high,lo,active=lo)
            bpy.ops.object.bake(type=typ,margin=B['margin'],use_selected_to_active=True,
                cage_extrusion=B['cage_extrusion'],max_ray_distance=B['max_ray_distance'])
        maps[key]=img
    def arr(i): v=np.empty(size*size*4,np.float32);i.pixels.foreach_get(v);return v.reshape(-1,4)
    orm=arr(maps['orm']);orm[:,0]=arr(maps['ao'])[:,0];orm[:,3]=1
    maps['orm'].pixels.foreach_set(orm.ravel())
    n_=arr(maps['nrm']);bad=n_[:,2]*2-1<B['normal_min_z']   # 裏面に当たった焼き損じ(黒い欠けに見える)は平らに戻す
    n_[bad,:3]=(0.5,0.5,1.0);maps['nrm'].pixels.foreach_set(n_.ravel())
    print('NRM fixed',lo.name,round(float(bad.mean())*100,2),'%',flush=True)
    paint_caps(lo,cap_faces,{k:maps[k] for k in ('alb','orm','nrm')},size)
    for k in ('alb','orm','nrm'): maps[k].pack()
    # glTF用マテリアル
    t.nodes.clear()
    out=t.nodes.new('ShaderNodeOutputMaterial');p=t.nodes.new('ShaderNodeBsdfPrincipled');t.links.new(p.outputs[0],out.inputs[0])
    def tex(i): n=t.nodes.new('ShaderNodeTexImage');n.image=i;return n
    t.links.new(tex(maps['alb']).outputs[0],p.inputs['Base Color'])
    sep=t.nodes.new('ShaderNodeSeparateColor');t.links.new(tex(maps['orm']).outputs[0],sep.inputs[0])
    t.links.new(sep.outputs[1],p.inputs['Roughness']);t.links.new(sep.outputs[2],p.inputs['Metallic'])
    nm=t.nodes.new('ShaderNodeNormalMap');t.links.new(tex(maps['nrm']).outputs[0],nm.inputs['Color']);t.links.new(nm.outputs[0],p.inputs['Normal'])
    g=bpy.data.node_groups.get('glTF Material Output')
    if not g:
        g=bpy.data.node_groups.new('glTF Material Output','ShaderNodeTree')
        g.interface.new_socket('Occlusion',in_out='INPUT',socket_type='NodeSocketFloat')
    gn=t.nodes.new('ShaderNodeGroup');gn.node_tree=g;t.links.new(sep.outputs[0],gn.inputs['Occlusion'])
    for x in sc.objects: x.hide_render=False

def export(ob,joint,path,name):
    e=ob.copy();e.data=ob.data.copy();sc.collection.objects.link(e)
    e.data.transform(mathutils.Matrix.Translation(-bl(joint)))
    ob.name=ob.name+'_tmp';e.name=name;e.data.name=name
    select(e,active=e)
    bpy.ops.export_scene.gltf(filepath=path,use_selection=True,export_yup=True,export_format='GLB',
        export_image_format='WEBP',export_image_quality=92)
    bpy.data.objects.remove(e)

highs={}
for i,n in enumerate(names):
    if '_R_' in n: continue
    highs[n]=obj_from(n+'_src',i)
    print('PART',n,ntris(highs[n][0]),'open_edges',highs[n][1],flush=True)
o.hide_render=True;bpy.data.objects.remove(o)
report={}
for var in a.variants.split(','):
    zs=[];V=S['variants'][var];d=os.path.join(a.outdir,var);os.makedirs(d,exist_ok=True);rep={'parts':{},'errors':[]}
    for n,(high,open_edges) in highs.items():
        P=S['parts'][n];sym='_L_' not in n
        lo,cap_faces=lowpoly(high,f'{var}_{n}',P['max_tris']*V['tri_scale'],n)
        print('CAPS',n,{k:len(v) for k,v in cap_faces.items()},flush=True)
        bake(high,lo,V['texture'],cap_faces)
        todo=[(n,lo,P)]
        if not sym:
            rn=n.replace('_L_','_R_');r=lo.copy();r.data=lo.data.copy();sc.collection.objects.link(r);r.name=f'{var}_{rn}'
            r.data.transform(mathutils.Matrix.Scale(-1,4,(1,0,0)));r.data.flip_normals()
            todo.append((rn,r,S['parts'][rn]))
        for pn,ob,PP in todo:
            export(ob,S['joints'][PP['bone']],os.path.join(d,pn+'.glb'),pn)
            raw=open(os.path.join(d,pn+'.glb'),'rb').read();J_=json.loads(raw[20:20+int.from_bytes(raw[12:16],'little')])
            if [x.get('name') for x in J_['nodes']]!=[pn]: rep['errors'].append(f'{pn}: ノード名が違う')
            H_=highs[n][0];W=np.array([v.co[:] for v in H_.data.vertices]);U=np.array([v.co[:] for v in ob.data.vertices])
            if pn!=n: W=W*(-1,1,1)
            extra=rebuilt_info(n)[1]
            if len(extra): W=np.vstack([W,extra*((-1,1,1) if pn!=n else (1,1,1))])   # 作り直した部品も元の形に含める
            gap=float(max(np.abs(U.min(0)-W.min(0)).max(),np.abs(U.max(0)-W.max(0)).max()))
            if gap>S['check']['part_bbox_tol']: rep['errors'].append(f'{pn}: 外接箱が元の形から {gap*1000:.1f}mm ずれ')
            zs.extend((U[:,2].min(),U[:,2].max()))
            V3=np.array([v.co[:] for v in ob.data.vertices]);vol=0.0
            b=bmesh.new();b.from_mesh(ob.data);vol=b.calc_volume(signed=True)
            flip=sum(1 for e in b.edges if len(e.link_faces)==2 and not e.is_contiguous);b.free()
            if flip>S['check']['max_flipped_edges']: rep['errors'].append(f'{pn}: 面の向きが乱れた辺 {flip}本(ブラウザで黒くなる)')
            t=ntris(ob);size=(V3.max(0)-V3.min(0))[[0,2,1]]
            rep['parts'][pn]={'tris':t,'size_xyz':np.round(size,3).tolist(),'volume':round(vol,5),'open_edges_high':open_edges}
            if t>PP['max_tris']*V['tri_scale']: rep['errors'].append(f'{pn}: 三角形 {t} が上限超過')
            if vol<=0: rep['errors'].append(f'{pn}: 法線が内向きの可能性(体積 {vol:.5f})')
            print('DONE',var,pn,t,flush=True)
            bpy.data.objects.remove(ob)
    rep['height']=round(float(max(zs)-min(zs)),4)
    if abs(rep['height']-S['height'])>S['check']['height_tol']: rep['errors'].append(f"全高が {rep['height']}m")
    rep['total_tris']=sum(p['tris'] for p in rep['parts'].values())
    if rep['total_tris']>S['total_max_tris']*V['tri_scale']: rep['errors'].append('合計三角形が上限超過')
    for pn in S['parts']:
        if not os.path.exists(os.path.join(d,pn+'.glb')): rep['errors'].append('欠けている部位: '+pn)
    json.dump(rep,open(os.path.join(d,'report.json'),'w'),ensure_ascii=False,indent=1)
    for e in rep['errors']: print('ERROR',var,e)
    print('TOTAL',var,rep['total_tris'],'errors',len(rep['errors']))
