"""upperarm の小さな島（背面側の肩板など）を torso に移す。stageA2.blend → stageA3.blend
実行: bpyenv/bin/python fix_islands.py -- <in.blend> <out.blend>"""
import bpy, bmesh, sys
A = sys.argv[sys.argv.index('--') + 1:]; bpy.ops.wm.open_mainfile(filepath=A[0])
torso = bpy.data.objects['torso']; moved = {}
for sg in 'LR':
    o = bpy.data.objects['upperarm_' + sg]; bm = bmesh.new(); bm.from_mesh(o.data); bm.faces.ensure_lookup_table()
    seen = set(); isl = []
    for f in bm.faces:
        if f.index in seen: continue
        st = [f]; seen.add(f.index); comp = []
        while st:
            x = st.pop(); comp.append(x)
            for e in x.edges:
                for g in e.link_faces:
                    if g.index not in seen: seen.add(g.index); st.append(g)
        isl.append(comp)
    isl.sort(key=len, reverse=True); small = [f for c in isl[1:] for f in c]; moved[sg] = len(small)
    if not small: continue
    # 小さな島だけを複製して torso に結合
    bm2 = bmesh.new(); bm2.from_mesh(o.data); bm2.faces.ensure_lookup_table()
    keep = set(f.index for f in small)
    bmesh.ops.delete(bm2, geom=[f for f in bm2.faces if f.index not in keep], context='FACES')
    bmesh.ops.delete(bm2, geom=[v for v in bm2.verts if not v.link_faces], context='VERTS')
    me2 = bpy.data.meshes.new('tmp'); bm2.to_mesh(me2); bm2.free()
    for m in o.data.materials: me2.materials.append(m)
    o2 = bpy.data.objects.new('tmp', me2); bpy.context.scene.collection.objects.link(o2)
    bmesh.ops.delete(bm, geom=small, context='FACES'); bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS'); bm.to_mesh(o.data); bm.free()
    bpy.ops.object.select_all(action='DESELECT'); o2.select_set(True); torso.select_set(True); bpy.context.view_layer.objects.active = torso; bpy.ops.object.join()
print('MOVED', moved)
bpy.ops.wm.save_as_mainfile(filepath=A[1])
