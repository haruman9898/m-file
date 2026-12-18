import bpy,sys,json
from mathutils import Vector
from mathutils.bvhtree import BVHTree
tag=sys.argv[sys.argv.index('--')+1]
bpy.ops.wm.open_mainfile(filepath=f'output/hold_{tag}_final4.blend')
bpy.context.view_layer.update(); dg=bpy.context.evaluated_depsgraph_get()
def ev(o,dg=dg):
    e=o.evaluated_get(dg); me=e.to_mesh(); M=e.matrix_world; V=[M@v.co for v in me.vertices]; me.calc_loop_triangles(); F=[tuple(t.vertices) for t in me.loop_triangles]; e.to_mesh_clear(); return V,F
def tree(objs):
    V=[];F=[]
    for o in objs:
        v,f=ev(o); k=len(V); V+=v; F+=[tuple(i+k for i in t) for t in f]
    return BVHTree.FromPolygons(V,F),V,F
def union(objs,vox):
    t,V,F=tree(objs)
    me=bpy.data.meshes.new('u'); me.from_pydata([tuple(p) for p in V],[],F); me.update(); ob=bpy.data.objects.new('u',me); bpy.context.scene.collection.objects.link(ob)
    md=ob.modifiers.new('r','REMESH'); md.mode='VOXEL'; md.voxel_size=vox; md.adaptivity=0
    bpy.context.view_layer.update(); d2=bpy.context.evaluated_depsgraph_get(); v,f=ev(ob,d2)
    return BVHTree.FromPolygons(v,f)
def parity(p,t):
    votes=0
    for d in (Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1))):
        n=0;o=p+d*1e-5
        for _ in range(80):
            loc,nor,i,dist=t.ray_cast(o,d)
            if loc is None: break
            n+=1;o=loc+d*1e-5
        votes+=n%2
    return votes>=2
gun=[o for o in bpy.data.objects if o.type=='MESH' and o.parent and o.parent.name.startswith('rifle_')]
names=('hand_R','hand_L','forearm_R','forearm_L','upperarm_R','upperarm_L','torso','head','backpack')
body={n:ev(bpy.data.objects[n])[0] for n in names}
res={}
# legacy all-parts BVH, normal test, radii
lt,_,_=tree(gun)
for rad in (0.03,0.04,0.06):
    r={}
    for n,V in body.items():
        c=0;dm=0
        for p in V:
            loc,nor,i,dist=lt.find_nearest(p,rad)
            if loc is not None and (p-loc).dot(nor)<-0.0005: c+=1;dm=max(dm,dist)
        r[n]=[c,round(dm*1000,1)]
    res[f'legacy_r{rad}']=r
# my union at two voxel sizes, parity test (3-axis majority) and normal test
for vox in (0.002,0.004):
    ut=union(gun,vox); r={};rn={}
    for n,V in body.items():
        c=0;dm=0;cn=0;dn=0
        for p in V:
            loc,nor,i,dist=ut.find_nearest(p,0.04)
            if loc is None: continue
            if parity(p,ut): c+=1;dm=max(dm,dist)
            if (p-loc).dot(nor)<-0.0005: cn+=1;dn=max(dn,dist)
        r[n]=[c,round(dm*1000,1)];rn[n]=[cn,round(dn*1000,1)]
    res[f'union{vox}_parity']=r; res[f'union{vox}_normal']=rn
    if vox==0.002: ut2=ut
# fingers: signed distance with parity sign against union 2mm
FING=('Index','Middle','Ring','Pinky','Thumb'); fg={}
for side,ho in (('Right','hand_R'),('Left','hand_L')):
    o=bpy.data.objects[ho]; V,F=ev(o); gn={vg.index:vg.name for vg in o.vertex_groups}; fv={g:[] for g in FING}
    for v in o.data.vertices:
        tot={g:0.0 for g in FING}
        for ge in v.groups:
            nm=gn.get(ge.group,'')
            for g in FING:
                if nm.startswith('mixamorig:'+side+'Hand'+g): tot[g]+=ge.weight
        g=max(tot,key=tot.get)
        if tot[g]>0.5: fv[g].append(v.index)
    for g in FING:
        best=None
        for i in fv[g]:
            loc,nor,k,dist=ut2.find_nearest(V[i],0.05)
            if loc is None: continue
            sd=-dist if parity(V[i],ut2) else dist
            if best is None or sd<best: best=sd
        fg[side[0]+'_'+g]=None if best is None else round(best*1000,1)
res['fingers_parity']=fg
# gun in body (union of body, normal and parity)
bt=union([bpy.data.objects[n] for n in ('torso','head','upperarm_R','upperarm_L')],0.004)
GV=[]
for o in gun: GV+=ev(o)[0]
c=0;dm=0;cn=0;dn=0
for p in GV:
    loc,nor,i,dist=bt.find_nearest(p,0.04)
    if loc is None: continue
    if parity(p,bt): c+=1;dm=max(dm,dist)
    if (p-loc).dot(nor)<-0.0005: cn+=1;dn=max(dn,dist)
res['gun_in_body_parity']=[c,round(dm*1000,1)];res['gun_in_body_normal']=[cn,round(dn*1000,1)]
print('E',tag,json.dumps(res))
json.dump(res,open(f'output/review_pen4_{tag}.json','w'),indent=1)
