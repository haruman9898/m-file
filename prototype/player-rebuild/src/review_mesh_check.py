import bpy,bmesh,sys,json
from mathutils import Vector
bl=sys.argv[sys.argv.index('--')+1]
bpy.ops.wm.open_mainfile(filepath=bl)
out={}
tot=dict(faces=0,thin=0,neg_vol_objs=0,nonman=0,tiny=0)
for o in bpy.data.objects:
    if o.type=='MESH':
        bm=bmesh.new(); bm.from_mesh(o.data); bmesh.ops.triangulate(bm,faces=bm.faces[:])
        vol=0;thin=0;tiny=0
        for f in bm.faces:
            a,b,c=[v.co for v in f.verts]; vol+=a.dot(b.cross(c))/6
            e=sorted([(a-b).length,(b-c).length,(c-a).length]); ar=f.calc_area()
            if e[2]>1e-9 and ar>0 and (e[2]**2/(2*ar))>60: thin+=1
            if ar<1e-9: tiny+=1
        nm=sum(1 for e in bm.edges if not e.is_manifold)
        out[o.name]=dict(faces=len(bm.faces),vol=round(vol,5),thin=thin,tiny=tiny,nonman=nm)
        tot['faces']+=len(bm.faces); tot['thin']+=thin; tot['tiny']+=tiny; tot['nonman']+=nm; tot['neg_vol_objs']+= vol<0
        bm.free()
print('E',bl,tot)
for k,v in out.items(): print('E',k,v)
