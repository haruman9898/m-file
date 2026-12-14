"""銃の配置探索（粗い箱判定。最終判定は gun_check.py の BVH）。胴ひねり(TW)・鎖骨突出(PROT)込み。銃口は前方(-Y)±15°以内に限定。
使い方: python3 gun_search.py  → 候補上位を表示"""
import numpy as np, math, itertools
L = .50; piv = np.array([0, 0, 1.21]); cl = lambda s: np.array([s * .09, 0, 1.0 + 2 * .315 - 0]); 
def Rx(a): c, s = math.cos(a), math.sin(a); return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
def Rz(a): c, s = math.cos(a), math.sin(a); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
arm = lambda s: np.array([s * .3, .02, 1.57]); clav = lambda s: np.array([s * .09, 0, 1.63])
GR = np.array([0, .231, -.087])
gl = np.array([[x, y, z] for x in (-.11, 0, .11) for y in np.linspace(-.5, .5, 11) for z in (-.15, 0, .12)])
best = []
for lean in (0, 8):
  for tw in (-20, -30, -40):
    Rl = Rz(math.radians(tw)) @ Rx(math.radians(lean)); Ri = Rl.T
    for prot in (30, 35):
      S = {}
      for s in (1, -1):
        cp = piv + Rl @ (clav(s) - piv); Rc = Rz(math.radians(-prot * s)); S[s] = cp + Rc @ (piv + Rl @ (arm(s) - piv) - cp)
      for gly in (-.159, -.05, .06):
        GL = np.array([0, gly, -.075])
        for gs in (.7, .75):
          for yaw in (-15, 0, 15):
            for pitch in (-6, 0, 6):
              Rg = Rz(math.radians(yaw)) @ Rx(math.radians(pitch))
              for gx in np.arange(-.3, .31, .05):
                for gy in np.arange(-1.0, -.2, .05):
                  for gz in np.arange(1.3, 1.6, .05):
                    G = np.array([gx, gy, gz]); wR = G + Rg @ (GR * gs) + [0, .04, .11]; wL = G + Rg @ (GL * gs) + [0, .12, -.02]
                    oR = np.linalg.norm(wR - S[-1]) - L; oL = np.linalg.norm(wL - S[1]) - L
                    if not (-.2 < oR < -.015 and -.2 < oL < -.015): continue
                    q = (Ri @ ((G + (Rg @ (gl * gs).T).T) - piv).T).T + piv
                    ins = (((np.abs(q[:, 0]) < .36) & (q[:, 1] > -.33) & (q[:, 1] < .25) & (q[:, 2] > 1.15) & (q[:, 2] < 1.78)) | ((np.abs(q[:, 0]) < .36) & (q[:, 1] > -.27) & (q[:, 1] < .27) & (q[:, 2] > .8) & (q[:, 2] <= 1.15))).mean()
                    if ins > .03: continue
                    best.append((round(-gs + .004 * lean + .003 * abs(tw) + .002 * prot + .003 * abs(yaw), 3), lean, tw, prot, gly, gs, yaw, pitch, round(gx, 2), round(gy, 2), round(gz, 2), round(oR, 3), round(oL, 3)))
best.sort(); print(len(best))
for b in best[:12]: print(b)
