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

def limb(k, p0, p1, r0, r1, seg=20):
    p0, p1 = Vector(p0), Vector(p1); d = p1 - p0
    Mx = Matrix.Translation((p0 + p1) / 2) @ d.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    bmesh.ops.create_cone(BM[k], cap_ends=True, segments=seg, radius1=r0, radius2=r1, depth=d.length, matrix=Mx)
def ball(k, c, r, s=(1, 1, 1), seg=24):
    bmesh.ops.create_uvsphere(BM[k], u_segments=seg, v_segments=max(6, seg // 2), radius=r, matrix=Matrix.Translation(c) @ Matrix.Diagonal((*s, 1)))
def box(k, c, s, rot=(0, 0, 0)):
    bmesh.ops.create_cube(BM[k], size=1.0, matrix=Matrix.Translation(c) @ Euler(rot, 'XYZ').to_matrix().to_4x4() @ Matrix.Diagonal((*s, 1)))
def cyl(k, c, r, h, axis='Y', seg=16, r2=None):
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


def build(cfg, idx):
    global M, BM
    C = cfg['col']
    M = {'cloth': (mat('cloth%d' % idx, C['cloth'], 0.95), True), 'pants': (mat('pants%d' % idx, C['pants'], 0.95), True),
         'vest': (mat('vest%d' % idx, C['vest'], 0.9), False), 'helmet': (mat('helmet%d' % idx, C['helmet'], 0.6), True),
         'skin': (mat('skin%d' % idx, C.get('skin', (0.5, 0.33, 0.26)), 0.55), True), 'glove': (mat('glove%d' % idx, (0.04, 0.04, 0.04), 0.7), True),
         'boot': (mat('boot%d' % idx, (0.05, 0.045, 0.04), 0.7), True), 'gaiter': (mat('gaiter%d' % idx, C['gaiter'], 0.95), True),
         'gun': (mat('gun%d' % idx, (0.025, 0.025, 0.028), 0.4, 0.8), False), 'gun2': (mat('gun2%d' % idx, (0.07, 0.07, 0.075), 0.5, 0.5), False),
         'glass': (mat('glass%d' % idx, (0.0, 0.0, 0.0), 0.05, 0.2), True), 'snow': (mat('snow%d' % idx, (0.92, 0.95, 1.0), 0.95), True),
         'strap': (mat('strap%d' % idx, (0.05, 0.05, 0.045), 0.9), False), 'pack': (mat('pack%d' % idx, C['pack'], 0.95), False),
         'hood': (mat('hood%d' % idx, C.get('hood', (0.3, 0.28, 0.2)), 1.0), True),
         'accent': (mat('accent%d' % idx, C.get('accent', (0.6, 0.05, 0.05)), 0.7), False), 'accent2': (mat('accent2%d' % idx, C.get('accent2', (0.85, 0.85, 0.82)), 0.8), False)}
    BM = {k: bmesh.new() for k in M}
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
    if cfg['pack'] == 'std': box('pack', (0, 0.20, 1.30), (0.26, 0.13, 0.34)); cyl('pack', (0, 0.22, 1.50), 0.065, 0.32, 'X', 10)
    if cfg['pack'] == 'big': box('pack', (0, 0.23, 1.32), (0.36, 0.2, 0.46)); cyl('pack', (0, 0.25, 1.60), 0.08, 0.38, 'X', 10); box('pack', (0.2, 0.2, 1.2), (0.1, 0.12, 0.2)); box('pack', (-0.2, 0.2, 1.2), (0.1, 0.12, 0.2))
    if cfg['pack'] == 'med': box('accent2', (0, 0.21, 1.30), (0.30, 0.16, 0.30)); box('glove', (0, 0.30, 1.30), (0.1, 0.02, 0.1)); box('accent', (0, 0.31, 1.30), (0.1, 0.02, 0.03)); box('accent', (0, 0.31, 1.30), (0.03, 0.02, 0.1))
    for sx in (-1, 1): box('strap', (sx * 0.1, 0.1, 1.47), (0.04, 0.2, 0.025))                                  # ショルダーストラップ
    limb('skin', (0, 0, 1.50), (-0.01, -0.005, 1.60), 0.062, 0.056); limb('gaiter', (0, 0, 1.49), (-0.01, -0.01, 1.60), 0.09, 0.07)
    # ---------- 頭・ヘルメット ----------
    HC = (-0.035, -0.015, 1.69)
    ball('skin', HC, 0.098, (0.92, 1.0, 1.12), 16)
    limb('gaiter', (HC[0], HC[1] - 0.005, HC[2] - 0.075), (HC[0], HC[1] - 0.02, HC[2] - 0.01), 0.08, 0.095, 14)      # ネックゲイター(鼻の下まで)
    if cfg['head'] in ('helmet', 'hood'):
        bh = bmesh.new(); bmesh.ops.create_uvsphere(bh, u_segments=22, v_segments=12, radius=0.124)
        bmesh.ops.delete(bh, geom=[v for v in bh.verts if v.co.z < -0.012], context='VERTS')
        bmesh.ops.transform(bh, matrix=Matrix.Translation((HC[0], HC[1] + 0.012, HC[2] + 0.028)) @ Matrix.Diagonal((1.0, 1.12, 1.0, 1)), verts=bh.verts)
        hk = 'helmet' if cfg['head'] == 'helmet' else 'hood'
        vm = {v: BM[hk].verts.new(v.co) for v in bh.verts}
        for f in bh.faces:
            try: BM[hk].faces.new([vm[v] for v in f.verts])
            except ValueError: pass
        bh.free()
        if cfg['head'] == 'helmet':
            box('helmet', (HC[0], HC[1] - 0.12, HC[2] + 0.07), (0.05, 0.04, 0.05)); box('gun2', (HC[0], HC[1] - 0.14, HC[2] + 0.07), (0.035, 0.03, 0.03))
            ball('snow', (HC[0] + 0.01, HC[1], HC[2] + 0.136), 0.06, (1.1, 1.4, 0.35), 10)
        else:   # フード：後ろへ垂らす布とギリー風の房
            ball('hood', (HC[0], HC[1] + 0.07, HC[2] - 0.02), 0.13, (1.0, 1.0, 1.1), 12)
            for i in range(14): limb('hood', (HC[0] + (i % 7 - 3) * 0.035, HC[1] + 0.02 + (i // 7) * 0.05, HC[2] + 0.1), (HC[0] + (i % 7 - 3) * 0.05, HC[1] + 0.1 + (i // 7) * 0.06, HC[2] - 0.04 - (i % 3) * 0.05), 0.012, 0.004, 5)
        if cfg.get('band'): cyl('accent', (HC[0], HC[1] + 0.012, HC[2] + 0.07), 0.126, 0.025, 'Z', 18)
        if cfg.get('cross'): box('accent', (HC[0], HC[1] - 0.128, HC[2] + 0.07), (0.05, 0.01, 0.015)); box('accent', (HC[0], HC[1] - 0.128, HC[2] + 0.07), (0.015, 0.01, 0.05))
        for sx in (-1, 1): box('gun2', (HC[0] + sx * 0.105, HC[1] + 0.02, HC[2] + 0.0), (0.03, 0.08, 0.08))
    elif cfg['head'] == 'cap':
        ball('helmet', (HC[0], HC[1] + 0.005, HC[2] + 0.055), 0.108, (1.0, 1.1, 0.62), 14); box('helmet', (HC[0], HC[1] - 0.115, HC[2] + 0.03), (0.17, 0.09, 0.012), (0.18, 0, 0))
        box('accent', (HC[0], HC[1] - 0.1, HC[2] + 0.075), (0.04, 0.012, 0.03))
    if cfg['head'] != 'cap':
        box('glass', (HC[0], HC[1] - 0.085, HC[2] + 0.01), (0.17, 0.045, 0.055)); box('strap', (HC[0], HC[1] - 0.075, HC[2] + 0.012), (0.19, 0.06, 0.065)); cyl('strap', (HC[0], HC[1] + 0.01, HC[2] + 0.012), 0.098, 0.04, 'Z', 14)
    # ---------- 腕 ----------
    R_SH, L_SH = (-0.235, 0.0, 1.43), (0.235, 0.0, 1.43)
    R_EL, L_EL = (-0.27, -0.01, 1.20), (0.19, -0.33, 1.22)
    R_HAND, L_HAND = (-0.12, -0.13, 1.315), (-0.10, -0.50, 1.385)
    for sh, el, hd in ((R_SH, R_EL, R_HAND), (L_SH, L_EL, L_HAND)):
        ball('cloth', sh, 0.09, seg=12); limb('cloth', sh, el, 0.085, 0.068); ball('cloth', el, 0.068); limb('cloth', el, hd, 0.066, 0.048)
        ball('vest', (el[0], el[1] * 0.98, el[2]), 0.064, (1, 1, 1), 8)                                                  # ひじパッド
        ball('glove', hd, 0.05, (1.0, 1.25, 0.85), 10)
    if cfg.get('snow', True): ball('snow', (-0.215, 0.0, 1.50), 0.06, (1.3, 1.2, 0.4), 10); ball('snow', (0.215, 0.0, 1.50), 0.06, (1.3, 1.2, 0.4), 10)
    if cfg.get('armband'): cyl('accent', (-0.27, -0.03, 1.28), 0.075, 0.07, 'Z', 12)
    if cfg.get('patch'): box('accent', (-0.255, -0.045, 1.42), (0.04, 0.05, 0.07)); box('accent', (0.255, -0.045, 1.42), (0.04, 0.05, 0.07))
    # ---------- ライフル（AR系）----------
    RX = -0.10; RZ = 1.42
    box('gun', (RX, 0.17, RZ - 0.01), (0.045, 0.24, 0.085)); box('strap', (RX, 0.295, RZ - 0.01), (0.05, 0.02, 0.095))     # ストック・バットパッド
    box('gun', (RX, -0.05, RZ), (0.052, 0.27, 0.095)); box('gun2', (RX, -0.04, RZ + 0.055), (0.03, 0.30, 0.02))                  # レシーバー・上部レール
    box('gun', (RX, -0.40, RZ - 0.005), (0.056, 0.34, 0.07)); box('gun2', (RX, -0.40, RZ + 0.042), (0.03, 0.34, 0.015))        # ハンドガード・レール
    for i in range(6): box('gun2', (RX, -0.26 - i * 0.055, RZ - 0.044), (0.03, 0.012, 0.012))                                    # 下面レール刻み
    BL = cfg.get('barrel', 0.34); cyl('gun', (RX, -0.57 - BL / 2, RZ + 0.005), 0.0105 * cfg.get('bt', 1), BL, 'Y', 8); cyl('gun2', (RX, -0.57 - BL - 0.025, RZ + 0.005), 0.018, 0.07, 'Y', 8)
    if cfg.get('bipod'):
        for sx in (-1, 1): limb('gun2', (RX + sx * 0.01, -0.58, RZ - 0.03), (RX + sx * 0.07, -0.66, RZ - 0.23), 0.008, 0.006, 5)
    if cfg.get('ammo'): box('gun2', (RX, -0.2, RZ - 0.14), (0.1, 0.12, 0.1)); box('gun', (RX, -0.2, RZ - 0.07), (0.05, 0.08, 0.04))       # バレル・フラッシュハイダー
    box('gun', (RX, -0.10, RZ - 0.135), (0.036, 0.055, 0.17), (-0.2, 0, 0)); box('gun2', (RX, -0.11, RZ - 0.22), (0.04, 0.06, 0.012), (-0.2, 0, 0))   # マガジン
    box('gun', (RX, 0.0, RZ - 0.12), (0.034, 0.05, 0.11), (0.35, 0, 0))                                                          # グリップ
    box('gun2', (RX, -0.035, RZ - 0.07), (0.012, 0.05, 0.02))                                                                    # トリガーガード
    box('gun', (RX, -0.06, RZ + 0.1), (0.045, 0.16, 0.05)); cyl('gun', (RX, -0.15, RZ + 0.105), 0.027, 0.04, 'Y', 12); cyl('glass', (RX, -0.172, RZ + 0.105), 0.022, 0.006, 'Y', 12)   # 光学照準器
    cyl('gun', (RX, 0.015, RZ + 0.105), 0.027, 0.04, 'Y', 12); box('gun2', (RX + 0.03, -0.30, RZ - 0.01), (0.022, 0.07, 0.03))  # 接眼部・ライト
    box('strap', (RX - 0.025, -0.02, RZ - 0.04), (0.012, 0.012, 0.3), (0, 0, 0))                                                 # スリング


    objs = []
    for k, bm in BM.items():
        if not bm.verts: bm.free(); continue
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        me = bpy.data.meshes.new('s%d_%s' % (idx, k)); bm.to_mesh(me); bm.free()
        for p in me.polygons: p.use_smooth = M[k][1]
        o = bpy.data.objects.new('%s_%s' % (cfg['name'], k), me); o.data.materials.append(M[k][0]); sc.collection.objects.link(o); objs.append(o)
        if k in VOX:    # 有機的な部品：同素材の手足・胴を一つの皮膚に溶かし合わせ（関節の継ぎ目を消す）→ 細分化
            rm = o.modifiers.new('r', 'REMESH'); rm.mode = 'VOXEL'; rm.voxel_size = VOX[k]; rm.use_smooth_shade = True
            sm = o.modifiers.new('sm', 'SMOOTH'); sm.factor = 0.9; sm.iterations = 6
        elif k == 'helmet' or k == 'hood' or k == 'snow':
            md = o.modifiers.new('s', 'SUBSURF'); md.levels = 1; md.render_levels = 1
        else:           # 硬い部品：角度で滑らか/シャープを決め、角を面取り
            bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
            bpy.ops.object.shade_smooth_by_angle(angle=math.radians(38))
            bv = o.modifiers.new('b', 'BEVEL'); bv.width = 0.0045; bv.segments = int(os.environ.get('BEVSEG', '2')); bv.limit_method = 'ANGLE'; bv.angle_limit = math.radians(38)
        o.scale = (cfg.get('bulk', 1.0), cfg.get('bulk', 1.0), cfg.get('height', 1.0)); o.location = (cfg.get('x', 0), 0, 0)
    return objs

VOX = {'cloth': 0.02, 'pants': 0.02, 'skin': 0.015, 'gaiter': 0.015, 'glove': 0.012, 'boot': 0.015}
OL = (0.2, 0.24, 0.17); 
CHARS = [
 dict(name='rifleman', col=dict(cloth=(0.16, 0.19, 0.145), pants=(0.12, 0.14, 0.11), vest=(0.1, 0.1, 0.09), helmet=(0.14, 0.17, 0.125), gaiter=(0.33, 0.34, 0.33), pack=(0.12, 0.13, 0.1)), head='helmet', pack='std', x=-2.4),
 dict(name='medic', col=dict(cloth=(0.17, 0.2, 0.16), pants=(0.13, 0.15, 0.12), vest=(0.12, 0.12, 0.11), helmet=(0.7, 0.72, 0.7), gaiter=(0.3, 0.3, 0.3), pack=(0.12, 0.13, 0.1), accent=(0.75, 0.05, 0.05)), head='helmet', pack='med', cross=True, band=True, patch=True, bulk=0.96, height=0.97, x=-1.2),
 dict(name='sniper', col=dict(cloth=(0.28, 0.27, 0.19), pants=(0.25, 0.25, 0.18), vest=(0.2, 0.19, 0.14), helmet=(0.2, 0.2, 0.15), hood=(0.3, 0.29, 0.2), gaiter=(0.3, 0.29, 0.22), pack=(0.2, 0.2, 0.15)), head='hood', pack='none', barrel=0.62, bipod=True, snow=False, bulk=0.93, height=1.0, x=0.0),
 dict(name='gunner', col=dict(cloth=(0.15, 0.17, 0.13), pants=(0.11, 0.13, 0.1), vest=(0.09, 0.09, 0.08), helmet=(0.13, 0.15, 0.115), gaiter=(0.2, 0.2, 0.2), pack=(0.1, 0.11, 0.09)), head='helmet', pack='big', ammo=True, barrel=0.42, bt=1.5, bulk=1.2, height=1.03, x=1.3),
 dict(name='officer', col=dict(cloth=(0.3, 0.27, 0.2), pants=(0.22, 0.2, 0.15), vest=(0.14, 0.12, 0.09), helmet=(0.25, 0.23, 0.17), gaiter=(0.55, 0.12, 0.1), pack=(0.2, 0.2, 0.15), accent=(0.75, 0.6, 0.15)), head='cap', pack='none', armband=True, snow=False, bulk=0.97, height=1.06, x=2.5),
]
if os.environ.get('ONLY'): CHARS = [dict(c, x=0) for c in CHARS if c['name'] == os.environ['ONLY']]
VM = float(os.environ.get('VOXMUL', '1'))
for _k in VOX: VOX[_k] *= VM
objs_all = []
for i, c in enumerate(CHARS):
    objs_all += build(c, i)
    if os.environ.get('SEPARATE'):
        pass

dg = bpy.context.evaluated_depsgraph_get()
for ch in CHARS: print(ch['name'], 'tris', sum(len(o.evaluated_get(dg).data.polygons) for o in objs_all if o.name.startswith(ch['name'] + '_')))
bpy.ops.object.select_all(action='DESELECT')
for o in objs_all: o.select_set(True)
bpy.context.view_layer.objects.active = objs_all[0]
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, 'squad.glb'), export_format='GLB', use_selection=True, export_apply=True, export_yup=True)
for ch in CHARS:
    bpy.ops.object.select_all(action='DESELECT')
    mine = [o for o in objs_all if o.name.startswith(ch['name'] + '_')]
    for o in mine: o.select_set(True)
    bpy.context.view_layer.objects.active = mine[0]
    # 単体出力は原点に戻して書き出す
    for o in mine: o.location.x = 0
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, ch['name'] + '.glb'), export_format='GLB', use_selection=True, export_apply=True, export_yup=True)
    for o in mine: o.location.x = ch['x']

if os.environ.get('NORENDER'): sys.exit(0)
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 40; sc.cycles.use_denoising = True
sc.render.resolution_x = 1600; sc.render.resolution_y = 700
sc.view_settings.view_transform = 'AgX'
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (0.55, 0.62, 0.72, 1); w.node_tree.nodes['Background'].inputs[1].default_value = 0.9
sun = bpy.data.lights.new('sun', 'SUN'); sun.energy = 3.5; so = bpy.data.objects.new('sun', sun); so.rotation_euler = (math.radians(55), 0, math.radians(-40)); sc.collection.objects.link(so)
rim = bpy.data.lights.new('rim', 'AREA'); rim.energy = 600; rim.size = 4; rim.color = (1.0, 0.7, 0.45); ro = bpy.data.objects.new('rim', rim); ro.location = (5, 4, 3)
ro.rotation_euler = (Vector((0, 0, 1.2)) - ro.location).to_track_quat('-Z', 'Y').to_euler(); sc.collection.objects.link(ro)
gm = bpy.data.meshes.new('g'); bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=30); bm.to_mesh(gm); bm.free()
g = bpy.data.objects.new('g', gm); sc.collection.objects.link(g)
gmt = bpy.data.materials.new('gs'); gmt.use_nodes = True; gmt.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.85, 0.9, 0.97, 1); g.data.materials.append(gmt)
cam = bpy.data.cameras.new('c'); co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
def shot(name, az, el, dist, tx, tz, fov, rw=1600, rh=700):
    sc.render.resolution_x, sc.render.resolution_y = rw, rh
    cam.angle = math.radians(fov); a, e = math.radians(az), math.radians(el)
    co.location = Vector((tx + dist * math.cos(e) * math.sin(a), -dist * math.cos(e) * math.cos(a), tz + dist * math.sin(e)))
    co.rotation_euler = (Vector((tx, 0, tz)) - co.location).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = os.path.join(OUT, name + '.png'); bpy.ops.render.render(write_still=True)
shot('squad_close', 30, 8, 11, 0, 1.0, 36)                      # 並べて見比べる
shot('squad_game', 20, 38, 26, 0, 0.8, 22, 1600, 500)             # ゲームに近い距離（俯瞰）
