import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from holdfit import *
A = sys.argv[sys.argv.index('--') + 1:]
H = Hold(A[0]); x = np.array(json.load(open(A[1]))['x']); c, rep = H.evaluate(x, True)
for s in ('Right','Left'):
    i = H.info_cur[s]; print(s, 'shoulder', np.round(i['shoulder'],3), 'palm', np.round(i['cg'],3), 'wristT', np.round(i['Wt'],3), 'dist wrist', round(float(np.linalg.norm(i['Wt']-i['shoulder'])),3), 'over', round(i['over'],3))
print('butt', rep['butt'], 'gun pg', H.pg_cur)
names = None
rig = H.rig; R, pos = H.R, H.pos
P_ = rig.skin(os.environ.get('HAND','hand_R'), R, pos); d, sd, k = nearest(P_, H.GSw, H.GNw, 0.08); ins = (sd < -0.0004) & (d < 0.08)
import collections
cnt = collections.Counter(); mx = {}
for i in np.where(ins)[0]:
    p = int(H.GP[k[i]]); cnt[p] += 1; mx[p] = max(mx.get(p, 0), d[i])
print('handR pen by part idx', dict(cnt), {p: round(float(v)*1000,1) for p, v in mx.items()}, 'trig', H.trig_part)
print('curl', rep['curl'], 'gaps', rep['gaps'])
print(H.gpart)
Rg, pg = H.gun_world(H.x)
for i in np.where(ins)[0]:
    q = H.GSw[k[i]]; ql = Rg.T @ (q - pg); pl = Rg.T @ (P_[i] - pg)
    print(H.gpart[int(H.GP[k[i]])], 'gunpt', np.round(ql,3), 'handv', np.round(pl,3), round(float(d[i])*1000,1))
