"""5本指の手＋引き金用の構え最適化(確率的山登り)。評価=実測の指〜銃距離、引き金への指先誤差、到達(reach_over)、重なりゲート。
使い方: bpyenv/bin/python gun_pose_opt7.py <rounds> <seed>   環境変数 TAG, CONT"""
import subprocess, os, json, random, sys, re, shutil, math
P = '/tmp/claude-0/s/581856396414/scratchpad'; B = '/home/user/m-file/bpyenv/bin/python'; D = '/home/user/m-file/prototype/player'
GUN = P + '/mat/machine-gun-mat.glb'; STAGE = P + '/mat/pb4h.blend'; TAG = os.environ.get('TAG', 'h'); LEN = 1.12
base = dict(STX=-.1116, GS=.6437, PROT=10.0762, PALMF=.0919, PALMN=.065, PALMNR=.04, HEADR=-14, LPX=-2.308, LPY=.138, LPZ=-.777, GLY=-.22, LGZ=-.14, RGX=-.0387, RGZ=-.1271, STG=.0223, STZ=.0436,
            HEADP=30, RPX=.6962, RPY=1.2727, RPZ=-4.6929, LMODE=1, LFY=-.0396, LSX=.04, HEADY=4.0952, TW=-36.1357, LEAN=5.6388, RNY=.8, RNZ=0, RFY=.3, G1=60, G2=60, G3=40, L1=70, L2=75, L3=45)
steps = dict(STX=.02, GS=.02, PROT=5, PALMF=.02, PALMN=.01, PALMNR=.015, HEADR=4, LPX=.4, LPY=.3, LPZ=.4, GLY=.02, LGZ=.015, RGX=.02, RGZ=.02, STG=.01, STZ=.02, HEADP=5, RPX=.4, RPY=.3, RPZ=.4, HEADY=3, TW=5, LEAN=2, LFY=.2, LSX=.01,
             RNY=.25, RNZ=.25, RFY=.15, G1=12, G2=12, G3=12, L1=12, L2=12, L3=12)
FIX = dict(JTS='.7', HG='1', FG='1', DELUNDER='1', SCOPE='1.8', MAGS='1.8', BARR='1.8', HGL='.5', HGW='.08', HGH='.07', KEEPMAT='1', FINGS='1', FING='2', DIST='1', FAMAX='100', TRX='.005', TRY='.18', TRZ='-.09')
def run(tag, p):
    d = f'{P}/opt7/{tag}'; shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    env = dict(os.environ); env.update({k: str(v) for k, v in p.items() if not k[0] in 'GL' or k in ('GS', 'GLY', 'LGZ', 'LPX', 'LPY', 'LPZ', 'LMODE', 'LFY', 'LSX', 'LEAN')}); env.update(FIX)
    env['GAR'] = f"{p['G1']},{p['G2']},{p['G3']}"; env['GA'] = f"{p['L1']},{p['L2']},{p['L3']}"; env['EXT'] = str(round(LEN / p['GS'] - 1, 4))
    subprocess.run([B, D + '/aim_pose2.py', '--', STAGE, GUN, d, '0'], env=env, stdout=open(d + '/log', 'w'), stderr=subprocess.STDOUT)
    r = subprocess.run([B, D + '/gun_overlap.py', '--', d + '/stageC_aim.blend'], capture_output=True, text=True).stdout
    m = re.search(r'OVERLAP (.*)', r)
    try: ov = json.loads(m.group(1)); rep = json.load(open(d + '/aim_report.json'))
    except Exception: return 1e9, {}
    for f in os.listdir(d):
        if f.endswith('.glb'): os.remove(d + '/' + f)
    s = lambda k: sum(ov.get(k, {}).values()) if isinstance(ov.get(k), dict) else 0
    dist = rep.get('dist', {}); sc = 0
    for g in ('Middle', 'Ring', 'Pinky'): sc += 250 * max(0, dist.get('R' + g, 1) - .005) + 120 * max(0, dist.get('L' + g, 1) - .006)
    sc += 250 * max(0, dist.get('LIndex', 1) - .006)
    a1 = rep.get('trigger_finger', [0, 0])[1]; sc += 500 * max(0, rep.get('trigger_tip_err_m', 1) - .006) + 6 * max(0, a1 - 95)
    over = rep['Right_reach_over'], rep['Left_reach_over']; sc += 700 * sum(max(0, o - .008) for o in over)
    sc += 5 * (s('forearm_L') + s('forearm_R')) + 5 * s('head') + 4 * s('upperarm_L') + 4 * s('upperarm_R')
    ts = s('torso'); sc += 2 * max(0, ts - 45) + 2 * max(0, 10 - ts)
    hl, hr = s('hand_L'), s('hand_R'); sc += 3 * max(0, hl - 60) + 3 * max(0, hr - 60) + 6 * max(0, 3 - s('hand_L'))
    sc += 5 * ov.get('hand_R', {}).get('receiver_ammo', 0) + 3 * ov.get('hand_L', {}).get('receiver_ammo', 0)
    sc += 800 * max(0, abs(ov.get('_sight_dz') or .2) - .02) + 300 * max(0, abs(ov.get('_sight_lateral') or .2) - .045)
    eo = max(math.hypot(rep[g + '_elbow'][0] - rep[g + '_spine_xy'][0], rep[g + '_elbow'][1] - rep[g + '_spine_xy'][1]) for g in ('Left', 'Right'))
    dr = min(rep[g + '_shoulder_z'] - rep[g + '_elbow'][2] for g in ('Left', 'Right')); sc += 900 * max(0, -.02 - dr) + 400 * max(0, eo - .3)
    sc += 6 * max(0, p['LEAN'] - 10) - 400 * (p['GS'] - .6)
    return sc, dict(dist=dist, a1=a1, err=rep.get('trigger_tip_err_m'), over=over, ov={k: v for k, v in ov.items() if v})
if os.environ.get('CONT'): base.update(json.load(open(P + '/opt7_best_' + TAG + '.json'))['p'])
best_s, best_i = run('base', base); print('BASE', round(best_s, 1), best_i, flush=True); best = dict(base)
from concurrent.futures import ThreadPoolExecutor
random.seed(int(sys.argv[2]) if len(sys.argv) > 2 else 1)
for rnd in range(int(sys.argv[1])):
    cands = []
    for i in range(4):
        p = dict(best)
        for k in random.sample(list(steps), random.choice([2, 3, 4])): p[k] = round(p[k] + random.choice([-1, 1]) * steps[k] * random.uniform(.5, 1.5), 4)
        p['GS'] = min(max(p['GS'], .6), .8); p['STG'] = max(p['STG'], -.01); p['HEADP'] = min(max(p['HEADP'], 0), 30); p['HEADY'] = min(max(p['HEADY'], -6), 6); p['TW'] = min(max(p['TW'], -55), -15); p['LEAN'] = min(max(p['LEAN'], 0), 12); p['PROT'] = min(max(p['PROT'], 0), 15)
        for k in ('G1', 'G2', 'G3', 'L1', 'L2', 'L3'): p[k] = min(max(p[k], 0), 100)
        p['PALMNR'] = min(max(p['PALMNR'], 0), .12); p['PALMN'] = min(max(p['PALMN'], .03), .12); p['RNY'] = min(max(p['RNY'], 0), 2); p['RNZ'] = min(max(p['RNZ'], -1), 1)
        cands.append(p)
    with ThreadPoolExecutor(4) as ex: res = list(ex.map(lambda a: run(f'r{rnd}_{a[0]}', a[1]), enumerate(cands)))
    for p, (s_, i_) in zip(cands, res):
        if s_ < best_s: best_s, best, best_i = s_, p, i_
    print('ROUND', rnd, 'best', round(best_s, 1), flush=True)
    json.dump(dict(score=best_s, p=best, info=best_i), open(P + '/opt7_best_' + TAG + '.json', 'w'))
print('DONE', best_s, json.dumps(best), json.dumps(best_i)); open(P + '/opt7_done_' + TAG, 'w').write('1')
