import sys, os, json, time, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from holdfit import *
A = sys.argv[sys.argv.index('--') + 1:]; TAG = A[0]; SEC = float(A[1]); SEED = int(A[2]); INIT = A[3] if len(A) > 3 else None
H = Hold(TAG)
def init_x():
    x = np.zeros(26); x[0] = -0.15; x[1] = 0.01; x[2] = -0.06; x[5] = math.radians(-36); x[6] = 0.1; x[7] = 0.1; x[9] = 0.1
    return x
x0 = np.array(json.load(open(INIT))['x']) if INIT else init_x()
t = time.time(); c, rep = H.evaluate(x0, True); print('first eval', round(time.time() - t, 2), 's cost', round(c, 1)); print(json.dumps({k: v for k, v in rep.items() if k not in ('hit',)}, default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o))[:1500])
if SEC > 0:
    best, bc = climb(H, x0, SEC, SEED, log=True)
    c, rep = H.evaluate(best, True); print('FINAL', round(c, 1)); print(json.dumps(rep, default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o)))
    json.dump({'x': best.tolist(), 'cost': c, 'names': NAMES}, open(f'{W}/output/hold_{TAG}_s{SEED}.json', 'w'))
