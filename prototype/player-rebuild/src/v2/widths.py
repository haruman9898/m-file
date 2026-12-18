"""パーツ別の幅比(モデルのシルエット/原画マスク)と面積比。python -I widths.py <repo> <full.npz> [out.json]
front/back: 窓 |x| 範囲内の行ごとの画素数を帯域(z)で平均。right/left: y 全域。"""
import sys, json, numpy as np, cv2
B, fn = sys.argv[1:3]; sys.argv = ['x', B, fn]
exec(open(B + '/src/v2/sil_iou.py').read().split("if __name__")[0])
# (名前, z0, z1, |x|0, |x|1)  front/back のみ x 窓を使う
BANDS = [('head', 1.80, 1.98, 0, 0.2), ('shoulder', 1.60, 1.72, 0, 0.7), ('chest', 1.38, 1.58, 0, 0.27), ('waist', 1.16, 1.30, 0, 0.30),
         ('upperarm', 1.42, 1.62, 0.28, 0.7), ('forearm', 1.18, 1.36, 0.30, 0.7), ('hand', 1.02, 1.14, 0.3, 0.7),
         ('thigh', 0.75, 1.05, 0.0, 0.5), ('shin', 0.2, 0.6, 0.0, 0.5)]
def run():
    out = {}
    for v in ('front', 'back', 'right', 'left'):
        c = cal[v]; ppm = c['ppm']; rm = cv2.imread(f'{B}/src/v2/masks/{v}.png', 0) > 0; wm = sil(v); o = {}
        o['area'] = round(float(wm.sum() / rm.sum()), 3)
        for n, z0, z1, x0, x1 in BANDS:
            r0 = int(c['base'] - z1 * ppm); r1 = int(c['base'] - z0 * ppm)
            if v in ('front', 'back'):
                # 片側(x>0 を画像上の右/左のどちらでも)両側合算
                ws = []
                for a, b in ((x0, x1), (-x1, -x0)):
                    ca = int(c['xc'] + a * ppm); cb = int(c['xc'] + b * ppm); ca, cb = min(ca, cb), max(ca, cb)
                    ws.append((rm[r0:r1, ca:cb].sum(), wm[r0:r1, ca:cb].sum()))
                R = sum(w[0] for w in ws); M = sum(w[1] for w in ws)
            else:
                if n in ('upperarm', 'forearm', 'hand', 'shoulder'): continue
                R = rm[r0:r1].sum(); M = wm[r0:r1].sum()
            o[n] = round(float(M / max(R, 1)), 3)
        out[v] = o
    return out
if __name__ == '__main__':
    out = run(); names = ['area'] + [b[0] for b in BANDS]
    print('%-6s' % 'view', *['%9s' % n for n in names])
    for v, o in out.items(): print('%-6s' % v, *['%9s' % o.get(n, '-') for n in names])
    if len(sys.argv) > 2: pass
    import os
    if os.environ.get('OUT'): json.dump(out, open(os.environ['OUT'], 'w'))
