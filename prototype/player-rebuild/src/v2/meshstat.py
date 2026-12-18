import bpy, sys, bmesh, numpy as np
A = sys.argv[sys.argv.index('--') + 1:]; bpy.ops.wm.open_mainfile(filepath=A[0]); T = S = 0; asym = []
cnt = {}
for o in bpy.data.objects:
    if o.type != 'MESH': continue
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.triangulate(bm, faces=bm.faces[:]); n = len(bm.faces); s = 0
    for f in bm.faces:
        a = f.calc_area(); l = max(e.calc_length() for e in f.edges)
        if a > 0 and l * l / (2 * a) > 60: s += 1
    cnt[o.name] = (n, s); T += n; S += s; bm.free()
print('TRIS', T, 'SLIVERS', S); print({k: v for k, v in cnt.items()})
