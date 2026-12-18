"""アサルトライフル(M4A1/HK416系)とスナイパーライフル(AWM/M24系)を、ロボットと同じ rb_kit で組む。
bpyenv/bin/python build_weapons.py -- <出力dir>
座標: 実寸[m]で作図し最後に K(=1.1, ロボット約2m/人間約1.8m)倍。原点=右手グリップ位置(grip_R_point)。
軸: +X=銃の左(ロボットの左と同じ), +Y=後ろ(ストック側), -Y=前(銃口側), +Z=上。"""
import sys, os, math, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('PANEL_THR', '0.0016'); os.environ.setdefault('PANEL_EDGE', '0.015'); os.environ.setdefault('PANEL_LIP', '0.004'); os.environ.setdefault('PANEL_GRV', '0.005'); os.environ.setdefault('PANEL_GT', '0.003')
import bpy
from mathutils import Vector, Matrix
from rb_kit import *
A = sys.argv[sys.argv.index('--') + 1:]; OUT = A[0]; os.makedirs(OUT, exist_ok=True)
K = 1.1
bpy.ops.wm.read_factory_settings(use_empty=True)
MATS = make_materials()

def rail(p, x, ztop, y0, y1, w=0.021, h=0.008, m=DARK, pitch=0.010):
    """ピカティニーレール(上面): 台座+スロット"""
    p.box((x, (y0 + y1) / 2, ztop - h / 2), (w, y1 - y0, h), m, 0.0008)
    n = int((y1 - y0) / pitch)
    for i in range(n):
        yy = y0 + (i + 0.5) * pitch
        p.box((x, yy, ztop + 0.0005), (w * 0.9, pitch * 0.45, 0.002), ARM2, 0.0004)
def siderail(p, xc, zc, y0, y1, h=0.012, m=DARK, pitch=0.012):
    p.box((xc, (y0 + y1) / 2, zc), (0.006, y1 - y0, h), m, 0.0006)
    n = int((y1 - y0) / pitch)
    for i in range(n):
        p.box((xc + math.copysign(0.0035, xc), y0 + (i + .5) * pitch, zc), (0.002, pitch * 0.45, h * 0.8), ARM2, 0.0003)
def ring_y(p, y, r, z, x=0.0, h=0.004, m=JNT, seg=18):
    p.cylc((x, y, z), 'y', r, h, m, seg)
def rr(a, b, cr):
    """角丸(面取り)長方形 8点 CCW 中心原点"""
    ha, hb = a / 2, b / 2
    return [(ha - cr, -hb), (ha, -hb + cr), (ha, hb - cr), (ha - cr, hb), (-ha + cr, hb), (-ha, hb - cr), (-ha, -hb + cr), (-ha + cr, -hb)]
def loft_z(p, secs, m, cx=0.0):
    """z方向に積むロフト。secs=[(z, w(x), d(y), ycenter)] 底→上"""
    p.loft([[(cx + a, yc + b, z) for a, b in rr(w, d, min(0.004, w * 0.2, d * 0.2))] for z, w, d, yc in secs], m)
def loft_y(p, secs, m):
    """y方向に積むロフト。secs=[(y, w(x), h(z), zcenter)]"""
    p.loft([[(a, y, zc + b) for a, b in rr(w, h, min(0.006, w * 0.2, h * 0.2))] for y, w, h, zc in secs], m)
def xprism(p, poly, w, m, x0=0.0):
    """側面形(y,z)の凸多角形を x 方向に w 厚で押し出す"""
    n = len(poly); V = [(x0 - w / 2, y, z) for y, z in poly] + [(x0 + w / 2, y, z) for y, z in poly]
    F = [tuple(reversed(range(n))), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    p._add(V, F, m, False)
def mk(name, build, mirror=False, panel=True):
    p = PB(name, (0, 0, 0), Matrix.Identity(4)); build(p)
    ob = p.finish(MATS, False, panel=panel)
    if not panel:
        import bmesh
        bm = bmesh.new(); bm.from_mesh(ob.data); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(ob.data); bm.free()
    ob.data.transform(Matrix.Scale(K, 4)); ob.data.update(); return ob, p

# ================================================= アサルトライフル =========================================
ZB = 0.082   # 銃身(ボア)軸の高さ
YMUZ = -0.64; YBUTT = 0.20   # 銃口・ストック後端(全長 0.84m)
def as_lower(p):
    p.box((0, -0.045, 0.038), (0.034, 0.205, 0.050), ARM2, 0.004)                      # ロワー本体
    p.box((0, -0.078, -0.003), (0.039, 0.070, 0.062), ARM2, 0.004)                      # マガジンウェル
    p.box((0, -0.078, -0.036), (0.045, 0.078, 0.006), DARK, 0.002)                      # マガジンウェル下端
    # トリガーガード
    p.box((0, -0.034, -0.012), (0.006, 0.054, 0.005), DARK, 0.001); p.box((0, -0.060, 0.004), (0.006, 0.005, 0.030), DARK, 0.001)
    p.box((0, -0.006, 0.002), (0.006, 0.005, 0.028), DARK, 0.001)
    p.box((0, -0.045, 0.010), (0.006, 0.008, 0.026), JNT, 0.001, r=(12, 0, 0))             # トリガー
    p.plate((0.0172, 0.020, 0.040), 0.024, 0.024, 0.003, '+x', ARM, 0.004)
    p.plate((-0.0172, -0.098, 0.018), 0.012, 0.012, 0.003, '-x', JNT, 0.003)            # マガジンキャッチ(右)
    p.cylc((0.0182, 0.006, 0.050), 'x', 0.0075, 0.006, JNT, 12)                          # セレクター軸(左)
    p.box((0.0215, 0.006, 0.050), (0.004, 0.026, 0.006), DARK, 0.0008, r=(0, 0, 25))     # セレクター
    p.box((0.0, 0.065, 0.034), (0.030, 0.030, 0.040), ARM2, 0.004)                       # バッファチューブ基部
    p.bolts([(0.0175, 0.050, 0.055), (0.0175, -0.108, 0.055), (-0.0175, 0.050, 0.055), (-0.0175, -0.108, 0.055)], '+x' , 0.003, 0.003)
def as_grip(p):
    # A2/MOE 系の握り: 背面ストラップ(局所 y=+0.019)は一定の平面。上は下部レシーバーへ食い込んで閉じる
    with p.grp(c=(0, 0.002, -0.036), r=(17, 0, 0)):
        rear = 0.019
        secs = [(-0.0525, 0.030, 0.034), (-0.040, 0.033, 0.038), (-0.020, 0.0335, 0.037), (-0.002, 0.034, 0.040), (0.022, 0.034, 0.042), (0.0525, 0.034, 0.042), (0.066, 0.032, 0.040)]
        loft_z(p, [(z, w, d, rear - d / 2) for z, w, d in secs], ARM)
        for k in range(6): p.box((0, rear + 0.0006, -0.040 + 0.016 * k), (0.026, 0.002, 0.004), DARK, 0.0006)   # 背面ローレット
        for k in range(4): p.box((0, rear - 0.0395 - 0.0006, -0.036 + 0.018 * k), (0.022, 0.002, 0.004), DARK, 0.0006)   # 前面フィンガーリブ
        p.box((0, rear - 0.019, -0.0560), (0.036, 0.042, 0.006), DARK, 0.002)                                    # エンドキャップ
        p.bolt((0.0, rear - 0.019, -0.0593), '-z', 0.004, 0.003)
def as_upper(p):
    p.box((0, -0.060, ZB + 0.0), (0.038, 0.215, 0.054), ARM, 0.005)                                   # アッパー
    rail(p, 0, ZB + 0.027 + 0.008, -0.17, 0.060)                                                        # フラットトップレール
    p.plate((-0.0192, -0.020, ZB + 0.004), 0.040, 0.034, 0.003, '-x', DARK, 0.004)                      # 排莢口カバー(右)
    p.cylc((-0.0200, -0.074, ZB - 0.006), 'x', 0.007, 0.005, JNT, 12)                                   # フォワードアシスト
    p.box((0, 0.066, ZB + 0.040), (0.026, 0.034, 0.018), ARM2, 0.003)                                   # チャージングハンドル
    p.box((-0.0262, 0.030, ZB + 0.020), (0.016, 0.042, 0.030), ARM2, 0.003)                             # R5: 右側のサムレスト(セレクター台座)
    p.box((0, 0.088, ZB + 0.040), (0.020, 0.010, 0.012), DARK, 0.002)
    p.box((0, -0.160, ZB - 0.0), (0.042, 0.020, 0.040), ARM2, 0.004)                                    # バレルナット
    p.vent((0.0192, -0.060, ZB + 0.006), 0.060, 0.026, '+x', 5, DARK, ARM2, True)
    p.bolts([(0.0194, -0.150, ZB + 0.020), (-0.0194, -0.150, ZB + 0.020), (0.0194, 0.050, ZB + 0.020), (-0.0194, 0.050, ZB + 0.020)], '+x', 0.0035, 0.003)
def as_handguard(p):
    y0, y1 = -0.170, -0.435
    p.box((0, (y0 + y1) / 2, ZB), (0.046, y0 - y1, 0.046), ARM2, 0.006)
    rail(p, 0, ZB + 0.023 + 0.008, y1, y0)                                                              # 上レール(アッパーと連続)
    for sx in (-1, 1):
        siderail(p, sx * 0.026, ZB, y1 + 0.02, y0 - 0.02, 0.012)
        p.vent((sx * 0.0235, (y0 + y1) / 2 + 0.0, ZB + 0.0), 0.16, 0.026, '+x' if sx > 0 else '-x', 7, DARK, ARM, False)
    siderail(p, 0.0, ZB - 0.026 - 0.003, y1 + 0.02, y0 - 0.02, 0.006)                                  # 下レール
    p.box((0, (y0 + y1) / 2, ZB - 0.029), (0.020, y0 - y1 - 0.04, 0.008), DARK, 0.001)
    p.box((0, y1 - 0.004, ZB), (0.050, 0.008, 0.050), DARK, 0.003)                                      # 先端キャップ
    p.bolts([(0.0235, y1 + 0.02, ZB + 0.012), (-0.0235, y1 + 0.02, ZB + 0.012), (0.0235, y0 - 0.02, ZB + 0.012), (-0.0235, y0 - 0.02, ZB + 0.012)], '+x', 0.003, 0.003)
    p.stripes((0.0238, y1 + 0.045, ZB - 0.012), 0.030, 0.012, '+x', 3, 0.002, 45)                         # 小さな警告縞
def as_barrel(p):
    p.cyl((0, -0.170, ZB), (0, -0.440, ZB), 0.0085, DARK, 14)                                             # ハンドガード内
    p.cyl((0, -0.440, ZB), (0, -0.575, ZB), 0.0100, DARK, 16)                                             # 露出する前部銃身(M4 太銃身)
    p.cyl((0, -0.436, ZB), (0, -0.484, ZB), 0.0158, ARM2, 18)                                            # ガスブロック(太く長く)
    p.cylc((0, -0.436, ZB), 'y', 0.0172, 0.006, DARK, 18); p.cylc((0, -0.484, ZB), 'y', 0.0172, 0.006, DARK, 18)   # 前後のカラー
    p.box((0, -0.460, ZB + 0.0230), (0.014, 0.030, 0.034), DARK, 0.002)                                   # フロントサイトベース
    p.box((0, -0.460, ZB + 0.0500), (0.0036, 0.006, 0.026), JNT, 0.0006)                                  # サイトポスト
    p.cyl((0, -0.436, ZB + 0.0148), (0, -0.300, ZB + 0.0148), 0.0034, JNT, 8)                             # ガスチューブ(ハンドガード上のレール下)
    p.cyl((0, -0.462, ZB - 0.0135), (0, -0.462, ZB - 0.019), 0.0038, JNT, 8)                              # スリングスイベル軸
    p.cylc((0, -0.462, ZB - 0.0235), 'x', 0.0045, 0.014, JNT, 10)
    p.cylc((0, -0.400, ZB + 0.0), 'y', 0.0125, 0.006, JNT, 16)                                            # 銃身ナット後ろのリング
    p.bolts([(0.0136, -0.455, ZB + 0.004), (-0.0136, -0.455, ZB + 0.004)], '+x', 0.0030, 0.003)
def as_muzzle(p):
    # A2 フラッシュハイダー(バードケージ): 後ろの環 + 6本の爪 + 先端環。爪の間は抜けて芯が見える
    y1 = -0.575
    p.cyl((0, y1, ZB), (0, YMUZ, ZB), 0.0066, BLK, 12)                                                 # 芯
    p.cyl((0, y1, ZB), (0, y1 - 0.013, ZB), 0.0106, DARK, 18)                                          # 後ろの環
    p.cyl((0, YMUZ + 0.007, ZB), (0, YMUZ, ZB), 0.0106, DARK, 18)                                      # 先端環
    for k in range(6):
        a = math.radians(30 + 60 * k); p.box((0.0092 * math.cos(a), (y1 - 0.013 + YMUZ + 0.007) / 2, ZB + 0.0092 * math.sin(a)), (0.0044, YMUZ + 0.007 - (y1 - 0.013) if False else abs(YMUZ + 0.007 - (y1 - 0.013)), 0.0044), DARK, 0.0006, r=(0, 0, 0))
    p.cylc((0, y1 + 0.004, ZB), 'y', 0.0125, 0.006, JNT, 18)                                           # クラッシュワッシャ
def as_mag(p):
    # STANAG 30発: 1つの湾曲した箱。底板と壁の段付き
    L = 0.178; ph = 0.30; R = L / ph; z0 = -0.012; y0 = -0.078; W = 0.0272; D = 0.0460
    def at(t):
        f = ph * t; s = L * t
        return (y0 - R * (1 - math.cos(f)), z0 - R * math.sin(f), f)
    def sec(t, w, d):
        yc, zc, f = at(t); n = (math.cos(f), -math.sin(f))
        return [(a, yc + b * n[0], zc + b * n[1]) for a, b in rr(w, d, 0.004)]
    ts = [0, 0.2, 0.4, 0.6, 0.8, 0.94]
    p.loft([sec(t, W, D) for t in ts], ARM2)                                                   # 本体(湾曲した1つの箱)
    p.loft([sec(0.935, W + 0.0016, D + 0.003), sec(0.985, W + 0.0016, D + 0.003)], DARK)       # 壁の段(底板の肩)
    p.loft([sec(0.985, W + 0.0032, D + 0.006), sec(1.0, W + 0.0032, D + 0.006)], DARK)         # ボトムプレート
    for k in range(6):                                                                         # 側面リブ(浮き出し)
        yc, zc, f = at(0.12 + 0.14 * k)
        for sx in (-1, 1): p.box((sx * (W / 2 + 0.0004), yc, zc), (0.0016, 0.030, 0.003), DARK, 0.0006, r=(math.degrees(f), 0, 0))
    yc, zc, f = at(0.6); p.stripes((W / 2 + 0.0006, yc, zc), 0.020, 0.012, '+x', 3, 0.002, 45)
def as_stock(p):
    # M4 伸縮ストック: バッファチューブ + 台形側面の樹脂ストック + 頬当て + ゴムのバットパッド
    p.cyl((0, 0.045, 0.078), (0, 0.140, 0.078), 0.0125, DARK, 18)                                          # バッファチューブ(露出部)
    for k in range(6): p.cylc((0, 0.070 + 0.014 * k, 0.078), 'y', 0.0129, 0.0018, JNT, 18)                  # 位置決め溝のリング
    loft_y(p, [(0.088, 0.038, 0.044, 0.076), (0.125, 0.040, 0.054, 0.070), (0.160, 0.042, 0.072, 0.064), (0.188, 0.040, 0.060, 0.072)], ARM)   # ストック本体
    loft_y(p, [(0.186, 0.041, 0.062, 0.071), (0.201, 0.042, 0.064, 0.070)], BLK)                          # バットパッド
    for k in range(5): p.box((0, 0.2012, 0.046 + 0.0125 * k), (0.034, 0.0016, 0.0035), DARK, 0.0004)   # パッドの横溝
    p.box((0, 0.150, 0.036), (0.022, 0.060, 0.010), DARK, 0.003)                                            # 下面ラッチ
    p.box((0, 0.121, 0.034), (0.010, 0.008, 0.016), JNT, 0.002)                                             # 調整レバー
    p.cylc((0, 0.176, 0.023), 'x', 0.0055, 0.034, JNT, 10)                                                  # スリング金具
    for sx in (-1, 1):
        p.plate((sx * 0.0222, 0.135, 0.070), 0.058, 0.026, 0.003, '+x' if sx > 0 else '-x', DARK, 0.006)   # 側面の窪みパネル
    p.bolts([(0.0224, 0.100, 0.078), (-0.0224, 0.100, 0.078), (0.0224, 0.172, 0.062), (-0.0224, 0.172, 0.062)], '+x', 0.003, 0.003)
def as_optic(p):
    zc = ZB + 0.027 + 0.008 + 0.030
    p.box((0, -0.075, zc - 0.022), (0.030, 0.060, 0.012), DARK, 0.002)                                   # マウント
    p.box((0.0, -0.075, zc - 0.014), (0.040, 0.030, 0.012), ARM2, 0.002)
    p.cyl((0, -0.030, zc), (0, -0.120, zc), 0.0185, DARK, 22)                                             # チューブ
    p.cyl((0, -0.020, zc), (0, -0.030, zc), 0.0215, DARK, 22); p.cyl((0, -0.120, zc), (0, -0.132, zc), 0.0215, DARK, 22)
    p.cylc((0, -0.1335, zc), 'y', 0.0185, 0.003, GLS, 22); p.cylc((0, -0.0185, zc), 'y', 0.0170, 0.003, GLS, 22)
    p.cylc((0, -0.075, zc + 0.0215), 'z', 0.007, 0.010, JNT, 10); p.cylc((0.0215, -0.075, zc), 'x', 0.007, 0.010, JNT, 10)   # ターレット
    p.bolts([(0.0155, -0.075, zc - 0.014), (-0.0155, -0.075, zc - 0.014)], '+x', 0.003, 0.003)
def as_trigger(p):
    p.box((0, -0.045, 0.010), (0.006, 0.008, 0.026), JNT, 0.001, r=(12, 0, 0))
def as_sight(p):
    zr = ZB + 0.027 + 0.008
    p.box((0, 0.020, zr + 0.010), (0.012, 0.020, 0.016), DARK, 0.002)                                      # 折りたたみ後サイト(BUIS)
    p.cylc((0, 0.020, zr + 0.018), 'y', 0.004, 0.022, JNT, 8)
    # フリップアップ前サイト: 台座 + 羽 + ポスト(レール上、ハンドガード前端付近)
    yf = -0.415
    p.box((0, yf, zr + 0.006), (0.022, 0.030, 0.012), DARK, 0.002)
    p.box((0.0070, yf, zr + 0.026), (0.003, 0.016, 0.032), ARM2, 0.0008); p.box((-0.0070, yf, zr + 0.026), (0.003, 0.016, 0.032), ARM2, 0.0008)   # 保護ウイング
    p.cylc((0, yf, zr + 0.032), 'y', 0.0018, 0.020, JNT, 8)                                                # ポスト
# ================================================= スナイパーライフル(AWM系) ===============================
ZS = 0.070
GOFF = 0.015     # R4: 握り(グリップ+トリガー)を後ろへ寄せ、銃尻から右手までの引き代を縮める(全長は不変)
SM = -0.880; SBUTT = 0.180      # 全長 1.25m (AWM 1.23-1.27m)
def sn_receiver(p):
    p.cyl((0, -0.205, ZS), (0, 0.045, ZS), 0.0235, DARK, 22)                                              # レシーバー(円筒)
    p.box((0, -0.080, ZS + 0.001), (0.047, 0.19, 0.044), ARM2, 0.006)
    rail(p, 0, ZS + 0.0235 + 0.0075, -0.215, 0.045, w=0.024, h=0.008)                                    # 長いスコープレール
    p.plate((-0.0245, -0.060, ZS + 0.002), 0.050, 0.024, 0.003, '-x', JNT, 0.006)                         # 排莢口
    p.vent((0.0245, -0.080, ZS - 0.002), 0.080, 0.020, '+x', 4, DARK, ARM, True)
    p.cyl((0, 0.040, ZS), (0, 0.098, ZS), 0.0235, DARK, 22)                                               # R5: 受けの後端スリーブ(ストックへつなぐ)
    p.cylc((0, -0.200, ZS), 'y', 0.0270, 0.020, ARM2, 22)                                                 # 銃身ナット
    p.bolts([(0.0246, -0.150, ZS + 0.012), (0.0246, 0.020, ZS + 0.012), (-0.0246, -0.150, ZS + 0.012), (-0.0246, 0.020, ZS + 0.012)], '+x', 0.0035, 0.003)
def sn_bolt(p):
    p.cyl((0, 0.020, ZS), (0, 0.120, ZS), 0.0125, JNT, 16)                                               # ボルト後部
    p.cylc((0, 0.122, ZS), 'y', 0.0140, 0.012, DARK, 16)                                                  # ボルトシュラウド
    p.cyl((0, -0.015, ZS), (-0.060, -0.010, ZS - 0.010), 0.0060, JNT, 10)                                   # ボルトハンドル(右へ)
    p.sph((-0.071, -0.009, ZS - 0.012), 0.0145, DARK, 12, 8)                                                # ノブ
def sn_barrel(p):
    p.cyl((0, -0.205, ZS), (0, -0.450, ZS), 0.0165, DARK, 20)                                              # 重銃身
    p.cyl((0, -0.450, ZS), (0, -0.790, ZS), 0.0150, DARK, 20, 0.0132)
    for k in range(8):                                                                                      # フルーティング(縦溝)を帯で表現
        yy = -0.230 - 0.060 * k
        for a in (45, 135, 225, 315):
            p.box((0.0152 * math.cos(math.radians(a)), yy, ZS + 0.0152 * math.sin(math.radians(a))), (0.003, 0.040, 0.003), BLK, 0.0003)
def sn_muzzle(p):
    # AWM マズルブレーキ: 芯 + 4枚の環(間が抜けて芯が見える)
    p.cyl((0, -0.790, ZS), (0, SM, ZS), 0.0128, BLK, 16)
    for k in range(4): p.cyl((0, -0.795 - 0.022 * k, ZS), (0, -0.795 - 0.022 * k - 0.013, ZS), 0.0195, DARK, 20)
    p.cyl((0, SM + 0.004, ZS), (0, SM, ZS), 0.0195, DARK, 20)
    p.cylc((0, -0.790, ZS), 'y', 0.0185, 0.006, JNT, 20)
def octyz(yc, zc, r, n=10):
    return [(yc + r * math.cos(2 * math.pi * k / n), zc + r * math.sin(2 * math.pi * k / n)) for k in range(n)]
def sn_stock(p):
    # R3-R5: AWM のポリマーストック(中実の側面、頬当て、スペーサー、ゴムのバットパッド)。手首部は細く、折畳みヒンジとロックを付けた「折畳み形態」
    # R5: 穴・開いた輪を作らない(円筒は xprism の閉じた八角柱)、浮き部品を本体に埋め込む、頬当て/スペーサーを本体より幅広にして見える化
    W = 0.040
    xprism(p, [(-0.135, 0.036), (-0.135, 0.050), (0.040, 0.046), (0.040, 0.036)], W, ARM)                       # 受けの下の薄板(指が回る)
    xprism(p, [(0.030, 0.014), (0.030, 0.050), (0.096, 0.056), (0.096, 0.014)], W - 0.006, ARM)                 # 手首部(細い)。受け後端につなぐ
    xprism(p, [(0.094, -0.052), (0.094, 0.052), (0.122, 0.062), (0.142, 0.100), (0.160, 0.106), (0.160, -0.040), (0.146, -0.066), (0.132, -0.080)], W + 0.004, ARM)   # 折畳み側の本体(中実)
    xprism(p, [(0.112, 0.056), (0.142, 0.100), (0.158, 0.111), (0.158, 0.094), (0.140, 0.084)], W + 0.0, DARK)   # 頬当て(黒いパッド、本体より幅広)
    xprism(p, [(0.090, -0.050), (0.090, 0.052), (0.095, 0.052), (0.095, -0.050)], W + 0.008, DARK)               # 折畳み部の合わせ目(幅広の帯)
    for sx in (-1, 1):
        xprism(p, octyz(0.0925, 0.026, 0.0125), 0.007, JNT, x0=sx * (W / 2 + 0.002))                               # ヒンジの円盤(閉じた八角柱)
        xprism(p, octyz(0.0925, 0.026, 0.0055), 0.004, DARK, x0=sx * (W / 2 + 0.0065))                              # ヒンジのピン頭
        p.box((sx * (W / 2 + 0.003), 0.114, 0.012), (0.008, 0.032, 0.022), DARK, 0.002)                            # ロック金具(側面。本体に食い込ませる)
        p.box((sx * (W / 2 + 0.0075), 0.114, 0.012), (0.004, 0.016, 0.010), JNT, 0.001)                             # ロックのレバー
        xprism(p, octyz(0.140, -0.071, 0.0062, 8), 0.050, JNT, x0=0.0) if sx == 1 else None                         # スリング金具(本体下端に埋め込む)
    p.stripes((0.0222, 0.126, 0.036), 0.026, 0.014, '+x', 3, 0.002, 45)                                              # 警告縞(側面、材質 warn_yellow)
    xprism(p, [(0.160, -0.042), (0.160, 0.108), (0.166, 0.108), (0.166, -0.042)], W + 0.010, ARM2)                  # スペーサー1(幅広)
    xprism(p, [(0.166, -0.042), (0.166, 0.108), (0.172, 0.108), (0.172, -0.042)], W + 0.010, DARK)                  # スペーサー2
    xprism(p, [(0.172, -0.044), (0.172, 0.108), (0.186, 0.104), (0.186, -0.040)], W + 0.006, BLK)                   # ゴムのバットパッド
    for k in range(7): p.box((0, 0.1862, -0.030 + 0.0215 * k), (0.038, 0.0018, 0.004), DARK, 0.0004)
    xprism(p, octyz(0.150, 0.106, 0.0075, 8), 0.012, JNT, x0=0.0)                                                   # 頬当て高さ調整つまみ(頬当ての面に載る)
def sn_grip(p):
    with p.grp(c=(0, 0.004, -0.040), r=(14, 0, 0)):
        rear = 0.021
        secs = [(-0.055, 0.032, 0.036), (-0.040, 0.035, 0.040), (-0.018, 0.036, 0.040), (0.004, 0.036, 0.042), (0.030, 0.036, 0.044), (0.055, 0.036, 0.044), (0.068, 0.034, 0.042)]
        loft_z(p, [(z, w, d, rear - d / 2) for z, w, d in secs], ARM)
        for k in range(6): p.box((0, rear + 0.0006, -0.042 + 0.016 * k), (0.028, 0.002, 0.004), DARK, 0.0006)
        p.box((0, rear - 0.021, -0.0585), (0.038, 0.044, 0.006), DARK, 0.002)                                    # エンドキャップ
    p.box((0, -0.040, -0.008), (0.006, 0.060, 0.005), DARK, 0.001); p.box((0, -0.068, 0.010), (0.006, 0.005, 0.034), DARK, 0.001)   # トリガーガード
    p.box((0, -0.044, 0.016), (0.006, 0.008, 0.028), JNT, 0.001, r=(10, 0, 0))
def sn_trigger(p):
    p.box((0, -0.044, 0.016), (0.006, 0.008, 0.028), JNT, 0.001, r=(10, 0, 0))
def sn_scope(p):
    # 10x42 クラス: 全長 約0.36m、対物ベル径 約57mm、チューブ径 34mm(30mm級)
    zc = ZS + 0.0235 + 0.0075 + 0.0325
    for yy in (-0.120, 0.020):
        p.box((0, yy, zc - 0.024), (0.026, 0.030, 0.034), DARK, 0.004)                                        # マウントリング
        p.cylc((0, yy, zc), 'y', 0.0215, 0.028, DARK, 22)
        p.bolts([(0.0150, yy, zc - 0.032), (-0.0150, yy, zc - 0.032)], '+x', 0.003, 0.003)
    p.cyl((0, -0.190, zc), (0, 0.090, zc), 0.0155, DARK, 22)                                                 # メインチューブ
    p.cyl((0, -0.190, zc), (0, -0.225, zc), 0.0262, DARK, 24)                                               # 対物ベル(径57mm)
    p.cyl((0, -0.140, zc), (0, -0.190, zc), 0.0262, DARK, 24, 0.0155)                                         # ベルからチューブへのテーパ
    p.cylc((0, -0.2255, zc), 'y', 0.0240, 0.003, GLS, 24)                                                    # 対物レンズ
    p.cyl((0, 0.090, zc), (0, 0.135, zc), 0.0215, DARK, 22, 0.0155)                                          # 接眼ベル
    p.cylc((0, 0.1355, zc), 'y', 0.0185, 0.003, GLS, 22)
    p.cylc((0, -0.060, zc + 0.0170), 'z', 0.0135, 0.028, JNT, 18); p.cylc((0, -0.060, zc + 0.0330), 'z', 0.0110, 0.004, DARK, 18)   # 上ターレット
    p.cylc((0.0160, -0.060, zc), 'x', 0.0100, 0.014, JNT, 18)                                              # 側面ターレット
    p.cylc((0.0, -0.005, zc + 0.0200), 'z', 0.0085, 0.012, DARK, 12)                                         # 倍率リング
def sn_bipod(p):
    # 前床の前端下面レール(y=-0.47付近)に付く折畳み二脚。脚は前向きに畳んだ状態(約0.22m)
    yb = -0.455; zb = ZS - 0.078
    p.box((0, yb, zb - 0.002), (0.046, 0.046, 0.016), DARK, 0.004)
    for sx in (-1, 1):
        p.cylc((sx * 0.030, yb, zb - 0.010), 'x', 0.007, 0.012, JNT, 12)
        p.cyl((sx * 0.030, yb, zb - 0.010), (sx * 0.034, yb - 0.085, zb - 0.014), 0.0065, DARK, 12)
        p.cyl((sx * 0.034, yb - 0.085, zb - 0.014), (sx * 0.035, yb - 0.135, zb - 0.015), 0.0050, JNT, 10)
        p.box((sx * 0.035, yb - 0.139, zb - 0.015), (0.016, 0.016, 0.014), BLK, 0.004)
    p.bolts([(0.0, yb + 0.024, zb - 0.002), (0.012, yb + 0.024, zb - 0.002), (-0.012, yb + 0.024, zb - 0.002)], '-y', 0.003, 0.003)

def sn_forend(p):
    y0, y1 = -0.490, -0.135
    p.box((0, (y0 + y1) / 2, ZS - 0.040), (0.054, y1 - y0, 0.058), ARM, 0.006)                                  # フォアエンド下部
    p.box((0, (y0 + y1) / 2, ZS - 0.003), (0.050, y1 - y0, 0.020), ARM2, 0.004)
    for sx in (-1, 1):
        p.plate((sx * 0.0272, -0.310, ZS - 0.036), 0.300, 0.030, 0.003, '+x' if sx > 0 else '-x', DARK, 0.006)
        for k in range(7): p.box((sx * 0.0275, -0.200 - 0.040 * k, ZS - 0.036), (0.002, 0.012, 0.024), ARM2, 0.0004)
    p.box((0, y0 - 0.004, ZS - 0.022), (0.056, 0.008, 0.044), DARK, 0.003)                                        # 先端キャップ
    p.box((0, -0.380, ZS - 0.071), (0.030, 0.220, 0.006), DARK, 0.002)                                            # 下面レール(バイポッド用)
    p.bolts([(0.0276, -0.150, ZS - 0.024), (-0.0276, -0.150, ZS - 0.024), (0.0276, -0.470, ZS - 0.024), (-0.0276, -0.470, ZS - 0.024)], '+x', 0.003, 0.003)
def sn_mag(p):
    # 5発ボックスマガジン(単一の閉じた箱、わずかな前傾)
    yc = -0.075; z0 = ZS - 0.135
    loft_z(p, [(z0, 0.030, 0.056, yc), (z0 + 0.040, 0.032, 0.058, yc - 0.002), (ZS - 0.040, 0.034, 0.060, yc - 0.003)], ARM2)
    loft_z(p, [(z0 - 0.007, 0.0345, 0.062, yc), (z0, 0.0345, 0.062, yc)], DARK)                                  # 底板
    for k in range(4):
        for sx in (-1, 1): p.box((sx * 0.0168, yc - 0.001, z0 + 0.016 + 0.016 * k), (0.0014, 0.040, 0.003), DARK, 0.0005)
    p.box((0, yc + 0.034, z0 + 0.040), (0.010, 0.006, 0.024), JNT, 0.002)                                         # マガジンキャッチ
def add_empty(name, loc, cols, parent_objs=None, size=0.03, disp='ARROWS'):
    e = bpy.data.objects.new(name, None); e.empty_display_type = disp; e.empty_display_size = size
    M = Matrix(((cols[0][0], cols[1][0], cols[2][0], loc[0] * K), (cols[0][1], cols[1][1], cols[2][1], loc[1] * K), (cols[0][2], cols[1][2], cols[2][2], loc[2] * K), (0, 0, 0, 1)))
    bpy.context.scene.collection.objects.link(e); e.matrix_world = M; return e
def grip_cols(deg):   # 背面ストラップ法線(掌が押す向き)= (0,-cos,-sin)。Y=指先(+X)
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg)); Z = (0, -c, -s); Y = (1, 0, 0)
    X = (Y[1] * Z[2] - Y[2] * Z[1], Y[2] * Z[0] - Y[0] * Z[2], Y[0] * Z[1] - Y[1] * Z[0]); return [X, Y, Z]
GRIP_AS = grip_cols(17); GRIP_SN = grip_cols(14)
SUP_COLS = [(-1, 0, 0), (0, -1, 0), (0, 0, 1)]       # X, Y(指先=-Y 前), Z(掌が当たる向き=+Z: 下から支える)
ID_COLS = [(1, 0, 0), (0, 1, 0), (0, 0, 1)]

NOPANEL = {'pistol_grip', 'magazine', 'stock', 'trigger'}
def build_gun(tag, parts, empties, shift=None):
    # シーンを空にして構築
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
    root = bpy.data.objects.new(tag, None); bpy.context.scene.collection.objects.link(root)
    objs = {}
    for n, fn in parts:
        ob, p = mk(n, fn, panel=(n not in NOPANEL)); ob.parent = root; objs[n] = ob
        if shift and n in shift: ob.data.transform(Matrix.Translation((0, shift[n] * K, 0))); ob.data.update()
    for n, loc, cols in empties:
        e = add_empty(n, loc, cols); e.parent = root
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(os.path.join(OUT, f'{tag}.blend')))
    bpy.ops.export_scene.gltf(filepath=os.path.abspath(os.path.join(OUT, f'{tag}.glb')), export_format='GLB', export_apply=True, export_animations=False, export_yup=True)
    tris = sum(len(o.data.polygons) for o in objs.values()); print(tag, 'parts', len(objs), 'polys', tris)

build_gun('rifle_assault', [('upper_receiver', as_upper), ('lower_receiver', as_lower), ('pistol_grip', as_grip), ('handguard', as_handguard), ('barrel', as_barrel),
                            ('flash_hider', as_muzzle), ('magazine', as_mag), ('stock', as_stock), ('optic_scope', as_optic), ('sights', as_sight), ('trigger', as_trigger)],
          [('align_ref_R', (-0.07000, 0.05450, 0.01382), ID_COLS), ('align_ref_L', (0.05900, -0.27270, -0.00100), ID_COLS), ('muzzle', (0, YMUZ, ZB), ID_COLS), ('grip_R_point', (-0.04813, 0.06127, -0.02762), [(-0.25442, 0.67168, 0.69579), (-0.29482, -0.73908, 0.60567), (0.92106, -0.05103, 0.38606)]), ('support_L_point', (0.06256, -0.24077, -0.01477), [(-0.28095, 0.95963, 0.01318), (-0.93907, -0.27771, 0.20253), (0.19802, 0.04452, 0.97919)]), ('trigger_point', (0, -0.045, 0.012), ID_COLS), ('optic', (0, -0.075, ZB + 0.027 + 0.008 + 0.030), ID_COLS)])
build_gun('rifle_sniper', [('receiver', sn_receiver), ('bolt', sn_bolt), ('barrel', sn_barrel), ('muzzle_brake', sn_muzzle), ('stock', sn_stock), ('forend', sn_forend), ('pistol_grip', sn_grip), ('magazine', sn_mag),
                           ('scope', sn_scope), ('bipod', sn_bipod), ('trigger', sn_trigger)],
          [('align_ref_R', (-0.07000, 0.05450, 0.00182), ID_COLS), ('align_ref_L', (0.05900, -0.27270, -0.00100), ID_COLS), ('muzzle', (0, SM, ZS), ID_COLS), ('grip_R_point', (-0.08107, 0.05163, 0.02958), [(-0.21220, 0.58900, 0.77978), (-0.05410, -0.80381, 0.59242), (0.97573, 0.08353, 0.20243)]), ('support_L_point', (0.07570, -0.28117, 0.02858), [(-0.54665, 0.70644, -0.44957), (-0.33548, -0.67668, -0.65540), (-0.76722, -0.20745, 0.60690)]), ('trigger_point', (0, -0.029, 0.016), ID_COLS), ('optic', (0, -0.050, ZS + 0.0235 + 0.0075 + 0.0325), ID_COLS)], shift={'pistol_grip': GOFF, 'trigger': GOFF})
