"""3丁を grip_R_point 原点で重ねた側面図(銃口を左、ストックを右、ロボットの右=-X側から)と、縦に並べた比較。bpyenv/bin/python overlay3.py -- <outdir>"""
import bpy, sys, math, json
from mathutils import Vector, Matrix
W = '/home/user/m-file/prototype/weapons'; OUT = sys.argv[sys.argv.index('--') + 1]
bpy.ops.wm.read_factory_settings(use_empty=True)
GUNS = [('MG', f'{W}/output/machine_gun_ref.glb', (0.55, 0.55, 0.58)), ('Assault', f'{W}/output/rifle_assault.glb', (0.25, 0.65, 0.30)), ('Sniper', f'{W}/output/rifle_sniper.glb', (0.90, 0.45, 0.10))]
info = {}
def import_gun(name, path, col):
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=path); new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        if o.type == 'EMPTY': o.name = f'{name}_{o.name}'
    meshes = [o for o in new if o.type == 'MESH']; gp = [o for o in new if o.name.endswith('align_ref_R')][0]; sp = [o for o in new if o.name.endswith('align_ref_L')][0]
    mat = bpy.data.materials.new('m_' + name); mat.use_nodes = True; mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (*col, 1.0); mat.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.7
    for o in meshes:
        o.data.materials.clear(); o.data.materials.append(mat)
    return new, meshes, gp, sp
sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 12; sc.cycles.device = 'CPU'
ld = bpy.data.lights.new('k', 'SUN'); ld.energy = 1.4; lo = bpy.data.objects.new('k', ld); sc.collection.objects.link(lo); lo.rotation_euler = (math.radians(50), 0, math.radians(-60))
sc.render.resolution_x = 1800; sc.render.resolution_y = 700; sc.view_settings.view_transform = 'Standard'
sc.world = bpy.data.worlds.new('w'); sc.world.use_nodes = True; sc.world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.95, 0.95, 0.95, 1); sc.world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.55
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.type = 'ORTHO'
rows = {}
for k, (name, path, col) in enumerate(GUNS):
    new, meshes, gp, sp = import_gun(name, path, col)
    root = [o for o in new if o.parent is None][0]
    bpy.context.view_layer.update(); off = -gp.matrix_world.translation; root.matrix_world = Matrix.Translation(off) @ root.matrix_world
    bpy.context.view_layer.update()
    info[name] = {'align_ref_R': [round(v, 3) for v in gp.matrix_world.translation], 'align_ref_L': [round(v, 3) for v in sp.matrix_world.translation], 'hand_spacing_m': round(abs(sp.matrix_world.translation.y - gp.matrix_world.translation.y), 3)}
    for em in ('muzzle', 'optic'):
        e = [o for o in new if o.name.endswith(em)]
        if e: info[name][em + '_rel_xyz_m'] = [round(v, 3) for v in e[0].matrix_world.translation]
    allp = [m.matrix_world @ v.co for m in meshes for v in m.data.vertices]
    info[name]['y_min_m'] = round(min(p.y for p in allp), 3); info[name]['y_max_m'] = round(max(p.y for p in allp), 3); info[name]['z_min_m'] = round(min(p.z for p in allp), 3); info[name]['z_max_m'] = round(max(p.z for p in allp), 3)
    rows[name] = (new, root)
    for o in new:
        o.hide_render = True
def shoot(names, path, dz=None, scale=1.6, cy=-0.20, cz=0.05):
    for n, (new, root) in rows.items():
        for o in new: o.hide_render = n not in names
        if dz: root.location.z += 0
    cam.data.ortho_scale = scale; cam.location = (-3.0, cy, cz); cam.rotation_euler = (math.radians(90), 0, math.radians(-90)); sc.render.filepath = path; bpy.ops.render.render(write_still=True)
# 重ね(全部を同じ原点)
shoot(['MG', 'Assault', 'Sniper'], f'{OUT}/overlay3_grip_origin.png')
# 個別(同じ視野・同じ原点)
for n in rows: shoot([n], f'{OUT}/overlay3_{n}.png')
# 掌点マーカー
json.dump(info, open(f'{W}/output/overlay3_info.json', 'w'), indent=1); print(json.dumps(info))
