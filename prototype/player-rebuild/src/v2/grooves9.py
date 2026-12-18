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

def fan_collinear(bm):
    """辺の途中にある共線頂点(T字)を持つ面を、その頂点からの扇状三角形に分割(共線の薄い三角形を作らない)"""
    n = 0
    for f in list(bm.faces):
        vs_ = list(f.verts)
        if len(vs_) < 4 and True: continue
        m = len(vs_); best = None; ba = 0
        for i in range(m):
            a, b, c = vs_[i - 1].co, vs_[i].co, vs_[(i + 1) % m].co; u = (a - b).normalized(); w = (c - b).normalized(); ang = u.angle(w, 0)
            if ang > ba: ba = ang; best = i
        if ba < 2.97: continue   # 170度未満は対象外
        mi = f.material_index; sm = f.smooth; tris = [(vs_[best], vs_[(best + k) % m], vs_[(best + k + 1) % m]) for k in range(1, m - 1)]
        bm.faces.remove(f)
        for tr in tris:
            try:
                nf = bm.faces.new(tr); nf.material_index = mi; nf.smooth = sm; n += 1
            except ValueError: pass
    return n

def close_cuts(edges):
    """T字を作らないよう、切る辺の集合を面ごとに閉じる: 四角は対辺ペア単位、三角・多角形は全辺。"""
    E = set(edges); todo = list(E)
    while todo:
        e = todo.pop()
        for f in e.link_faces:
            if len(f.verts) == 4:
                es = list(f.edges); 
                # 対辺: ループ順で i と i+2
                le = [l.edge for l in f.loops]; i = le.index(e); add = [le[(i + 2) % 4]]
            else: add = list(f.edges)
            for a in add:
                if a not in E: E.add(a); todo.append(a)
    return E
tot0 = tot1 = 0
for o in list(bpy.data.objects):
    if o.type != 'MESH' or o.name.startswith('hand_') or o.name.endswith('_R'): continue
    me = o.data; bm = bmesh.new(); bm.from_mesh(me); M = o.matrix_world.copy(); bm.transform(M)
    n0 = len(bm.faces); tot0 += n0
    for rnd in range(int(os.environ.get("RND","2"))):
        bm.faces.ensure_lookup_table(); fs = [f for f in bm.faces if f.material_index in (0, 1)]
        if not fs: break
        C = np.array([tuple(f.calc_center_median()) for f in fs]); N = np.array([tuple(f.normal) for f in fs])
        near = np.zeros(len(fs), bool)
        for v in VIEWS:
            dist, vis = lookup(v, C, N); near |= vis & (dist < float(os.environ.get("NEAR","9")))
        edges = set()
        for f, nr in zip(fs, near):
            if nr and f.calc_area() > 4.0e-5 and len(f.verts) <= 4:
                for e in f.edges:
                    if e.calc_length() > float(os.environ.get("EMIN","0.008")): edges.add(e)
        if not edges: break
        edges = close_cuts(edges); print('  round', rnd, 'cut edges', len(edges), flush=True)
        if len(edges) > 12000: break
        bmesh.ops.subdivide_edges(bm, edges=list(edges), cuts=1, use_grid_fill=True)
    bm.verts.ensure_lookup_table(); bm.normal_update()
    vs = [v for v in bm.verts if any(f.material_index in (0, 1) for f in v.link_faces)]
    P = np.array([tuple(v.co) for v in vs]); N = np.array([tuple(v.normal) for v in vs]); depth = np.zeros(len(vs), np.float32)
    for v in VIEWS:
        dist, vis = lookup(v, P, N); d = np.where(vis, float(os.environ.get("GD", "0.005")) * np.clip((float(os.environ.get("GW", "3.6")) - dist) / 1.0, 0, 1), 0); depth = np.maximum(depth, d)
    flat = np.array([min(float(np.dot(np.array(f.normal), nn)) for f in v.link_faces if f.material_index in (0, 1)) > 0.97 for v, nn in zip(vs, N)])
    depth = np.where(flat, depth, 0)
    # 傾斜制限: 沈みは隣との差が辺長*0.6以下(薄いベベルとの間に細長い面を作らない)。平坦でない頂点は深さ0の固定点
    pos = {v.index: k for k, v in enumerate(vs)}; full = np.zeros(len(bm.verts), np.float32); isf = np.zeros(len(bm.verts), bool)
    for k, v in enumerate(vs): full[v.index] = depth[k]; isf[v.index] = flat[k]
    full[~isf] = 0
    EA = np.array([(e.verts[0].index, e.verts[1].index, e.calc_length()) for e in bm.edges]); ea = EA[:, 0].astype(int); eb = EA[:, 1].astype(int); el = EA[:, 2]
    for _ in range(8):
        for a_, b_ in ((ea, eb), (eb, ea)):
            lim = full[b_] + 0.6 * el; np.minimum.at(full, a_, lim.astype(np.float32))
    depth = np.array([full[v.index] for v in vs])
    for vv, dd, nn in zip(vs, depth, N):
        if dd > 0: vv.co = vv.co - Vector(nn) * dd
    bm.transform(M.inverted()); bm.normal_update(); bm.to_mesh(me); bm.free(); me.update(); tot1 += len(me.polygons)
    print(o.name, n0, '->', len(me.polygons), 'groove verts', int((depth > 0).sum()), flush=True)
# 左右ミラー: R側は L側の溝入りメッシュをワールドで x 反転して作り直す
for o in list(bpy.data.objects):
    if o.type == 'MESH' and o.name.endswith('_L') and not o.name.startswith('hand_'):
        R = bpy.data.objects[o.name[:-2] + '_R']; bm = bmesh.new(); bm.from_mesh(o.data); bm.transform(o.matrix_world)
        for v in bm.verts: v.co.x = -v.co.x
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:]); bm.transform(R.matrix_world.inverted()); bm.normal_update(); bm.to_mesh(R.data); bm.free(); R.data.update()
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(A[1]))
bpy.ops.export_scene.gltf(filepath=os.path.abspath(A[1]).replace('.blend', '.glb'), export_format='GLB', export_apply=True, export_animations=False, export_yup=True)
print('TOTAL faces', tot0, '->', tot1)
