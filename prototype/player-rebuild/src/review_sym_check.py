import bpy,sys
from mathutils import Vector
from mathutils.kdtree import KDTree
bpy.ops.wm.open_mainfile(filepath=sys.argv[sys.argv.index('--')+1])
def wv(o): M=o.matrix_world; return [M@v.co for v in o.data.vertices]
def kd(P):
    k=KDTree(len(P))
    for i,p in enumerate(P): k.insert(p,i)
    k.balance(); return k
for a,b in (('foot_L','foot_R'),('shin_L','shin_R'),('thigh_L','thigh_R'),('upperarm_L','upperarm_R'),('forearm_L','forearm_R'),('hand_L','hand_R')):
    A=wv(bpy.data.objects[a]);B=[Vector((-p.x,p.y,p.z)) for p in wv(bpy.data.objects[b])]
    kA=kd(A);kB=kd(B)
    d=[kA.find(p)[2] for p in B]+[kB.find(p)[2] for p in A]
    print('E',a,b,'verts',len(A),len(B),'max asym %.5f m, mean %.6f'%(max(d),sum(d)/len(d)))
