"""segment.py / process.py / contact.py の共通処理。座標: Blender(x,y,z) = 規格(x,-z,y)"""
import bpy,bmesh,sys,json,argparse,collections,math,mathutils
import numpy as np

def args(*names,**opt):
    ap=argparse.ArgumentParser()
    for n in names: ap.add_argument('--'+n,required=True)
    for n,d in opt.items(): ap.add_argument('--'+n,default=d)
    return ap.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:])

def bl(p): return mathutils.Vector((p[0],-p[2],p[1]))

def load_source(path,S):
    bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=path)
    o=[x for x in bpy.context.scene.objects if x.type=='MESH'][0]
    bm=bmesh.new();bm.from_mesh(o.data);bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=1e-5)
    P=np.array([v.co[:] for v in bm.verts]);lo,hi=P.min(0),P.max(0)
    k=S['height']/(hi[2]-lo[2]);x0=S['source']['mirror_plane_x'];cy=(lo[1]+hi[1])/2
    for v in bm.verts:
        c=v.co;v.co=((c.x-x0)*k,(c.y-cy)*k,(c.z-lo[2])*k)
    o.matrix_world=mathutils.Matrix()
    return o,bm

def symmetrize(bm):
    """+X側を残して鏡映する"""
    g=list(bm.verts)+list(bm.edges)+list(bm.faces)
    bmesh.ops.bisect_plane(bm,geom=g,plane_co=(0,0,0),plane_no=(1,0,0),clear_inner=True,dist=1e-6)
    d=bmesh.ops.duplicate(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces))
    vs=[x for x in d['geom'] if isinstance(x,bmesh.types.BMVert)]
    fs=[x for x in d['geom'] if isinstance(x,bmesh.types.BMFace)]
    for v in vs: v.co.x=-v.co.x
    bmesh.ops.reverse_faces(bm,faces=fs)
    seam=[v for v in bm.verts if abs(v.co.x)<2e-5]
    bmesh.ops.remove_doubles(bm,verts=seam,dist=3e-5)

def _cut(bm,axis,val,near=None):
    no=[0,0,0];co=[0,0,0];no[axis]=1;co[axis]=val
    fs=[f for f in bm.faces if near is None or near(f.calc_center_median())]
    g=set(fs)
    for f in fs: g.update(f.edges);g.update(f.verts)
    bmesh.ops.bisect_plane(bm,geom=list(g),plane_co=co,plane_no=no,dist=1e-6)

def precut(bm,S):
    """区切りの位置で面を割り、切り口をまっすぐにする"""
    C_={'zy_max_x':0.25,'xy_max_x':0.5,'zy_band':[0.05,0.3],'near':0.04,**S.get('cut',{})}
    done=set()
    for r in S['regions']:
        if r.get('nocut'): continue
        for key,axis,sg in (('ax',0,(1,-1)),('y',2,(1,)),('z',1,(-1,))):
            for v in r.get(key,()):
                if 0<abs(v)<5:
                    for s in sg:
                        if (axis,s*v) not in done: done.add((axis,s*v));_cut(bm,axis,s*v)
        for key in ('poly_xy','poly_zy'):
            P=r.get(key)
            if not P: continue
            for i in range(len(P)):
                (u0,v0),(u1,v1)=P[i],P[(i+1)%len(P)]
                if max(abs(u0),abs(u1))>C_['zy_max_x'] and key=='poly_zy' or max(u0,u1)>C_['xy_max_x']: continue
                for side in (1,-1):
                    if key=='poly_xy': a,b,ai=(side*u0,0,v0),(side*u1,0,v1),1
                    else: a,b,ai=(0,-u0,v0),(0,-u1,v1),0
                    a=mathutils.Vector(a);b=mathutils.Vector(b);d=b-a
                    nrm=d.cross(mathutils.Vector((0,1,0) if key=='poly_xy' else (1,0,0))).normalized()
                    def near(c,a=a,d=d,ai=ai,side=side,key=key,r=r):
                        q=c-a;q[ai]=0;t=q.dot(d)/d.dot(d)
                        if 'z' in r and not r['z'][0]-0.01<=-c.y<r['z'][1]+0.01: return False
                        return -0.05<t<1.05 and (q-d*t).length<C_['near'] and (c.x*side>0 if key=='poly_xy' else C_['zy_band'][0]<c.x*side<C_['zy_band'][1])
                    fs=[f for f in bm.faces if near(f.calc_center_median())]
                    g=set(fs)
                    for f in fs: g.update(f.edges);g.update(f.verts)
                    bmesh.ops.bisect_plane(bm,geom=list(g),plane_co=a,plane_no=nrm,dist=1e-6)

def _inpoly(u,v,P):
    ins=np.zeros(len(u),bool)
    for i in range(len(P)):
        (u0,v0),(u1,v1)=P[i],P[(i+1)%len(P)]
        if v0==v1: continue
        c=((v0>v)!=(v1>v))&(u<(u1-u0)*(v-v0)/(v1-v0)+u0);ins^=c
    return ins

def classify(bm,S):
    bm.normal_update();bm.faces.ensure_lookup_table();bm.faces.index_update()
    C=np.array([f.calc_center_median()[:] for f in bm.faces]);x,y,z=C[:,0],C[:,2],-C[:,1]
    names=list(S['parts']);lab=np.full(len(C),-1)
    for r in S['regions']:
        for s,side in (('L',x>=0),('R',x<0)):
            m=(lab<0)&side
            for key,val in (('ax',np.abs(x)),('y',y),('z',z)):
                if key in r: m&=(val>=r[key][0])&(val<r[key][1])
            if 'poly_xy' in r: m&=_inpoly(np.abs(x),y,r['poly_xy'])
            if 'poly_zy' in r: m&=_inpoly(z,y,r['poly_zy'])
            lab[m]=names.index(r['part'].format(s=s))
    lab[lab<0]=names.index(S['default_part'])
    for _ in range(3):   # 小さな飛び地は隣の部位へ
        seen=np.zeros(len(C),bool);isl=collections.defaultdict(list)
        for f in bm.faces:
            if seen[f.index]: continue
            l=lab[f.index];st=[f];seen[f.index]=True;g=[];nb=collections.Counter()
            while st:
                q=st.pop();g.append(q.index)
                for e in q.edges:
                    for h in e.link_faces:
                        if lab[h.index]!=l: nb[lab[h.index]]+=1
                        elif not seen[h.index]: seen[h.index]=True;st.append(h)
            isl[l].append((g,nb))
        for l,L in isl.items():
            L.sort(key=lambda t:-len(t[0]))
            for g,nb in L[1:]:
                if len(g)<S.get('cleanup',{}).get('island_faces',1500) and nb: lab[g]=nb.most_common(1)[0][0]
    return names,lab

def setup_render(w_,h_,height,samples=16):
    sc=bpy.context.scene;sc.render.engine='CYCLES';sc.cycles.samples=samples;sc.cycles.use_denoising=True
    sc.render.resolution_x=w_;sc.render.resolution_y=h_
    w=bpy.data.worlds.new('w');sc.world=w;w.use_nodes=True;bg=w.node_tree.nodes['Background']
    bg.inputs[0].default_value=(0.22,0.22,0.22,1);bg.inputs[1].default_value=1.6;sc.view_settings.view_transform='Standard'
    for rx,rz in ((50,30),(60,200)):
        l=bpy.data.lights.new('s','SUN');l.energy=2;o=bpy.data.objects.new('s',l);sc.collection.objects.link(o);o.rotation_euler=(math.radians(rx),0,math.radians(rz))
    cam=bpy.data.cameras.new('c');cam.type='ORTHO';cam.ortho_scale=height*1.08;co=bpy.data.objects.new('c',cam);sc.collection.objects.link(co);sc.camera=co

def shot(path,az,target):
    sc=bpy.context.scene;co=sc.camera
    d=mathutils.Vector((math.sin(math.radians(az)),-math.cos(math.radians(az)),0))
    co.location=mathutils.Vector(target)+d*5;co.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler()
    sc.render.filepath=path;bpy.ops.render.render(write_still=True)
