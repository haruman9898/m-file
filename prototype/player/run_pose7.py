"""gun_pose_opt7.py の最良パラメータ(opt7_best_<TAG>.json)で構えを出力する。bpyenv/bin/python run_pose7.py <best.json> <outdir>"""
import json, os, subprocess, sys
P = '/tmp/claude-0/s/581856396414/scratchpad'; B = '/home/user/m-file/bpyenv/bin/python'; D = '/home/user/m-file/prototype/player'
p = json.load(open(sys.argv[1]))['p']; d = sys.argv[2]; os.makedirs(d, exist_ok=True)
FIX = dict(JTS='.7', HG='1', FG='1', DELUNDER='1', SCOPE='1.8', MAGS='1.8', BARR='1.8', HGL='.5', HGW='.08', HGH='.07', KEEPMAT='1', FINGS='1', FING='2', DIST='1', FAMAX='100', TRX='.005', TRY='.18', TRZ='-.09')
env = dict(os.environ); env.update({k: str(v) for k, v in p.items() if not k[0] in 'GL' or k in ('GS', 'GLY', 'LGZ', 'LPX', 'LPY', 'LPZ', 'LMODE', 'LFY', 'LSX', 'LEAN')}); env.update(FIX)
env['GAR'] = f"{p['G1']},{p['G2']},{p['G3']}"; env['GA'] = f"{p['L1']},{p['L2']},{p['L3']}"; env['EXT'] = str(round(1.12 / p['GS'] - 1, 4))
subprocess.run([B, D + '/aim_pose2.py', '--', P + '/mat/pb4h.blend', P + '/mat/machine-gun-mat.glb', d, '0'], env=env, check=True, stdout=subprocess.DEVNULL)
open(d + '/gates.txt', 'w').write(subprocess.run([B, D + '/gun_overlap.py', '--', d + '/stageC_aim.blend'], capture_output=True, text=True).stdout.split('OVERLAP ')[-1])
json.dump(env | {}, open(d + '/env_used.json', 'w'), default=str) if False else None
print(json.load(open(d + '/aim_report.json')).get('dist'))
