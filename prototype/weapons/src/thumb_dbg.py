import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from holdfit import *
A = sys.argv[sys.argv.index('--') + 1:]
H = Hold(A[0]); x = np.array(json.load(open(A[1]))['x']); c, rep = H.evaluate(x, True)
Rg, pg = H.gun_world(x); P = H.rig.skin('hand_R', H.R, H.pos); vi = H.fv['Right']['Thumb']; Q = P[vi]; d, sd, k = nearest(Q, H.GSw, H.GNw, 0.1)
j = d.argmin(); print('thumb min gap mm', round(d.min()*1000,1))
for i in np.argsort(d)[:1]:
    print('thumb vert gun-local', np.round(Rg.T @ (Q[i]-pg),3), 'nearest gun pt', np.round(Rg.T @ (H.GSw[k[i]]-pg),3), 'part', H.gpart[int(H.GP[k[i]])])
tip = Q[np.argmax(Q @ (Rg @ np.array([0, -1.0, 0])))]; print('thumb tip gun-local', np.round(Rg.T @ (tip-pg),3))
print('palm', np.round(H.pR0 + x[10:13],3), 'curl', rep['curl']['Right'])
