import sys, os, json, cProfile, pstats
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from holdfit import *
H = Hold('assault'); x = np.array(json.load(open('output/hold_assault_final.json'))['x']); H.evaluate(x)
print('NGS', len(H.GS))
t = time.time()
for _ in range(5): H.evaluate(x)
print('PERIT', (time.time() - t) / 5)
cProfile.run('H.evaluate(x)', '/tmp/p.out'); pstats.Stats('/tmp/p.out').sort_stats('cumtime').print_stats(8)
