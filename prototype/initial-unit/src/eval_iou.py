"""パーツ別×4視点IoU(ワープ前の輪郭ロフト vs そのパーツ自身のalpha(穴埋め済み))と、組み立て全身×4視点IoU(vs master前景)。出力 work/iou_<mode>.json"""
import sys, json
from geom import *; from raster import *
from preview import load, merged
MODE = sys.argv[1] if len(sys.argv) > 1 else 'r14'
Z = np.load(f'{WORK}/pieces_{MODE}.npz'); META = json.load(open(f'{WORK}/meta_{MODE}.json'))
def S(n):
    if n.endswith('_R') and n.split('_')[0] in ('thigh', 'shin', 'foot'):
        V = Z[n.replace('_R', '_L') + '__S'].copy(); V[:, 0] *= -1; return V, Z[n.replace('_R', '_L') + '__F'][:, ::-1]
    return Z[n + '__S'], Z[n + '__F']
def cat(names):
    Vs = []; Fs = []; o = 0
    for n in names:
        V, F = S(n); Vs.append(V); Fs.append(F + o); o += len(V)
    return np.vstack(Vs), np.vstack(Fs)
def part_iou(views, names, rlo, rhi, arm=False):
    V, F = cat(names); out = []
    for vi in range(4):
        v = views[vi]
        if not arm:
            box = (v.c0 - 10, v.r0 - 10, v.c0 + v.M.shape[1] + 10, v.r0 + v.M.shape[0] + 10)
            s = sil(V, F, vi, box)
        else:   # 腕: 軸ローカル座標 -> 軸列へ
            box = (v.c0 - 10, v.r0 - 10, v.c0 + v.M.shape[1] + 10, v.r0 + v.M.shape[0] + 10)
            col, row = project(V, vi)
            c = np.array([v.axis_c(r) for r in row]); sg = 1 if vi in (0, 3) else -1; coord = V[:, 0] if vi in (0, 2) else V[:, 1]
            col = c + sg * coord / K
            c0, r0, c1, r1 = box; W = c1 - c0; H = r1 - r0; im = Image.new('L', (W * 2, H * 2), 0); d = ImageDraw.Draw(im)
            for f in F: d.polygon([((col[i] - c0) * 2, (row[i] - r0) * 2) for i in f], fill=255)
            s = np.array(im.resize((W, H), Image.BOX)) > 100
        tgt = np.zeros(s.shape, bool); tgt[10:10 + v.M.shape[0], 10:10 + v.M.shape[1]] = v.M
        r_lo = int(rlo - box[1]); r_hi = int(rhi - box[1]); mask = np.zeros(s.shape, bool); mask[max(0, r_lo):max(0, r_hi)] = True
        out.append(round(iou(s & mask, tgt & mask), 3))
    return out
R = {}
exec(open(f'{WORK}/../src/build_parts_rows.py').read()) if False else None
HIP, KNEE, ANK = 672, 990, 1300
TOR_BOT = int(round(GY - 1.24 / K))
R['head'] = part_iou(make_views('head', None), ['head'], 105, 340)
R['torso(胴体, ノズル含む)'] = part_iou(make_views('torso', None), ['torso'], 232, TOR_BOT)
R['legs(骨盤+両脚; 右脚は左脚の反転)'] = part_iou(make_views('legs', None), ['pelvis', 'thigh_L', 'shin_L', 'foot_L', 'thigh_R', 'shin_R', 'foot_R'], 555, 1347)
# 腕: 腕ビューを再構成
AS = META['arm_AS']; R0 = META['arm_R0']; reg = json.load(open(f'{WORK}/reg_fixed.json'))['arm_right']; va = []
for vi in range(4):
    pv = part_views('arm_right')[vi]; v = View('arm_right', vi, AS, reg['views'][vi][2], R0 + AS * pv[2]); a = META['arm_axis'][vi]; v.set_axis(a['rows'], a['cols']); va.append(v)
R['arm_R(上腕+前腕。手はパラメトリックで対象外)'] = part_iou(va, ['upperarm_R', 'forearm_R'], int(META['arm_axis'][0]['rows'][0]), int(META['arm_axis'][0]['rows'][2]), arm=True)
# 全身
P = load(MODE); V, F, C = merged(P); master = np.load(f'{WORK}/master_fg.npy'); whole = []; whole_ref = []
for vi, (a, b) in enumerate(FR['P']):
    box = (a, 90, b, 1350); s = sil(V, F, vi, box); m = master[90:1350, a:b]; whole.append(round(iou(s, m), 3))
R['全身(master前景マスク比)'] = whole
# 納品メッシュ(ワープ後 V)のパーツ別 vs master前景(そのパーツの行帯・列帯に限定。他パーツ/奥の腕の重なりで低く出る参考値)
deliv = {}
GROUPS = {'head': ['head'], 'torso+backpack': ['torso', 'backpack'], 'legs(骨盤+両脚)': ['pelvis', 'thigh_L', 'shin_L', 'foot_L', 'thigh_R', 'shin_R', 'foot_R'], 'arm_R(上腕+前腕+手)': ['upperarm_R', 'forearm_R', 'hand_R'], 'arm_L(上腕+前腕+手)': ['upperarm_L', 'forearm_L', 'hand_L']}
for gname, names in GROUPS.items():
    Vg = np.vstack([P[n][0] for n in names]); o = 0; Fg = []
    for n in names: Fg.append(P[n][1] + o); o += len(P[n][0])
    Fg = np.vstack(Fg); r = []
    for vi, (a, b) in enumerate(FR['P']):
        col, row = project(Vg, vi); c0 = int(max(a, col.min() - 8)); c1 = int(min(b, col.max() + 8)); r0 = int(max(90, row.min() - 2)); r1 = int(min(1350, row.max() + 2))
        box = (c0, r0, c1, r1); s_ = sil(Vg, Fg, vi, box); m_ = master[r0:r1, c0:c1]; r.append(round(iou(s_, m_), 3))
    deliv[gname] = r
R['納品メッシュ(ワープ後)のパーツ別 vs master前景(参考)'] = deliv
json.dump(R, open(f'{WORK}/iou_{MODE}.json', 'w'), ensure_ascii=False, indent=1); print(json.dumps(R, ensure_ascii=False, indent=1))
