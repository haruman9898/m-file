"""貫通判定 v3(正式): 銃の全部品の評価済みメッシュを1つに結合し、ボクセルリメッシュ(既定2.5mm)で重なりを解消した閉じた面にしてから、
最寄り面の法線で内外を判定する。探索半径 RAD(既定0.04m)。同じ式を手・前腕・上腕・胴・頭・バックパックと「銃が体に入る」に使う。"""
import bpy, numpy as np
from mathutils.bvhtree import BVHTree
from verify import eval_mesh, FINGS
def union_tree(objs, dg, vox=0.0025):
    V = []; F = []
    for o in objs:
        v, f = eval_mesh(o, dg); k = len(V); V += [tuple(p) for p in v]; F += [tuple(i + k for i in t) for t in f]
    me = bpy.data.meshes.new('_u'); me.from_pydata(V, [], F); me.update(); ob = bpy.data.objects.new('_u', me); bpy.context.scene.collection.objects.link(ob)
    md = ob.modifiers.new('r', 'REMESH'); md.mode = 'VOXEL'; md.voxel_size = vox; md.adaptivity = 0.0
    bpy.context.view_layer.update(); dg2 = bpy.context.evaluated_depsgraph_get(); v, f = eval_mesh(ob, dg2)
    t = BVHTree.FromPolygons(v, f); bpy.data.objects.remove(ob, do_unlink=True); bpy.data.meshes.remove(me)
    return t
def inside(V, t, rad=0.04, thr=0.0005):
    n = 0; dm = 0.0; idx = []
    for i, p in enumerate(V):
        loc, nor, k, dist = t.find_nearest(p, rad)
        if loc is not None and (p - loc).dot(nor) < -thr: n += 1; dm = max(dm, dist); idx.append(i)
    return n, round(dm * 1000, 1), idx
def verify3(gun_objs, rad=0.04, vox=0.0025):
    dg = bpy.context.evaluated_depsgraph_get(); gt = union_tree(gun_objs, dg, vox); out = {'pen': {}, 'fingers': {}, 'rad': rad, 'vox': vox}
    for n in ('hand_R', 'hand_L', 'forearm_R', 'forearm_L', 'upperarm_R', 'upperarm_L', 'torso', 'head', 'backpack'):
        if n in bpy.data.objects:
            V, F = eval_mesh(bpy.data.objects[n], dg); out['pen'][n] = inside(V, gt, rad)[:2]
    bt = union_tree([bpy.data.objects[n] for n in ('torso', 'head', 'upperarm_R', 'upperarm_L') if n in bpy.data.objects], dg, 0.004)
    GV = []
    for o in gun_objs: GV += eval_mesh(o, dg)[0]
    out['gun_in_body'] = inside(GV, bt, rad)[:2]
    for side, ho in (('Right', 'hand_R'), ('Left', 'hand_L')):
        o = bpy.data.objects[ho]; V, F = eval_mesh(o, dg); gn = {vg.index: vg.name for vg in o.vertex_groups}; fv = {g: [] for g in FINGS}
        for v in o.data.vertices:
            tot = {g: 0.0 for g in FINGS}
            for ge in v.groups:
                nm = gn.get(ge.group, '')
                for g in FINGS:
                    if nm.startswith('mixamorig:' + side + 'Hand' + g): tot[g] += ge.weight
            g = max(tot, key=tot.get)
            if tot[g] > 0.5: fv[g].append(v.index)
        for g in FINGS:
            best = None
            for i in fv[g]:
                loc, nor, k, dist = gt.find_nearest(V[i], 0.05)
                if loc is None: continue
                sd = dist if (V[i] - loc).dot(nor) >= 0 else -dist
                if best is None or sd < best: best = sd
            out['fingers'][side[0] + '_' + g] = None if best is None else round(best * 1000, 1)
    return out
