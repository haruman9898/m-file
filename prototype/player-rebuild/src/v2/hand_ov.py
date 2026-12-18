import sys, numpy as np, cv2
sys.argv = ['x', sys.argv[1], '/tmp/hand_test.npz']; exec(open(sys.argv[1] + '/src/v2/sil_iou.py').read().split("if __name__")[0])
tiles = []
for v, box in [('front', (700, 1020, 1120, 1330)), ('back', (20, 1020, 440, 1330))]:
    rm = cv2.imread(f'{B}/src/v2/masks/{v}.png', 0) > 0; wm = sil(v, ['hand', 'forearm'])
    im = np.zeros(rm.shape + (3,), np.uint8); im[rm, 2] = 255; im[wm, 1] = 255; im[rm & wm] = (0, 255, 255)
    x0, y0, x1, y1 = box; tiles.append(cv2.resize(im[y0:y1, x0:x1], None, fx=1.5, fy=1.5, interpolation=cv2.INTER_NEAREST))
cv2.imwrite('/tmp/claude-0/s/581856396414/scratchpad/hov.png', np.hstack(tiles)[..., ::-1])
