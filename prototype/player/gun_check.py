"""銃の「めり込み率」と「見えている割合」を測る。
実行: bpyenv/bin/python gun_check.py -- <stageC_aim.blend> <out_prefix>
 inside = 銃の頂点のうち、ロボット本体（ポーズ後）の内側にある割合（手のメッシュとの重なりは除外）
 visible = 視点ごとに、銃だけを描いたマスクのうち、ロボットと一緒に描いたときマゼンタで見える割合"""
import bpy, sys, math, json, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
A = sys.argv[sys.argv.index('--') + 1:]; bpy.ops.wm.open_mainfile(filepath=A[0]); PRE = A[1]; sc = bpy.context.scene
dg = bpy.context.evaluated_depsgraph_get()
gun = bpy.data.objects['machine_gun']; body = [o for o in bpy.data.objects if o.type == 'MESH' and o.name != 'machine_gun' and not o.name.startswith('hand_')]
def bvh(o):
    ev = o.evaluated_get(dg); me = ev.to_mesh(); me.transform(ev.matrix_world); t = BVHTree.FromPolygons([v.co[:] for v in me.vertices], [p.vertices[:] for p in me.polygons]); ev.to_mesh_clear(); return t
trees = [bvh(o) for o in body]
gv = gun.evaluated_get(dg); gm = gv.to_mesh(); pts = [gv.matrix_world @ v.co for v in gm.vertices]
ins = 0
for p in pts:
    for t in trees:
        loc, n, i, d = t.find_nearest(p, 0.5)
        if loc is not None and (p - loc).dot(n) < 0 and d < .35: ins += 1; break
res = {'inside_pct': round(100 * ins / len(pts), 1), 'gun_verts': len(pts)}

# ---- 追加ゲート: 手/胴コア vs 銃、サイト位置 ----
gt = bvh(gun)
def inside_gun(o):
    ev = o.evaluated_get(dg); me = ev.to_mesh(); pts = [ev.matrix_world @ v.co for v in me.vertices]; n = 0
    for p in pts:
        loc, nrm, i, d = gt.find_nearest(p, .05)
        if loc is not None and (p - loc).dot(nrm) < 0: n += 1
    ev.to_mesh_clear(); return round(100 * n / max(len(pts), 1), 1)
res['hand_in_gun_pct'] = {n: inside_gun(bpy.data.objects[n]) for n in ('hand_L', 'hand_R')}
res['core_in_gun_pct'] = {n: inside_gun(bpy.data.objects[n]) for n in ('torso', 'head', 'backpack', 'pelvis')}
hv = np.array([(bpy.data.objects['head'].evaluated_get(dg).matrix_world @ v.co)[:] for v in bpy.data.objects['head'].evaluated_get(dg).to_mesh().vertices]); hc = hv.mean(0)
gp_ = np.array([p[:] for p in pts]); near = gp_[np.abs(gp_[:, 1] - hc[1]) < .1]
res['sight_lateral_offset_m'] = round(float(near[:, 0].mean() - hc[0]), 3) if len(near) else None
res['head_center'] = [round(float(x), 3) for x in hc]
# 視認率
for m in bpy.data.materials:
    if m.use_nodes:
        for n in m.node_tree.nodes:
            if n.type == 'BSDF_PRINCIPLED': n.inputs['Metallic'].default_value = 0; n.inputs['Roughness'].default_value = .7
cam = bpy.data.cameras.new('c'); cam.type = 'ORTHO'; cam.ortho_scale = 2.4; co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
sc.render.engine = 'CYCLES'; sc.cycles.samples = 2; sc.cycles.use_denoising = False; sc.render.film_transparent = True; sc.render.resolution_x = 700; sc.render.resolution_y = 700; sc.view_settings.view_transform = 'Standard'
views = {'front': ((0, -6, 1.3), (90, 0, 0)), 'right': ((-6, 0, 1.3), (90, 0, -90)), 'left': ((6, 0, 1.3), (90, 0, 90)), 'top': ((0, 0, 8), (0, 0, 0))}
mg = bpy.data.materials.new('mag'); mg.use_nodes = True; nt = mg.node_tree; nt.nodes.clear(); e = nt.nodes.new('ShaderNodeEmission'); e.inputs[0].default_value = (1, 0, 1, 1); o_ = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(e.outputs[0], o_.inputs[0])
orig_mats = list(gun.data.materials)
def render(path):
    sc.render.filepath = path; bpy.ops.render.render(write_still=True)

for vn, (l, r) in views.items():
    co.location = l; co.rotation_euler = [math.radians(a) for a in r]
    # 1) 銃のみ（ロボット非表示）→ マスク
    for o in body: o.hide_render = True
    gun.data.materials.clear(); gun.data.materials.append(mg); render(f'{PRE}_mask_{vn}.png')
    # 2) 全体（銃=マゼンタ）
    for o in body: o.hide_render = False
    render(f'{PRE}_full_{vn}.png')
json.dump(res, open(PRE + '_inside.json', 'w')); print('CHECK', res)
