"""武器の軽量化と焼き込み(weapon.py と shoulder.py で共用)"""
import os,math
from common import *

def select(*obs,active):
    bpy.ops.object.select_all(action='DESELECT')
    for x in obs: x.select_set(True)
    bpy.context.view_layer.objects.active=active
def ntris(o): o.data.calc_loop_triangles();return len(o.data.loop_triangles)
def lowpoly_bake(hi,name,var,target,size,B,path,extra=()):
    """hi を target 三角形に間引き、テクスチャを焼き直して path に書き出す。extra は一緒に入れる子。戻り値は三角形数"""
    sc=bpy.context.scene
    lo=hi.copy();lo.data=hi.data.copy();sc.collection.objects.link(lo);lo.name=name+'_'+var;select(lo,active=lo)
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
    m=bpy.data.materials.new(name+'_'+var);m.use_nodes=True;t=m.node_tree;lo.data.materials.append(m)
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
    os.makedirs(os.path.dirname(path),exist_ok=True);lo.name=name;lo.data.name=name
    for c_ in extra: c_.parent=lo
    select(lo,*extra,active=lo)
    bpy.ops.export_scene.gltf(filepath=path,use_selection=True,export_yup=True,export_format='GLB',export_image_format='WEBP',export_image_quality=92)
    n=ntris(lo)+sum(ntris(c_) for c_ in extra);print('DONE',var,n)
    for c_ in extra: c_.parent=None
    bpy.data.objects.remove(lo)
    return n
