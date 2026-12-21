"""Blenderでパーツを組み、GLB/blendを出力。実行: bpyenv/bin/python build_unit.py -- <mode r14|master> <outdir>"""
import sys, os, json, math
import numpy as np, bpy
from mathutils import Vector, Matrix
A = sys.argv[sys.argv.index('--') + 1:]; MODE = A[0]; OUT = os.path.abspath(A[1]); os.makedirs(OUT, exist_ok=True)
WORK = '/home/user/m-file/prototype/initial-unit/work'
Z = np.load(f'{WORK}/pieces_{MODE}.npz'); META = json.load(open(f'{WORK}/meta_{MODE}.json'))
bpy.ops.wm.read_factory_settings(use_empty=True)
MATS = {}
for i, (n, col, met, rough) in enumerate((('armor', (0.80, 0.80, 0.77), 0.0, 0.75), ('joint', (0.075, 0.078, 0.085), 0.55, 0.5), ('wire', (0.018, 0.018, 0.02), 0.0, 0.6), ('red_accent', (0.50, 0.035, 0.04), 0.0, 0.5))):
    m = bpy.data.materials.new(n); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Metallic'].default_value = met; b.inputs['Roughness'].default_value = rough
    m.diffuse_color = (*col, 1); MATS[i] = m
TEXMAT = {}
for g in META['atlas']:
    m = bpy.data.materials.new('tex_' + g); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    im = bpy.data.images.load(f'{WORK}/tex/{g}.png'); im.name = 'tex_' + g; im.pack()
    t = m.node_tree.nodes.new('ShaderNodeTexImage'); t.image = im; t.interpolation = 'Linear'; t.extension = 'EXTEND'
    m.node_tree.links.new(t.outputs['Color'], b.inputs['Base Color']); b.inputs['Metallic'].default_value = 0.0; b.inputs['Roughness'].default_value = 0.8
    TEXMAT[g] = m
P = {}
for k in Z.files:
    n, a = k.split('__'); P.setdefault(n, {})[a] = Z[k]
# ピボット(ワールド)
lp = META['leg_pivots_used']; pv = META['pivots']
PIV = dict(pelvis=pv['pelvis'], torso=pv['torso'], head=pv['head'],
           thigh_L=lp['hip'], shin_L=lp['knee'], foot_L=lp['ankle'],
           upperarm_L=pv['shoulder'], forearm_L=pv['elbow'], hand_L=pv['wrist'])
for k in ('thigh', 'shin', 'foot'): PIV[k + '_R'] = [-PIV[k + '_L'][0], PIV[k + '_L'][1], PIV[k + '_L'][2]]
for k in ('upperarm', 'forearm', 'hand'): PIV[k + '_R'] = [-PIV[k + '_L'][0], PIV[k + '_L'][1], PIV[k + '_L'][2]]
PIV['head'] = pv['head']; PIV['backpack'] = [0.0, 0.27, 1.62]
def mk(name):
    V = P[name]['V']; F = P[name]['F']; cls = P[name]['cls']; pivot = Vector(PIV[name])
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v - np.array(pivot)) for v in V], [], [tuple(int(i) for i in f) for f in F]); me.update()
    for i in range(4): me.materials.append(MATS[i])
    mi = cls.astype(int)
    if 'uv' in P[name]:
        g = META['pieces'][name]['atlas']; me.materials.append(TEXMAT[g]); mi = np.where(P[name]['texf'], 4, mi)
        uvl = me.uv_layers.new(name='UVMap'); uvl.data.foreach_set('uv', P[name]['uv'].astype(np.float32).reshape(-1))
    me.polygons.foreach_set('material_index', mi.tolist()); me.polygons.foreach_set('use_smooth', [False] * len(F))
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); ob.matrix_world = Matrix.Translation(pivot); return ob
OB = {n: mk(n) for n in P}
bpy.context.view_layer.update()
def par(ch, pa):
    c = OB[ch]; p = OB[pa]; c.parent = p; c.matrix_parent_inverse = p.matrix_world.inverted()
par('torso', 'pelvis'); par('head', 'torso'); par('backpack', 'torso')
for s in 'LR':
    par('upperarm_' + s, 'torso'); par('forearm_' + s, 'upperarm_' + s); par('hand_' + s, 'forearm_' + s)
    par('thigh_' + s, 'pelvis'); par('shin_' + s, 'thigh_' + s); par('foot_' + s, 'shin_' + s)
# 握りEmpty (R14のワールド回転をそのまま使用: Z=掌から出る向き, Y=指先方向)
ROT = {'grip_L': [[-0.0, 0.2117, -0.9773], [0.9529, -0.2963, -0.0642], [-0.3032, -0.9313, -0.2017]],
       'grip_R': [[-0.0, -0.2117, 0.9773], [-0.9529, -0.2963, -0.0642], [0.3032, -0.9313, -0.2017]],
       'support_L': [[0.2117, 0.0, -0.9773], [-0.2963, -0.9529, -0.0642], [-0.9313, 0.3032, -0.2017]]}
OFF = {'grip_L': (-0.0198, -0.0153, -0.048), 'grip_R': (0.0198, -0.0153, -0.048), 'support_L': (-0.0117, -0.0194, -0.0609)}
for nm, hand in (('grip_L', 'hand_L'), ('grip_R', 'hand_R'), ('support_L', 'hand_L')):
    e = bpy.data.objects.new(nm, None); e.empty_display_type = 'ARROWS'; e.empty_display_size = 0.05; bpy.context.scene.collection.objects.link(e)
    w = Vector(PIV[hand]) + Vector(OFF[nm]); R = Matrix(ROT[nm]); M = Matrix.Translation(w) @ R.to_4x4()
    e.parent = OB[hand]; e.matrix_parent_inverse = OB[hand].matrix_world.inverted(); e.matrix_world = M; OB[nm] = e
bpy.context.view_layer.update()
def export(path, names):
    for o in bpy.data.objects: o.select_set(False)
    for n in names: OB[n].select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True, export_apply=True, export_yup=True, export_animations=False, export_image_format='JPEG', export_jpeg_quality=88)
export(f'{OUT}/head.glb', ['head']); export(f'{OUT}/torso.glb', ['torso', 'backpack'])
export(f'{OUT}/arm_R.glb', ['upperarm_R', 'forearm_R', 'hand_R', 'grip_R'])
export(f'{OUT}/arm_L.glb', ['upperarm_L', 'forearm_L', 'hand_L', 'grip_L', 'support_L'])
export(f'{OUT}/legs.glb', ['pelvis', 'thigh_L', 'shin_L', 'foot_L', 'thigh_R', 'shin_R', 'foot_R'])
export(f'{OUT}/unit_assembled.glb', list(OB))
bpy.ops.wm.save_as_mainfile(filepath=f'{OUT}/unit_assembled.blend')
tab = {n: dict(origin=[round(float(x), 4) for x in o.matrix_world.translation], parent=o.parent.name if o.parent else None, tris=len(o.data.polygons) if o.type == 'MESH' else 0) for n, o in OB.items()}
json.dump(tab, open(f'{OUT}/nodes.json', 'w'), indent=1, ensure_ascii=False)
print('TOTAL tris', sum(t['tris'] for t in tab.values()), 'nodes', len(tab))
