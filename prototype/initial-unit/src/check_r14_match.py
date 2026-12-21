"""出力GLBを再インポートし、R14 GLBと同名ノードの原点・握りEmptyのワールド行列を比較。bpyenv/bin/python check_r14_match.py -- <dir>"""
import bpy, sys, json
D = sys.argv[sys.argv.index('--') + 1]; R14 = '/home/user/m-file/prototype/player-rebuild/output/player_robot.glb'
def load(p):
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=p); bpy.context.view_layer.update()
    return {o.name: (o.matrix_world.copy(), o.type, o.parent.name if o.parent else None) for o in bpy.data.objects}
ref = load(R14); out = {}
res = load(f'{D}/unit_assembled.glb'); rows = {}
for n, (M, t, par) in sorted(res.items()):
    r = ref.get(n)
    if r is None: rows[n] = dict(note='R14に無いノード', origin=[round(x, 4) for x in M.translation], parent=par); continue
    d = (M.translation - r[0].translation).length * 1000; rot = max(abs(M.to_3x3()[i][j] - r[0].to_3x3()[i][j]) for i in range(3) for j in range(3)) if t == 'EMPTY' else None
    rows[n] = dict(origin_delta_mm=round(d, 2), parent=par, parent_R14=r[2], rot_maxdiff=None if rot is None else round(rot, 4))
out['assembled_vs_R14'] = rows; out['R14_only'] = sorted(set(ref) - set(res))
# 各パーツ単体GLBのルート原点
parts = {}
for f in ('head', 'torso', 'arm_R', 'arm_L', 'legs'):
    m = load(f'{D}/{f}.glb'); roots = [n for n, v in m.items() if v[2] is None]
    parts[f] = {n: dict(origin=[round(x, 4) for x in m[n][0].translation], parent=m[n][2]) for n in sorted(m)}
out['parts'] = parts
json.dump(out, open(f'{D}/r14_match.json', 'w'), indent=1, ensure_ascii=False)
bad = {n: v for n, v in rows.items() if v.get('origin_delta_mm', 0) > 1.0}
print('nodes', len(res), 'R14_only', out['R14_only'], 'over1mm', bad)
