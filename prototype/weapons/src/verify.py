"""シーン上の評価済みメッシュで 貫通数・最大深さ・指の接触 を測る(Blender BVH)。"""
import bpy, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
FINGS = ('Index', 'Middle', 'Ring', 'Pinky', 'Thumb')
def eval_mesh(o, dg):
    e = o.evaluated_get(dg); me = e.to_mesh(); M = e.matrix_world; V = [M @ v.co for v in me.vertices]; me.calc_loop_triangles(); F = [tuple(t.vertices) for t in me.loop_triangles]; e.to_mesh_clear(); return V, F
def bvh(objs, dg):
    V = []; F = []
    for o in objs:
        v, f = eval_mesh(o, dg); off = len(V); V += v; F += [tuple(i + off for i in t) for t in f]
    return BVHTree.FromPolygons(V, F), V
def inside_stats(V, tree, thr=0.0005):
    n = 0; dm = 0.0
    for p in V:
        loc, nor, idx, dist = tree.find_nearest(p, 0.04)
        if loc is not None and (p - loc).dot(nor) < -thr: n += 1; dm = max(dm, dist)
    return n, round(dm * 1000, 1)
def verify(gun_objs, extra_names=()):
    dg = bpy.context.evaluated_depsgraph_get(); gt, gv = bvh(gun_objs, dg); out = {'pen': {}, 'fingers': {}}
    for n in ('hand_R', 'hand_L', 'forearm_R', 'forearm_L', 'upperarm_R', 'upperarm_L', 'torso', 'head', 'backpack'):
        if n not in bpy.data.objects: continue
        V, F = eval_mesh(bpy.data.objects[n], dg); out['pen'][n] = inside_stats(V, gt)
    bodies = [bpy.data.objects[n] for n in ('torso', 'head', 'upperarm_R', 'upperarm_L') if n in bpy.data.objects]
    bt, bv = bvh(bodies, dg); out['gun_in_body'] = inside_stats(gv, bt)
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
            best = 9.0
            for i in fv[g]:
                loc, nor, idx, dist = gt.find_nearest(V[i], 0.05)
                if loc is None: continue
                sd = dist if (V[i] - loc).dot(nor) >= 0 else -dist; best = min(best, sd)
            out['fingers'][side[0] + '_' + g] = round(best * 1000, 1) if best < 9 else None
    return out
