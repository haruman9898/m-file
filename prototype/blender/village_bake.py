"""雪の村の一区画を夜のライティングで焼く（完成画像＋ワールド座標/法線グリッド）。
Three.js 側は「奥行き付きの画」として表示し、動くものだけをリアルタイムで重ねる。
実行: bpyenv/bin/python -I village_bake.py -- <outdir>"""
import sys, os, math, json, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh
from mathutils import Vector, Matrix
import village as V

OUT = V.OUT; sc = V.sc
GW, GH = 480, 270                       # 奥行きグリッド解像度
RW, RH = 1920, 1080
FOV = 32.0
CAM3 = (-24, 22, 52); TGT3 = (-2, 1, 22)  # main.js の ?view=village と同じ（three座標）
b2 = lambda x, y, z: (x, -z, y)           # three → blender
t2 = lambda v: (v[0], v[2], -v[1])        # blender → three

# ---- 建物配置（main.js と同じ） ----
PLACE = [('house', V.build_house, -16, 21, math.pi, 1), ('house', V.build_house, 2, 27, math.pi + 0.2, 0.9),
         ('barn', V.build_barn, 24, 35, math.pi - 0.15, 1), ('tower', V.build_tower, -30, -6, 0.4, 1),
         ('well', V.build_props, -4, 17, 0, 1), ('fence', V.build_fence, -30, 24, 0, 1), ('fence', V.build_fence, 33, 14, 0.25, 1)]
for name, fn, x, z, ry, s in PLACE:
    objs = fn()
    e = bpy.data.objects.new('e_' + name, None); sc.collection.objects.link(e)
    e.location = b2(x, 0, z); e.rotation_euler = (0, 0, ry); e.scale = (s, s, s)
    bpy.context.view_layer.update()
    for o in objs: o.parent = e

# ---- 地面：雪面＋道 ----
ROAD = [[-62, 18], [-40, 14], [-22, 8], [-8, 11], [6, 20], [24, 24], [48, 20], [62, 14]]
def cr(pts, n=80):
    out = []
    for k in range(n + 1):
        t = k / n * (len(pts) - 1); i = min(int(t), len(pts) - 2); f = t - i
        p0, p1, p2, p3 = pts[max(i - 1, 0)], pts[i], pts[i + 1], pts[min(i + 2, len(pts) - 1)]
        out.append([0.5 * ((2 * b) + (-a + c) * f + (2 * a - 5 * b + 4 * c - e) * f * f + (-a + 3 * b - 3 * c + e) * f ** 3) for a, b, c, e in zip(p0, p1, p2, p3)])
    return out
gm = bpy.data.meshes.new('ground'); bm = bmesh.new()
bmesh.ops.create_grid(bm, x_segments=120, y_segments=120, size=70)
for v in bm.verts:
    v.co.z = V.noise.noise(V.Vector((v.co.x * 0.05, v.co.y * 0.05, 1.7))) * 0.5 + V.noise.noise(V.Vector((v.co.x * 0.4, v.co.y * 0.4, 5))) * 0.06
bm.to_mesh(gm); bm.free()
for p in gm.polygons: p.use_smooth = True
g = bpy.data.objects.new('ground', gm); sc.collection.objects.link(g)
snow = bpy.data.materials.new('gsnow'); snow.use_nodes = True; b = snow.node_tree.nodes['Principled BSDF']
b.inputs['Base Color'].default_value = (0.82, 0.88, 0.97, 1); b.inputs['Roughness'].default_value = 0.9
nz = snow.node_tree.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 35; nz.inputs['Detail'].default_value = 6
bp = snow.node_tree.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.35
snow.node_tree.links.new(nz.outputs['Fac'], bp.inputs['Height']); snow.node_tree.links.new(bp.outputs['Normal'], b.inputs['Normal'])
g.data.materials.append(snow)
# 道（泥の帯）
rm = bpy.data.meshes.new('road'); bm = bmesh.new(); pts = cr(ROAD)
L, R_ = [], []
for i, (x, z) in enumerate(pts):
    nx, nz_ = pts[min(i + 1, len(pts) - 1)]; px, pz = pts[max(i - 1, 0)]
    tx, tz = nx - px, nz_ - pz; l = math.hypot(tx, tz) or 1; tx /= l; tz /= l
    for sgn, arr in ((-1, L), (1, R_)):
        bx, by, bz = b2(x - tz * 2.0 * sgn, 0, z + tx * 2.0 * sgn)
        arr.append(bm.verts.new((bx, by, V.noise.noise(V.Vector((bx * 0.05, by * 0.05, 1.7))) * 0.5 + 0.04)))
for i in range(len(L) - 1): bm.faces.new((L[i], L[i + 1], R_[i + 1], R_[i]))
bm.to_mesh(rm); bm.free()
ro = bpy.data.objects.new('road', rm); sc.collection.objects.link(ro)
mud = bpy.data.materials.new('mud'); mud.use_nodes = True; mb = mud.node_tree.nodes['Principled BSDF']
mb.inputs['Base Color'].default_value = (0.1, 0.085, 0.075, 1); mb.inputs['Roughness'].default_value = 0.8; ro.data.materials.append(mud)

# ---- 夜のライティング ----
V.MATS['glow'].node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = 40.0
world = bpy.data.worlds.new('night'); sc.world = world; world.use_nodes = True
bg = world.node_tree.nodes['Background']; bg.inputs[0].default_value = (0.008, 0.02, 0.05, 1); bg.inputs[1].default_value = 1.0
sun = bpy.data.lights.new('moon', 'SUN'); sun.energy = 0.28; sun.color = (0.45, 0.62, 1.0); sun.angle = 0.03
so = bpy.data.objects.new('moon', sun); sc.collection.objects.link(so)
so.rotation_euler = (Vector(b2(0, 0, 0)) - Vector(b2(-30, 14, -18))).to_track_quat('-Z', 'Y').to_euler()
for (x, y, z, k) in [(-16, 3, 19.2, 1), (-11.8, 3, 19.2, 1), (2.3, 2.9, 25.4, 0.9), (5, 2.9, 25.6, 0.9)]:
    pl = bpy.data.lights.new('w', 'POINT'); pl.energy = 900 * k; pl.color = (1.0, 0.55, 0.22); pl.shadow_soft_size = 0.3
    po = bpy.data.objects.new('w', pl); po.location = b2(x, y, z); sc.collection.objects.link(po)

# ---- カメラ（three の PerspectiveCamera と一致） ----
cam = bpy.data.cameras.new('cam'); cam.sensor_fit = 'VERTICAL'; cam.sensor_height = 24
cam.lens = 12 / math.tan(math.radians(FOV / 2)); cam.clip_start = 0.5; cam.clip_end = 500
co = bpy.data.objects.new('cam', cam); sc.collection.objects.link(co); sc.camera = co
co.location = b2(*CAM3)
co.rotation_euler = (Vector(b2(*TGT3)) - co.location).to_track_quat('-Z', 'Y').to_euler()
bpy.context.view_layer.update()

# ---- 奥行きグリッド（レイキャスト）----
dg = bpy.context.evaluated_depsgraph_get()
org = co.matrix_world.translation.copy(); Mw = co.matrix_world.to_3x3()
ty = math.tan(math.radians(FOV / 2)); aspect = RW / RH
pos = []; nor = []
for j in range(GH):
    for i in range(GW):
        u = ((i + 0.5) / GW * 2 - 1) * ty * aspect; v = (1 - (j + 0.5) / GH * 2) * ty
        d = (Mw @ Vector((u, v, -1))).normalized()
        ok, loc, n, idx, obj, mw = sc.ray_cast(dg, org, d)
        if ok: pos.extend(t2(loc)); nor.extend(t2(n))
        else: pos.extend(t2(org + d * 400)); nor.extend((0, 1, 0))
od = os.path.join(OUT, 'baked'); os.makedirs(od, exist_ok=True)
with open(os.path.join(od, 'grid.bin'), 'wb') as f: f.write(struct.pack('%df' % len(pos), *pos)); f.write(struct.pack('%df' % len(nor), *nor))
json.dump({'w': GW, 'h': GH, 'fov': FOV, 'cam': CAM3, 'target': TGT3}, open(os.path.join(od, 'meta.json'), 'w'))
print('grid done', len(pos) // 3)

# ---- 完成画像 ----
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = int(os.environ.get('SAMPLES', '128')); sc.cycles.use_denoising = True
sc.render.resolution_x = RW; sc.render.resolution_y = RH
sc.view_settings.view_transform = 'Standard'; sc.view_settings.exposure = 0.2
sc.render.filepath = os.path.join(od, 'beauty.png'); bpy.ops.render.render(write_still=True)
