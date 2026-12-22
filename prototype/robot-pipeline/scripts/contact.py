"""工程5用: 書き出したGLBを骨格へ組み直して撮る(組み上がり・分解・曲げ試験)
python contact.py -- --parts out/game --spec rig_spec.json --outdir check
"""
import os,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
a=args('parts','spec','outdir');S=json.load(open(a.spec,encoding='utf-8'));J=S['joints'];H=S['height']
bpy.ops.wm.read_factory_settings(use_empty=True);sc=bpy.context.scene
bones={}
for n,parent in S['bones'].items():
    e=bpy.data.objects.new('bone_'+n,None);sc.collection.objects.link(e);bones[n]=e
for n,parent in S['bones'].items():
    if parent: bones[n].parent=bones[parent];bones[n].location=bl(J[n])-bl(J[parent])
    else: bones[n].location=bl(J[n])
obs={}
for n,P in S['parts'].items():
    old=set(sc.objects);bpy.ops.import_scene.gltf(filepath=os.path.join(a.parts,n+'.glb'))
    for o in set(sc.objects)-old:
        if o.type=='MESH': o.parent=bones[P['bone']];o.matrix_parent_inverse=mathutils.Matrix();obs[n]=o
# 内部フレーム(関節の球と骨の円柱)
F=S['internal_frame'];m=bpy.data.materials.new('frame');m.use_nodes=True
b=m.node_tree.nodes['Principled BSDF'];b.inputs['Base Color'].default_value=(0.01,0.01,0.012,1);b.inputs['Roughness'].default_value=0.6
def add(o,bone,loc):
    o.data.materials.append(m);o.parent=bones[bone];o.location=loc
for n,parent in S['bones'].items():
    if n.startswith(('root','weapon','backpack')): continue
    bpy.ops.mesh.primitive_uv_sphere_add(radius=F['joint_radius']);add(bpy.context.object,n,(0,0,0))
    if parent in (None,'root') or n.startswith(('shoulder','hip')): continue
    d=bl(J[n])-bl(J[parent]);bpy.ops.mesh.primitive_cylinder_add(radius=F['bone_radius'],depth=d.length)
    o=bpy.context.object;o.rotation_euler=d.to_track_quat('Z','Y').to_euler();add(o,parent,d/2)
setup_render(800,1200,H)
mid=(0,0,H/2)
for name,az in (('front',0),('q34',-35),('side',90),('back',180),('q34b',145)): shot(f'{a.outdir}/asm_{name}.png',az,mid)
# 曲げ試験: 規格X軸まわり(Blender X)。負で前へ上がる
def pose(d):
    for n,deg in d.items(): bones[n].rotation_euler=(math.radians(deg),0,0)
pose({'shoulder_L':-75,'elbow_L':-40,'shoulder_R':30,'elbow_R':-90,'hip_L':-60,'knee_L':75,'ankle_L':-15,'neck':0,'head':20})
sc.camera.data.ortho_scale=H*1.25
for name,az in (('front',0),('q34',-40),('side',90)): shot(f'{a.outdir}/pose_{name}.png',az,mid)
