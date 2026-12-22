"""左右対称の検査と鏡映面の推定: python symmetry.py -- --input raw.glb --spec rig_spec.json
この工程は +X 側を鏡映するので、非対称の機体はそのまま通せない。"""
import os,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
a=args('input','spec');S=json.load(open(a.spec,encoding='utf-8'))
bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=a.input)
o=[x for x in bpy.context.scene.objects if x.type=='MESH'][0]
P=np.array([(o.matrix_world@v.co)[:] for v in o.data.vertices]);k=S['height']/(P[:,2].max()-P[:,2].min())
tree=mathutils.kdtree.KDTree(len(P))
for i,p in enumerate(P): tree.insert(p,i)
tree.balance()
Q=P[::max(1,len(P)//3000)]
def err(x0): return np.array([tree.find((2*x0-p[0],p[1],p[2]))[2] for p in Q])*k
c=(P[:,0].min()+P[:,0].max())/2;span=0.03/k
for step in (span/10,span/100):
    c=min(np.arange(c-step*10,c+step*10.5,step),key=lambda x:np.median(err(x)));span=step
e=err(c)*1000
print(f'SYM mirror_plane_x={c:.5f} (spec {S["source"]["mirror_plane_x"]}) 左右差 中央値{np.median(e):.1f}mm 95%{np.percentile(e,95):.1f}mm')
if np.percentile(e,95)>30: print('WARN 左右非対称の可能性。鏡映すると片側の形が消えるので、ユーザーに確認する')
