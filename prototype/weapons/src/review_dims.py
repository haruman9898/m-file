import bpy,sys,json
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath=sys.argv[sys.argv.index('--')+1])
S=1/1.1
tot=[Vector((1e9,)*3),Vector((-1e9,)*3)]
for o in sorted(bpy.data.objects,key=lambda o:o.name):
    if o.type=='MESH':
        P=[o.matrix_world@v.co for v in o.data.vertices]
        mn=Vector((min(p[i] for p in P) for i in range(3)));mx=Vector((max(p[i] for p in P) for i in range(3)))
        for i in range(3): tot[0][i]=min(tot[0][i],mn[i]);tot[1][i]=max(tot[1][i],mx[i])
        mats=sorted({m.name for m in o.data.materials if m})
        print('E %-18s x[%.0f,%.0f] y[%.0f,%.0f] z[%.0f,%.0f] mm(real) faces %d mats %s'%(o.name,mn.x*S*1e3,mx.x*S*1e3,mn.y*S*1e3,mx.y*S*1e3,mn.z*S*1e3,mx.z*S*1e3,len(o.data.polygons),mats))
    else:
        print('E empty',o.name,[round(c,4) for c in o.matrix_world.translation],o.type)
print('E TOTAL len %.0f h %.0f w %.0f mm(real)'%((tot[1].y-tot[0].y)*S*1e3,(tot[1].z-tot[0].z)*S*1e3,(tot[1].x-tot[0].x)*S*1e3))
for m in bpy.data.materials:
    n=m.node_tree.nodes.get('Principled BSDF') if m.use_nodes else None
    if n: print('E mat',m.name,[round(c,2) for c in n.inputs['Base Color'].default_value[:3]],'metal',round(n.inputs['Metallic'].default_value,2),'rough',round(n.inputs['Roughness'].default_value,2),'trans',round(n.inputs['Transmission Weight'].default_value,2))
