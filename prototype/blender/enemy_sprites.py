"""骨入りモデルを、ゲーム視点（俯瞰）から8方向×歩き8コマで撮影し、1枚のスプライトシートにまとめる。
実行: bpyenv/bin/python enemy_sprites.py -- <blend> <outdir> [cell=256] [elev=42] [scale=2.6]
シート: 横=歩きコマ(8) 縦=向き(8)。向き k = 画面の手前向きから右回りに k*45度。"""
import bpy, sys, math, os
from mathutils import Vector
A = sys.argv[sys.argv.index('--')+1:]; BLEND, OUT = A[0], A[1]
CELL = int(A[2]) if len(A) > 2 else 256; ELEV = float(A[3]) if len(A) > 3 else 42.0; SCALE = float(A[4]) if len(A) > 4 else 2.6
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=BLEND)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 24; sc.cycles.use_denoising = False
sc.render.film_transparent = True; sc.render.resolution_x = CELL; sc.render.resolution_y = CELL; sc.render.resolution_percentage = 100
sc.view_settings.view_transform = 'Standard'
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
bg = w.node_tree.nodes['Background']; bg.inputs[0].default_value = (0.20, 0.28, 0.5, 1); bg.inputs[1].default_value = 0.55
rig = bpy.data.objects.new('camrig', None); sc.collection.objects.link(rig)
def light(kind, loc, energy, col, size=None):
    d = bpy.data.lights.new('l', kind); d.energy = energy; d.color = col
    if size: d.size = size
    o = bpy.data.objects.new('l', d); sc.collection.objects.link(o); o.parent = rig; o.location = loc
    o.rotation_euler = (Vector((0, 0, 0.9)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
light('SUN', (-3, -2, 6), 3.2, (0.55, 0.68, 1.0))                  # 月明かり（画面の左手前上から）
light('AREA', (3.5, 2.5, 1.6), 260, (1.0, 0.55, 0.22), 2.5)        # 暖色の縁取り（画面の右奥から）
c = bpy.data.cameras.new('c'); c.type = 'ORTHO'; c.ortho_scale = SCALE
co = bpy.data.objects.new('c', c); sc.collection.objects.link(co); sc.camera = co; co.parent = rig
D = 10.0; e = math.radians(ELEV)
co.location = (0, -D * math.cos(e), 0.9 + D * math.sin(e)); co.rotation_euler = (Vector((0, 0, 0.9)) - co.location).to_track_quat('-Z', 'Y').to_euler()
NF, ND = 8, 8
DIRS = [int(x) for x in os.environ.get('DIRS','0,1,2,3,4,5,6,7').split(',')]
fr = [1 + k * 3 for k in range(NF)]
for d in DIRS:
    rig.rotation_euler = (0, 0, -math.radians(45 * d))     # カメラを回す＝キャラがカメラから見て右へ向きを変える
    for k, f in enumerate(fr):
        sc.frame_set(f); sc.render.filepath = os.path.join(OUT, f'd{d}_f{k}.png'); bpy.ops.render.render(write_still=True)
from PIL import Image
sheet = Image.new('RGBA', (CELL * NF, CELL * ND))
for d in DIRS:
    for k in range(NF): sheet.paste(Image.open(os.path.join(OUT, f'd{d}_f{k}.png')).convert('RGBA'), (k * CELL, d * CELL))
sheet.save(os.path.join(OUT, 'sheet.png')); print('SHEET', sheet.size)
