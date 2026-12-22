"""工程5用: 書き出したGLBを骨格へ組み直して撮る(組み上がり・分解・曲げ試験)
python contact.py -- --parts out/game --spec rig_spec.json --outdir check
"""
import os,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
a=args('parts','spec','outdir',frame='1',only='all');S=json.load(open(a.spec,encoding='utf-8'));J=S['joints'];H=S['height']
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
    if a.frame=='0' or n.startswith(('root','weapon','backpack')): continue
    bpy.ops.mesh.primitive_uv_sphere_add(radius=F.get('joint_radii',{}).get(n.split('_')[0],F['joint_radius']));add(bpy.context.object,n,(0,0,0))
    if parent in (None,'root') or n.startswith(('shoulder','hip')): continue
    d=bl(J[n])-bl(J[parent]);bpy.ops.mesh.primitive_cylinder_add(radius=F['bone_radius'],depth=d.length)
    o=bpy.context.object;o.rotation_euler=d.to_track_quat('Z','Y').to_euler();add(o,parent,d/2)
mid=(0,0,H/2)
setup_render(800,1200,H)
cam=sc.camera.data
if a.only in ('all','asm'):
    for name,az in (('front',0),('q34',-35),('side',90),('back',180),('q34b',145)): shot(f'{a.outdir}/asm_{name}.png',az,mid)
if a.only in ('all','close'):
    sc.render.resolution_x=sc.render.resolution_y=600
    for name,c,az,h in S['closeups']:
        cam.ortho_scale=h;shot(f'{a.outdir}/close_{name}.png',az,bl(c))
    sc.render.resolution_x=800;sc.render.resolution_y=1200
if a.only in ('all','pose','posec'):
    cam.ortho_scale=H*1.25
    for pname,P in S['poses'].items():
        for b in bones.values(): b.rotation_euler=(0,0,0)
        for n,(rx,ry,rz) in P.items():   # 規格の(X,Y,Z) -> Blender(X,-Z,Y)
            bones[n].rotation_euler=(math.radians(rx),math.radians(-rz),math.radians(ry))
        if a.only!='posec':
            cam.ortho_scale=H*1.25
            for name,az in (('front',0),('q34',-40),('side',90)): shot(f'{a.outdir}/{pname}_{name}.png',az,mid)
        sc.render.resolution_x=sc.render.resolution_y=600
        for name,c,az,h in S.get('pose_closeups',{}).get(pname,[]):
            cam.ortho_scale=h;shot(f'{a.outdir}/{pname}_{name}.png',az,bl(c))
        sc.render.resolution_x=800;sc.render.resolution_y=1200
