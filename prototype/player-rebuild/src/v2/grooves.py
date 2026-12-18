"""原画の線の位置(src/v2/lines)を該当パーツ表面へ投影し、実際の溝にする。
手順: (1) 線に近い装甲面を局所的に細分割(最大5mm) (2) 可視(ハル深度で判定)かつカメラに向く頂点のうち、線から1.3px以内を法線の逆向きへ最大2.5mm沈める。
bpyenv/bin/python grooves.py -- in.blend out.blend repo_dir"""
import bpy, bmesh, sys, os, json, numpy as np
from mathutils import Vector
A = sys.argv[sys.argv.index('--') + 1:]; B = A[2]
bpy.ops.wm.open_mainfile(filepath=A[0])
cal = json.load(open(f'{B}/src/v2/hull_cal.json')); VIEWS = ['front', 'right', 'back', 'left']
DIST = {v: np.load(f'{B}/src/v2/lines/{v}_dist.npy').astype(np.float32) for v in VIEWS}; DEPTH = {v: np.load(f'{B}/src/v2/lines/{v}_depth.npy').astype(np.float32) for v in VIEWS}
CAM = {'front': np.array([0, -1, 0.]), 'back': np.array([0, 1, 0.]), 'right': np.array([-1, 0, 0.]), 'left': np.array([1, 0, 0.])}   # カメラ位置方向
def proj(v, P):
    c = cal[v]; X, Y, Z = P[:, 0], P[:, 1], P[:, 2]
    col = {'front': c['xc'] + X * c['ppm'], 'back': c['xc'] - X * c['ppm'], 'right': c['xc'] - Y * c['ppm'], 'left': c['xc'] + Y * c['ppm']}[v]
    row = c['base'] - Z * c['ppm']
    d = {'front': Y, 'back': -Y, 'right': X, 'left': -X}[v]
    return np.round(col).astype(int), np.round(row).astype(int), d
def lookup(v, P, N):
    ci, ri, d = proj(v, P); H, W = DIST[v].shape; ok = (ci >= 0) & (ci < W) & (ri >= 0) & (ri < H)
    dist = np.full(len(P), 99.0, np.float32); vis = np.zeros(len(P), bool)
    dist[ok] = DIST[v][ri[ok], ci[ok]]; dep = np.full(len(P), 9.0, np.float32); dep[ok] = DEPTH[v][ri[ok], ci[ok]]
    face = (N @ CAM[v]) > 0.35; vis = ok & face & (np.abs(d - dep) < 0.035)
    return dist, vis
tot0 = tot1 = 0
for o in list(bpy.data.objects):
    if o.type != 'MESH' or o.name.startswith('hand_'): continue
    me = o.data; bm = bmesh.new(); bm.from_mesh(me); M = o.matrix_world.copy(); bm.transform(M)
    n0 = len(bm.faces); tot0 += n0
    for rnd in range(4):
        bm.faces.ensure_lookup_table(); fs = [f for f in bm.faces if f.material_index in (0, 1)]
        if not fs: break
        C = np.array([tuple(f.calc_center_median()) for f in fs]); N = np.array([tuple(f.normal) for f in fs])
        near = np.zeros(len(fs), bool)
        for v in VIEWS:
            dist, vis = lookup(v, C, N); near |= vis & (dist < 14 * (1 + 0 * rnd))
        edges = set()
        for f, nr in zip(fs, near):
            if nr and f.calc_area() > 2.0e-5:
                for e in f.edges:
                    if e.calc_length() > 0.0055: edges.add(e)
        if not edges: break
        bmesh.ops.subdivide_edges(bm, edges=list(edges), cuts=1, use_grid_fill=True)
    bm.verts.ensure_lookup_table(); bm.normal_update()
    vs = [v for v in bm.verts if any(f.material_index in (0, 1) for f in v.link_faces)]
    P = np.array([tuple(v.co) for v in vs]); N = np.array([tuple(v.normal) for v in vs]); depth = np.zeros(len(vs), np.float32)
    for v in VIEWS:
        dist, vis = lookup(v, P, N); d = np.where(vis, float(os.environ.get("GD", "0.005")) * np.clip(1 - dist / 3.2, 0, 1), 0); depth = np.maximum(depth, d)
    for vv, dd, nn in zip(vs, depth, N):
        if dd > 0: vv.co = vv.co - Vector(nn) * dd
    bm.transform(M.inverted()); bm.normal_update(); bm.to_mesh(me); bm.free(); me.update(); tot1 += len(me.polygons)
    print(o.name, n0, '->', len(me.polygons), 'groove verts', int((depth > 0).sum()), flush=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(A[1]))
bpy.ops.export_scene.gltf(filepath=os.path.abspath(A[1]).replace('.blend', '.glb'), export_format='GLB', export_apply=True, export_animations=False, export_yup=True)
print('TOTAL faces', tot0, '->', tot1)
