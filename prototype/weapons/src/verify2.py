"""貫通判定 v2: 銃の部品ごとに最寄り面の法線で内外を判定し、どれか1部品の内側なら貫通(和集合)。統合BVHは重なる部品の内部面で内外が狂うため使わない。
半径 RAD(m)以内の面だけを見る。"""
import bpy, numpy as np
from mathutils.bvhtree import BVHTree
from verify import eval_mesh, FINGS
def part_trees(gun_objs, dg):
    T = {}
    for o in gun_objs:
        V, F = eval_mesh(o, dg); T[o.name] = BVHTree.FromPolygons(V, F)
    return T
from mathutils import Vector
def parity_in(p, t):
    votes = 0
    for d in (Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))):
        n = 0; o = p + d * 1e-5
        for _ in range(60):
            loc, nor, i, dist = t.ray_cast(o, d)
            if loc is None: break
            n += 1; o = loc + d * 1e-5
        votes += n % 2
    return votes >= 2
def inside_union(V, T, rad=0.04, thr=0.0005, confirm=True):
    """法線判定でどれかの部品の内側 かつ(confirm)その部品でレイ交差回数の奇偶(3軸多数決)も内側、のとき貫通。"""
    n = 0; dm = 0.0; part = {}
    for p in V:
        hit = None
        for nm, t in T.items():
            loc, nor, idx, dist = t.find_nearest(p, rad)
            if loc is not None and (p - loc).dot(nor) < -thr and (hit is None or dist > hit[0]) and (not confirm or parity_in(p, t)): hit = (dist, nm)
        if hit: n += 1; dm = max(dm, hit[0]); part[hit[1]] = part.get(hit[1], 0) + 1
    return n, round(dm * 1000, 1), part
def verify2(gun_objs, rad=0.04):
    dg = bpy.context.evaluated_depsgraph_get(); T = part_trees(gun_objs, dg); out = {'pen': {}, 'rad': rad}
    for n in ('hand_R', 'hand_L', 'forearm_R', 'forearm_L', 'upperarm_R', 'upperarm_L', 'torso', 'head', 'backpack'):
        if n not in bpy.data.objects: continue
        V, F = eval_mesh(bpy.data.objects[n], dg); out['pen'][n] = inside_union(V, T, rad)
    # 銃が体に入る: 体の部品ごとのBVHに対し銃頂点
    BT = part_trees([bpy.data.objects[n] for n in ('torso', 'head', 'upperarm_R', 'upperarm_L') if n in bpy.data.objects], dg)
    GV = []
    for o in gun_objs: GV += eval_mesh(o, dg)[0]
    out['gun_in_body'] = inside_union(GV, BT, rad)[:2]
    return out
