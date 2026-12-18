"""孤立した小さな細片(<=12頂点の浮いた板)を削除する。blender -- in.blend out.blend repo
浮いている = 他の成分の頂点が 5mm 以内に無い。ボルト・縁に接する部品は残る。"""
import bpy, bmesh, sys, os, numpy as np
from mathutils import kdtree
A = sys.argv[sys.argv.index('--') + 1:]
_g = np.load(os.path.join(A[2], 'src/v2/hullgrid.npz')); _keep = _g['keep'] & np.roll(_g['keep'][::-1], 1, axis=0); _o = _g['o']; _st = float(_g['step'])
def outside_frac(q):
    ii = np.clip(np.round((q - _o) / _st).astype(int), 0, np.array(_keep.shape) - 1); return float((~_keep[ii[:, 0], ii[:, 1], ii[:, 2]]).mean())
bpy.ops.wm.open_mainfile(filepath=A[0])
MAXV = 12; TOL = 0.005; objs = [o for o in bpy.data.objects if o.type == 'MESH' and not o.name.startswith('hand_')]
allobjs = [o for o in bpy.data.objects if o.type == 'MESH']
info = {}; gid = 0; owner = []
for o in allobjs:
    bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table(); M = o.matrix_world
    # 位置一致の頂点は同一視して連結成分を作る
    par = list(range(len(bm.verts)))
    def find(a):
        while par[a] != a: par[a] = par[par[a]]; a = par[a]
        return a
    for f in bm.faces:
        vs = [v.index for v in f.verts]
        for v in vs[1:]: par[find(v)] = find(vs[0])
    seen = {}
    for v in bm.verts:
        k = tuple(np.round(np.array(M @ v.co) / 1e-5).astype(int)); r = find(v.index)
        if k in seen: par[find(r)] = find(seen[k])
        else: seen[k] = v.index
    comp = [find(v.index) for v in bm.verts]
    info[o.name] = (bm, comp, M)
kd_n = sum(len(info[o.name][0].verts) for o in allobjs); kd = kdtree.KDTree(kd_n); idx = 0; ids = []
for o in allobjs:
    bm, comp, M = info[o.name]
    for v, c in zip(bm.verts, comp): kd.insert(M @ v.co, idx); ids.append((o.name, c)); idx += 1
kd.balance(); removed = {}
for o in objs:
    bm, comp, M = info[o.name]; groups = {}
    for v, c in zip(bm.verts, comp): groups.setdefault(c, []).append(v)
    dele = []
    for c, vs in groups.items():
        nv = len(vs); q = np.array([tuple(M @ v.co) for v in vs]); d = (q.max(0) - q.min(0)).max(); kill = False
        if nv <= MAXV and ((o.name.startswith('upperarm') and 0.02 <= d <= 0.07) or (o.name.startswith('foot') and 0.013 <= d <= 0.06)):
            att = False
            for v in vs:
                for co, i, dist in kd.find_range(M @ v.co, TOL):
                    if ids[i] != (o.name, c): att = True; break
                if att: break
            kill = not att
        if o.name.startswith('foot') and nv <= 16 and q[:, 1].mean() < -0.205 and d >= 0.07 and q[:, 2].mean() < 0.06: kill = True
        if kill:
            dele += vs
            if os.environ.get("VERB"): print("DEL", o.name, nv, np.round(q.mean(0), 3).tolist(), np.round((q.max(0) - q.min(0)) * 1000, 1).tolist())
    if dele:
        bmesh.ops.delete(bm, geom=dele, context='VERTS'); removed[o.name] = len(dele)
    bm.to_mesh(o.data); o.data.update(); bm.free()
for o in allobjs:
    if o.name not in [x.name for x in objs]: info[o.name][0].free()
print('REMOVED', removed)
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(A[1]))
bpy.ops.export_scene.gltf(filepath=os.path.abspath(A[1]).replace('.blend', '.glb'), export_format='GLB', export_apply=True, export_animations=False, export_yup=True)
