"""全パーツの開いた境界（切り口の穴）を、辺数の制限なしに塞ぐ。肩・背負い物の境界はギザギザで 24 辺を超え、塞がれていなかった。
塞いだ面は inner マテリアル。 実行: bpyenv/bin/python fix_holes.py -- <in.blend> <out.blend>"""
import bpy, bmesh, sys
A = sys.argv[sys.argv.index('--') + 1:]; bpy.ops.wm.open_mainfile(filepath=A[0])
rep = {}
for o in [o for o in bpy.data.objects if o.type == 'MESH' and not o.name.startswith(('jt_', 'mc_', 'ring_'))]:
    bm = bmesh.new(); bm.from_mesh(o.data); b0 = len([e for e in bm.edges if e.is_boundary])
    bd = [e for e in bm.edges if e.is_boundary]
    if bd:
        r = bmesh.ops.holes_fill(bm, edges=bd, sides=5000)
        for f in r['faces']: f.material_index = 1
        bd = [e for e in bm.edges if e.is_boundary]
        if bd:   # 残りは三角形で埋める
            r = bmesh.ops.triangle_fill(bm, use_beauty=True, edges=bd)
            for f in r.get('geom', []):
                if isinstance(f, bmesh.types.BMFace): f.material_index = 1
    b1 = len([e for e in bm.edges if e.is_boundary]); bm.to_mesh(o.data); bm.free(); rep[o.name] = (b0, b1)
print('HOLES', rep)
bpy.ops.wm.save_as_mainfile(filepath=A[1])
