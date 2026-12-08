"""アサルトライフルを構えた兵士（Blender bpy・手続き生成）。立ち姿の構え。+Z上、前方=-Y（glTFでは+Z向き）。
実行: bpyenv/bin/python -I soldier.py -- <outdir>   → soldier.glb と確認用PNG"""
import bpy, bmesh, math, sys, os
from mathutils import Vector, Matrix, Euler

OUT = sys.argv[sys.argv.index('--') + 1] if '--' in sys.argv else '/tmp/sout'
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

def mat(name, col, rough=0.8, metal=0.0, spec=0.3):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    return m
M = {'cloth': (mat('cloth', (0.16, 0.19, 0.145), 0.95), True), 'pants': (mat('pants', (0.12, 0.14, 0.11), 0.95), True),
     'vest': (mat('vest', (0.1, 0.1, 0.09), 0.9), False), 'helmet': (mat('helmet', (0.14, 0.17, 0.125), 0.6), True),
     'skin': (mat('skin', (0.5, 0.33, 0.26), 0.55), True), 'glove': (mat('glove', (0.04, 0.04, 0.04), 0.7), True),
     'boot': (mat('boot', (0.05, 0.045, 0.04), 0.7), True), 'gaiter': (mat('gaiter', (0.33, 0.34, 0.33), 0.95), True),
     'gun': (mat('gun', (0.025, 0.025, 0.028), 0.4, 0.8), False), 'gun2': (mat('gun2', (0.07, 0.07, 0.075), 0.5, 0.5), False),
     'glass': (mat('glass', (0.0, 0.0, 0.0), 0.05, 0.2), True), 'snow': (mat('snow', (0.92, 0.95, 1.0), 0.95), True),
     'strap': (mat('strap', (0.05, 0.05, 0.045), 0.9), False), 'pack': (mat('pack', (0.12, 0.13, 0.1), 0.95), False)}
BM = {k: bmesh.new() for k in M}

def limb(k, p0, p1, r0, r1, seg=12):
    p0, p1 = Vector(p0), Vector(p1); d = p1 - p0
    Mx = Matrix.Translation((p0 + p1) / 2) @ d.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    bmesh.ops.create_cone(BM[k], cap_ends=True, segments=seg, radius1=r0, radius2=r1, depth=d.length, matrix=Mx)
def ball(k, c, r, s=(1, 1, 1), seg=14):
    bmesh.ops.create_uvsphere(BM[k], u_segments=seg, v_segments=max(6, seg // 2), radius=r, matrix=Matrix.Translation(c) @ Matrix.Diagonal((*s, 1)))
def box(k, c, s, rot=(0, 0, 0)):
    bmesh.ops.create_cube(BM[k], size=1.0, matrix=Matrix.Translation(c) @ Euler(rot, 'XYZ').to_matrix().to_4x4() @ Matrix.Diagonal((*s, 1)))
def cyl(k, c, r, h, axis='Y', seg=12, r2=None):
    rot = {'Z': (0, 0, 0), 'X': (0, math.pi / 2, 0), 'Y': (math.pi / 2, 0, 0)}[axis]
    bmesh.ops.create_cone(BM[k], cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=h, matrix=Matrix.Translation(c) @ Euler(rot, 'XYZ').to_matrix().to_4x4())
def loft(k, rings, n=20, e=2.6, fx=1.14, fy=1.3):
    bm = BM[k]; rs = []
    for (z, cx, cy, rx, ry) in rings:
        rx *= fx; ry *= fy
        r = []
        for i in range(n):
            t = 2 * math.pi * i / n; c, s = math.cos(t), math.sin(t)
            r.append(bm.verts.new((cx + rx * math.copysign(abs(c) ** (2 / e), c), cy + ry * math.copysign(abs(s) ** (2 / e), s), z)))
        rs.append(r)
    for a, b in zip(rs, rs[1:]):
        for i in range(n): bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(rs[0][::-1]); bm.faces.new(rs[-1])

# ---------- 脚・ブーツ ----------
L_HIP, R_HIP = (0.10, -0.02, 0.93), (-0.10, 0.02, 0.93)
L_KNEE, R_KNEE = (0.13, -0.24, 0.52), (-0.12, 0.06, 0.50)
L_ANK, R_ANK = (0.13, -0.22, 0.10), (-0.13, 0.14, 0.10)
for hip, knee, ank, sx in ((L_HIP, L_KNEE, L_ANK, 1), (R_HIP, R_KNEE, R_ANK, -1)):
    limb('pants', hip, knee, 0.112, 0.082); limb('pants', knee, ank, 0.08, 0.06)
    ball('pants', hip, 0.112); ball('pants', knee, 0.082)
    ball('vest', (knee[0], knee[1] - 0.06, knee[2] + 0.0), 0.075, (1.0, 0.7, 1.3), 10)     # ニーパッド
    ball('pants', ank, 0.062)
    fy = ank[1] - 0.07
    box('boot', (ank[0], fy, 0.08), (0.115, 0.30, 0.16)); limb('boot', (ank[0], ank[1] + 0.02, 0.13), (ank[0], ank[1] + 0.03, 0.28), 0.075, 0.068)
    box('strap', (ank[0], fy - 0.005, 0.0125), (0.112, 0.31, 0.025)); box('boot', (ank[0], fy - 0.13, 0.06), (0.1, 0.07, 0.11))
# ---------- 胴体・装備 ----------
loft('pants', [(0.84, 0, 0, 0.165, 0.105), (0.97, 0, 0, 0.17, 0.11), (1.05, 0, 0, 0.165, 0.105)])
loft('cloth', [(1.02, 0, 0, 0.165, 0.105), (1.14, 0, 0, 0.16, 0.10), (1.26, 0, -0.005, 0.18, 0.115), (1.38, 0, -0.005, 0.2, 0.12), (1.47, 0, 0, 0.18, 0.105), (1.52, 0, 0, 0.07, 0.07)])
loft('vest', [(1.1, 0, -0.012, 0.178, 0.12), (1.26, 0, -0.012, 0.195, 0.13), (1.40, 0, -0.012, 0.212, 0.132), (1.455, 0, -0.01, 0.2, 0.12)], e=3.2)
for sx in (-1, 1):
    box('vest', (sx * 0.075, -0.155, 1.25), (0.075, 0.05, 0.12))                # マガジンポーチ
    box('gun2', (sx * 0.075, -0.162, 1.285), (0.06, 0.03, 0.04))                # 弾倉の頭
box('vest', (0.0, -0.15, 1.13), (0.20, 0.06, 0.09)); box('vest', (-0.13, -0.11, 1.12), (0.09, 0.09, 0.12))   # 腹ポーチ・小物
box('strap', (0, -0.145, 1.37), (0.2, 0.04, 0.08)); box('gun2', (0.0, -0.17, 1.37), (0.045, 0.02, 0.05))      # 胸のパネル・無線
box('vest', (0, 0.135, 1.30), (0.30, 0.04, 0.34))                                                           # 背面プレート
box('vest', (0, 0.1, 1.04), (0.34, 0.12, 0.05)); box('strap', (0, 0, 1.02), (0.36, 0.25, 0.04))           # ベルト
box('pack', (0, 0.20, 1.30), (0.26, 0.13, 0.34)); cyl('pack', (0, 0.22, 1.50), 0.065, 0.32, 'X', 10)       # バックパック・丸めた寝具
for sx in (-1, 1): box('strap', (sx * 0.1, 0.1, 1.47), (0.04, 0.2, 0.025))                                  # ショルダーストラップ
limb('skin', (0, 0, 1.50), (-0.01, -0.005, 1.60), 0.062, 0.056); limb('gaiter', (0, 0, 1.49), (-0.01, -0.01, 1.60), 0.09, 0.07)
# ---------- 頭・ヘルメット ----------
HC = (-0.035, -0.015, 1.69)
ball('skin', HC, 0.098, (0.92, 1.0, 1.12), 16)
limb('gaiter', (HC[0], HC[1] - 0.005, HC[2] - 0.075), (HC[0], HC[1] - 0.02, HC[2] - 0.01), 0.08, 0.095, 14)      # ネックゲイター(鼻の下まで)
bh = bmesh.new(); bmesh.ops.create_uvsphere(bh, u_segments=22, v_segments=12, radius=0.124)
bmesh.ops.delete(bh, geom=[v for v in bh.verts if v.co.z < -0.012], context='VERTS')
bmesh.ops.transform(bh, matrix=Matrix.Translation((HC[0], HC[1] + 0.012, HC[2] + 0.028)) @ Matrix.Diagonal((1.0, 1.12, 1.0, 1)), verts=bh.verts)
vm = {v: BM['helmet'].verts.new(v.co) for v in bh.verts}
for f in bh.faces:
    try: BM['helmet'].faces.new([vm[v] for v in f.verts])
    except ValueError: pass
bh.free()
box('helmet', (HC[0], HC[1] - 0.12, HC[2] + 0.07), (0.05, 0.04, 0.05)); box('gun2', (HC[0], HC[1] - 0.14, HC[2] + 0.07), (0.035, 0.03, 0.03))   # 暗視装置マウント
box('glass', (HC[0], HC[1] - 0.085, HC[2] + 0.01), (0.17, 0.045, 0.055))                                         # ゴーグル
box('strap', (HC[0], HC[1] - 0.075, HC[2] + 0.012), (0.19, 0.06, 0.065)); cyl('strap', (HC[0], HC[1] + 0.01, HC[2] + 0.012), 0.098, 0.04, 'Z', 14)
for sx in (-1, 1): box('gun2', (HC[0] + sx * 0.105, HC[1] + 0.02, HC[2] + 0.0), (0.03, 0.08, 0.08))              # ヘッドセット
ball('snow', (HC[0] + 0.01, HC[1], HC[2] + 0.136), 0.06, (1.1, 1.4, 0.35), 10)
# ---------- 腕 ----------
R_SH, L_SH = (-0.235, 0.0, 1.43), (0.235, 0.0, 1.43)
R_EL, L_EL = (-0.27, -0.01, 1.20), (0.19, -0.33, 1.22)
R_HAND, L_HAND = (-0.12, -0.13, 1.315), (-0.10, -0.50, 1.385)
for sh, el, hd in ((R_SH, R_EL, R_HAND), (L_SH, L_EL, L_HAND)):
    ball('cloth', sh, 0.09, seg=12); limb('cloth', sh, el, 0.085, 0.068); ball('cloth', el, 0.068); limb('cloth', el, hd, 0.066, 0.048)
    ball('vest', (el[0], el[1] * 0.98, el[2]), 0.064, (1, 1, 1), 8)                                                  # ひじパッド
    ball('glove', hd, 0.05, (1.0, 1.25, 0.85), 10)
ball('snow', (-0.215, 0.0, 1.50), 0.06, (1.3, 1.2, 0.4), 10); ball('snow', (0.215, 0.0, 1.50), 0.06, (1.3, 1.2, 0.4), 10)   # 肩に積もった雪
# ---------- ライフル（AR系）----------
RX = -0.10; RZ = 1.42
box('gun', (RX, 0.17, RZ - 0.01), (0.045, 0.24, 0.085)); box('strap', (RX, 0.295, RZ - 0.01), (0.05, 0.02, 0.095))     # ストック・バットパッド
box('gun', (RX, -0.05, RZ), (0.052, 0.27, 0.095)); box('gun2', (RX, -0.04, RZ + 0.055), (0.03, 0.30, 0.02))                  # レシーバー・上部レール
box('gun', (RX, -0.40, RZ - 0.005), (0.056, 0.34, 0.07)); box('gun2', (RX, -0.40, RZ + 0.042), (0.03, 0.34, 0.015))        # ハンドガード・レール
for i in range(6): box('gun2', (RX, -0.26 - i * 0.055, RZ - 0.044), (0.03, 0.012, 0.012))                                    # 下面レール刻み
cyl('gun', (RX, -0.74, RZ + 0.005), 0.0105, 0.34, 'Y', 8); cyl('gun2', (RX, -0.925, RZ + 0.005), 0.018, 0.07, 'Y', 8)       # バレル・フラッシュハイダー
box('gun', (RX, -0.10, RZ - 0.135), (0.036, 0.055, 0.17), (-0.2, 0, 0)); box('gun2', (RX, -0.11, RZ - 0.22), (0.04, 0.06, 0.012), (-0.2, 0, 0))   # マガジン
box('gun', (RX, 0.0, RZ - 0.12), (0.034, 0.05, 0.11), (0.35, 0, 0))                                                          # グリップ
box('gun2', (RX, -0.035, RZ - 0.07), (0.012, 0.05, 0.02))                                                                    # トリガーガード
box('gun', (RX, -0.06, RZ + 0.1), (0.045, 0.16, 0.05)); cyl('gun', (RX, -0.15, RZ + 0.105), 0.027, 0.04, 'Y', 12); cyl('glass', (RX, -0.172, RZ + 0.105), 0.022, 0.006, 'Y', 12)   # 光学照準器
cyl('gun', (RX, 0.015, RZ + 0.105), 0.027, 0.04, 'Y', 12); box('gun2', (RX + 0.03, -0.30, RZ - 0.01), (0.022, 0.07, 0.03))  # 接眼部・ライト
box('strap', (RX - 0.025, -0.02, RZ - 0.04), (0.012, 0.012, 0.3), (0, 0, 0))                                                 # スリング

# ---------- オブジェクト化 ----------
objs = []
for k, bm in BM.items():
    if not bm.verts: bm.free(); continue
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new('s_' + k); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = M[k][1]
    o = bpy.data.objects.new('soldier_' + k, me); o.data.materials.append(M[k][0]); sc.collection.objects.link(o); objs.append(o)
# 滑らか化：布・肌・ヘルメットは細分1回で角を丸める
for o in objs:
    if M[o.name[8:]][1]:
        md = o.modifiers.new('s', 'SUBSURF'); md.levels = 1; md.render_levels = 1

bpy.ops.object.select_all(action='DESELECT')
for o in objs: o.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, 'soldier.glb'), export_format='GLB', use_selection=True, export_apply=True, export_yup=True)
print('faces', sum(len(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.polygons) for o in objs))

if os.environ.get('NORENDER'): sys.exit(0)
# ---------- 確認用レンダー ----------
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 48; sc.cycles.use_denoising = True
sc.render.resolution_x = 900; sc.render.resolution_y = 900
sc.view_settings.view_transform = 'AgX'
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (0.55, 0.62, 0.72, 1); w.node_tree.nodes['Background'].inputs[1].default_value = 0.9
sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 3.5; so = bpy.data.objects.new('sun', sun); so.rotation_euler = (math.radians(55), 0, math.radians(-40)); sc.collection.objects.link(so)
rim = bpy.data.lights.new('rim', 'AREA'); rim.energy = 400; rim.size = 3; rim.color = (1.0, 0.7, 0.45); ro = bpy.data.objects.new('rim', rim); ro.location = (3, 3, 2.5)
ro.rotation_euler = (Vector((0, 0, 1.2)) - ro.location).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(ro)
gm = bpy.data.meshes.new('g'); bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=20); bm.to_mesh(gm); bm.free()
g = bpy.data.objects.new('g', gm); sc.collection.objects.link(g)
gmt = bpy.data.materials.new('gs'); gmt.use_nodes = True; gmt.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.85, 0.9, 0.97, 1); g.data.materials.append(gmt)
cam = bpy.data.cameras.new('c'); co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
def shot(name, az, el, dist, tz, fov=24):
    cam.angle = math.radians(fov); a, e = math.radians(az), math.radians(el)
    co.location = Vector((dist * math.cos(e) * math.sin(a), -dist * math.cos(e) * math.cos(a), tz + dist * math.sin(e)))
    co.rotation_euler = (Vector((0, 0, tz)) - co.location).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = os.path.join(OUT, name + '.png'); bpy.ops.render.render(write_still=True)
shot('soldier_a', 38, 8, 6.2, 1.0); shot('soldier_b', 90, 6, 6.2, 1.0); shot('soldier_c', 180 - 38, 10, 6.2, 1.0); shot('soldier_game', 20, 38, 22, 0.9, 14)
