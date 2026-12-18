import bpy,sys,json
from mathutils import Vector
from mathutils.bvhtree import BVHTree
tag=sys.argv[sys.argv.index('--')+1]; RAD=float(sys.argv[sys.argv.index('--')+2])
bpy.ops.wm.open_mainfile(filepath=f'output/hold_{tag}_final.blend')
bpy.context.scene.frame_set(bpy.context.scene.frame_current); bpy.context.view_layer.update(); dg=bpy.context.evaluated_depsgraph_get()
def ev(o):
    e=o.evaluated_get(dg); me=e.to_mesh(); M=e.matrix_world; V=[M@v.co for v in me.vertices]; me.calc_loop_triangles(); F=[tuple(t.vertices) for t in me.loop_triangles]; e.to_mesh_clear(); return V,F
def tree(objs):
    V=[];F=[]
    for o in objs:
        v,f=ev(o); k=len(V); V+=v; F+=[tuple(i+k for i in t) for t in f]
    return BVHTree.FromPolygons(V,F),V
gun=[o for o in bpy.data.objects if o.type=='MESH' and o.parent and o.parent.name.startswith('rifle_')]
gt,gv=tree(gun)
def parity(p,t):
    votes=0
    for d in (Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1))):
        n=0;o=p+d*1e-5
        for _ in range(60):
            loc,nor,i,dist=t.ray_cast(o,d)
            if loc is None: break
            n+=1;o=loc+d*1e-5
        votes+= n%2
    return votes>=2
res={}
def stats(V,t):
    a=b=0;da=db=0.0
    for p in V:
        loc,nor,i,dist=t.find_nearest(p,RAD)
        if loc is not None and (p-loc).dot(nor)<-0.0005: a+=1;da=max(da,dist)
        if loc is not None and dist<RAD and parity(p,t): b+=1;db=max(db,dist)
    return [a,round(da*1000,1),b,round(db*1000,1)]
for n in ('hand_R','hand_L','forearm_R','forearm_L','upperarm_R','upperarm_L','torso','head','backpack'):
    V,F=ev(bpy.data.objects[n]); res[n]=stats(V,gt)
bt,bvv=tree([bpy.data.objects[n] for n in ('torso','head','upperarm_R','upperarm_L')])
res['gun_in_body']=stats(gv,bt)
# gun dims (m, game scale) and empties
import mathutils
mn=[min(p[i] for p in gv) for i in range(3)];mx=[max(p[i] for p in gv) for i in range(3)]
root=[o for o in bpy.data.objects if o.name.startswith('rifle_') and o.type=='EMPTY'][0]
inv=root.matrix_world.inverted(); L=[inv@p for p in gv]
res['gun_local_bbox_mm']=[[round(min(p[i] for p in L)*1000) for i in range(3)],[round(max(p[i] for p in L)*1000) for i in range(3)]]
res['empties']={o.name:[round(c,3) for c in (inv@o.matrix_world.translation)] for o in bpy.data.objects if o.type=='EMPTY' and o.parent==root}
res['gun_parts']=[(o.name,len(o.data.polygons)) for o in gun]
print('E',tag,json.dumps(res))
json.dump(res,open(f'output/review_pen3_{tag}.json','w'),indent=1)
