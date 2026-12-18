import bpy, bmesh, sys, numpy as np
A = sys.argv[sys.argv.index('--') + 1:]; bpy.ops.wm.open_mainfile(filepath=A[0]); o = bpy.data.objects[A[1]]
bm = bmesh.new(); bm.from_mesh(o.data); M = o.matrix_world; seen = set(); comps = []
for f in bm.faces:
    if f.index in seen: continue
    st = [f]; seen.add(f.index); fs = []
    while st:
        g = st.pop(); fs.append(g)
        for e in g.edges:
            for h in e.link_faces:
                if h.index not in seen: seen.add(h.index); st.append(h)
    comps.append(fs)
Y = []; B = []
for fs in comps:
    mats = {g.material_index for g in fs}; q = np.array([tuple(M @ v.co) for g in fs for v in g.verts])
    if mats == {5}: Y.append(q)
    elif mats == {6}: B.append(q)
print(A[1], 'YEL comps', len(Y), 'BLK comps', len(B))
for yq in Y[:200]:
    if len(yq) < 8: continue
    c0, c1 = yq.min(0), yq.max(0); cen = (c0 + c1) / 2
    ins = [b for b in B if np.all(b.mean(0) > c0 - 0.003) and np.all(b.mean(0) < c1 + 0.003)]
    if len(ins) >= 2:
        ax = np.argmin(c1 - c0); off = [ (b[:, ax].max() - yq[:, ax].max()) if True else 0 for b in ins]
        print('plate', np.round(cen, 2), 'size mm', np.round((c1 - c0) * 1000, 0), 'bars', len(ins), 'offset(max-axis) mm', np.round(np.array(off[:4]) * 1000, 1), 'thin axis', ax)
