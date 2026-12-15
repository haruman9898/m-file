"""UVが破綻した面(UV面積/3D面積の比が極端)のUVを、頂点を共有する正常面のUVへ寄せ直す。ベイク・テクスチャ差し替えの前処理。
実行: bpyenv/bin/python fix_uv.py -- <in.blend> <out.blend>"""
import bpy, sys, statistics as st
from collections import defaultdict
A = sys.argv[sys.argv.index('--') + 1:]; bpy.ops.wm.open_mainfile(filepath=A[0])
M0 = bpy.data.materials['Material_0']; tot = 0
for o in bpy.data.objects:
    if o.type != 'MESH' or not any(s.material == M0 for s in o.material_slots): continue
    me = o.data; uv = me.uv_layers.active.data; info = {}
    for p in me.polygons:
        if me.materials[p.material_index] != M0: continue
        ps = [uv[l].uv.copy() for l in p.loop_indices]; au = sum(abs((ps[i].x - ps[0].x) * (ps[i + 1].y - ps[0].y) - (ps[i + 1].x - ps[0].x) * (ps[i].y - ps[0].y)) / 2 for i in range(1, len(ps) - 1))
        info[p.index] = (au / max(p.area, 1e-9), au)
    def ext(p):
        ps = [uv[l].uv for l in p.loop_indices]; return max((ps[k] - ps[(k + 1) % len(ps)]).length for k in range(len(ps)))
    bad = {p.index for p in me.polygons if me.materials[p.material_index] == M0 and ext(p) > .06}
    vgood = defaultdict(list)
    for p in me.polygons:
        if p.index not in bad and me.materials[p.material_index] == M0:
            c = sum((uv[l].uv for l in p.loop_indices), uv[p.loop_indices[0]].uv * 0) / len(p.loop_indices)
            for l in p.loop_indices: vgood[me.loops[l].vertex_index].append(c)
    allg = [c for L in vgood.values() for c in L]; fb = allg[len(allg) // 2]
    for i in bad:
        p = me.polygons[i]; tot += 1
        cs = [c for l in p.loop_indices for c in vgood.get(me.loops[l].vertex_index, [])]
        ref = cs[0] if cs else fb
        for l in p.loop_indices: uv[l].uv = ref
print('fixed faces', tot); bpy.ops.wm.save_as_mainfile(filepath=A[1])
