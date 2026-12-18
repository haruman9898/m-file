"""R14 ロボット(コピー)の grip_R/support_L に各銃の grip_R_point/support_L_point を合わせて置き、verify3 方式で貫通を測る。bpyenv/bin/python r14_fit.py -- <outdir>"""
import bpy, sys, json, math
from mathutils import Vector, Matrix
sys.path.insert(0, '/home/user/m-file/prototype/weapons/src')
from verify3 import verify3, union_tree, inside
from verify import eval_mesh
W = '/home/user/m-file/prototype/weapons'; OUT = sys.argv[sys.argv.index('--') + 1]
GUNS = [('MG', f'{W}/output/machine_gun_ref.glb'), ('assault', f'{W}/output/rifle_assault.glb'), ('sniper', f'{W}/output/rifle_sniper.glb')]
res = {}
for tag, path in GUNS:
  for var in ('A', 'B'):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=f'{W}/output/r14_copy/player_robot_copy.glb')
    robot = set(bpy.data.objects); gr = bpy.data.objects['grip_R']; sl = bpy.data.objects['support_L']
    bpy.ops.import_scene.gltf(filepath=path); new = [o for o in bpy.data.objects if o not in robot]
    root = [o for o in new if o.parent is None and o.type == 'EMPTY'][0]; gp = [o for o in new if o.name.startswith('grip_R_point')][0]; sp = [o for o in new if o.name.startswith('support_L_point')][0]
    bpy.context.view_layer.update()
    Fg = root.matrix_world.inverted() @ gp.matrix_world; Fr = gr.matrix_world.copy()
    if var == 'A':   # 向きも合わせる(Z=掌から外向き、Y=指先)
        Fr_n = Matrix.Translation(Fr.translation) @ Fr.to_3x3().normalized().to_4x4(); root.matrix_world = Fr_n @ Fg.inverted()
    else:            # 銃口を前(-Y)・上を+Zに向けたまま、掌点だけ grip_R に重ねる(ゲームでの使い方に近い)
        root.matrix_world = Matrix.Translation(Fr.translation - Fg.translation)
    bpy.context.view_layer.update()
    gun = [o for o in new if o.type == 'MESH']
    r = {'support_L_residual_mm': round((sp.matrix_world.translation - sl.matrix_world.translation).length * 1000, 1), 'grip_Z_dot': round(float((gp.matrix_world.to_3x3().col[2]).dot(gr.matrix_world.to_3x3().col[2])), 3)}
    dg = bpy.context.evaluated_depsgraph_get(); GV = []
    for o in gun: GV += eval_mesh(o, dg)[0]
    for rad in (0.03, 0.04, 0.06):
        v = verify3(gun, rad); r[str(rad)] = {'pen': dict(v['pen']), 'gun_in_body': v['gun_in_body']}
    r['gun_in_arm'] = {}
    for nm in ('hand_R', 'hand_L', 'forearm_R', 'forearm_L', 'upperarm_R', 'upperarm_L'):
        t = union_tree([bpy.data.objects[nm]], dg, 0.004); n, dm, idx = inside(GV, t, 0.04); r['gun_in_arm'][nm] = (n, dm)
    res[tag + '_' + var] = r; v = r['0.04']; print('R14', tag, var, {k: x for k, x in v['pen'].items() if x[0]}, v['gun_in_body'], 'gun_in_arm', {k: x for k, x in r['gun_in_arm'].items() if x[0]}, 'support residual mm', r['support_L_residual_mm'])
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 12; sc.cycles.device = 'CPU'; sc.render.resolution_x = 900; sc.render.resolution_y = 700; sc.view_settings.view_transform = 'Standard'
    sc.world = bpy.data.worlds.new('w'); sc.world.use_nodes = True; sc.world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.86, 0.86, 0.86, 1)
    ld = bpy.data.lights.new('k', 'SUN'); ld.energy = 3; lo = bpy.data.objects.new('k', ld); sc.collection.objects.link(lo); lo.rotation_euler = (math.radians(50), 0, math.radians(-40))
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.type = 'ORTHO'; cam.data.ortho_scale = 1.5
    C = Fr.translation + Vector((0, -0.25, 0.1)); cam.location = C + Vector((-3, 0, 0)); cam.rotation_euler = (math.radians(90), 0, math.radians(-90))
    sc.render.filepath = f'{OUT}/_r14_{tag}_{var}.png'; bpy.ops.render.render(write_still=True)
    if var == 'B':
        C2 = Fr.translation + Vector((0.2, -0.3, 0.1)); cam.data.ortho_scale = 1.3; cam.location = C2 + Vector((0, -3, 0)); cam.rotation_euler = (math.radians(90), 0, 0)
        sc.render.filepath = f'{OUT}/_r14f_{tag}_B.png'; bpy.ops.render.render(write_still=True)
json.dump(res, open(f'{W}/output/r14_fit_round6.json', 'w'), indent=1)
