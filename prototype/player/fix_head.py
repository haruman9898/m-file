"""頭部横のフィン状の板(幅±0.22m・厚0.04m の薄板)を小さくし、箱型ヘッドの印象に戻す。
実行: bpyenv/bin/python fix_head.py -- <in.blend> <out.blend> [xscale=.38 yscale=.5]"""
import bpy, bmesh, sys
from mathutils import Vector
A = sys.argv[sys.argv.index('--') + 1:]; XS = float(A[2]) if len(A) > 2 else .38; YS = float(A[3]) if len(A) > 3 else .5
bpy.ops.wm.open_mainfile(filepath=A[0]); o = bpy.data.objects['head']; bm = bmesh.new(); bm.from_mesh(o.data); seen = set(); n = 0; plates = []; main_maxy = -9
for f in bm.faces:
    if f.index in seen: continue
    st = [f]; seen.add(f.index); fs = []
    while st:
        c = st.pop(); fs.append(c)
        for e in c.edges:
            for nb in e.link_faces:
                if nb.index not in seen: seen.add(nb.index); st.append(nb)
    vs = list({v for f in fs for v in f.verts}); mn = [min(v.co[i] for v in vs) for i in range(3)]; mx = [max(v.co[i] for v in vs) for i in range(3)]
    dim = [mx[i] - mn[i] for i in range(3)]
    if dim[0] > .3 and dim[2] < .06:      # 幅広の薄板
        c = Vector(((mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2, (mn[2] + mx[2]) / 2))
        for v in vs: v.co.x = c.x + (v.co.x - c.x) * XS; v.co.y = c.y + (v.co.y - c.y) * YS
        plates.append(vs); n += 1
    elif len(fs) > 200: main_maxy = max(main_maxy, mx[1])
for vs in plates:   # 浮かないよう箱型ヘッドの後面へ寄せる
    dy = (main_maxy - .012) - min(v.co.y for v in vs)
    for v in vs: v.co.y += dy
bm.to_mesh(o.data); bm.free(); print('fins scaled', n); bpy.ops.wm.save_as_mainfile(filepath=A[1])
