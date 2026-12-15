"""腕を肩の関節を中心に一様拡大する（届き不足の根本対処）。腕パーツ・肘/手首の関節部品・リングが対象。
実行: bpyenv/bin/python scale_arms.py -- <in.blend> <out.blend> <scale>   （rig_player.py も同じ scale を ARMS 環境変数で受け取る）"""
import bpy, sys
from mathutils import Vector
A = sys.argv[sys.argv.index('--') + 1:]; bpy.ops.wm.open_mainfile(filepath=A[0]); S = float(A[2])
SH = Vector((.15 * 2, .01 * 2, .285 * 2 + 1.0))   # 肩関節（出力座標・左）
n = 0
for o in bpy.data.objects:
    if o.type != 'MESH': continue
    nm = o.name; base = o.get('parent_part', nm)
    if not (base.startswith(('upperarm_', 'forearm_', 'hand_')) or nm.startswith(('jt_elbow', 'jt_wrist', 'ring_elbow', 'mc_elbow'))): continue
    side = 1 if (nm.endswith('_L') or '_L_' in nm) else -1
    P = Vector((SH.x * side, SH.y, SH.z))
    for v in o.data.vertices: v.co = P + S * (v.co - P)
    n += 1
print('SCALED', n)
bpy.ops.wm.save_as_mainfile(filepath=A[1])
