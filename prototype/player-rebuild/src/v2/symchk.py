import sys, numpy as np
from scipy.spatial import cKDTree
D = np.load(sys.argv[1]); w = 0
for n in sorted(D.files):
    if '__' in n or not n.endswith('_L'): continue
    L = D[n]; R = D[n[:-2] + '_R']; m = L.copy(); m[:, 0] *= -1
    a = cKDTree(R).query(m)[0]; b = cKDTree(m).query(R)[0]
    print(n, len(L), len(R), 'maxdiff mm L->R %.4f R->L %.4f' % (a.max() * 1000, b.max() * 1000)); w = max(w, a.max(), b.max())
print('MAX mm', w * 1000)
