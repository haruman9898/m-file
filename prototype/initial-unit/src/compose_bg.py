import sys, glob, os
from PIL import Image
RD = sys.argv[1]
for p in glob.glob(f'{RD}/*full_*.png') + glob.glob(f'{RD}/*part_*.png') + glob.glob(f'{RD}/*close_*.png'):
    if p.endswith('_white.png') or p.endswith('_dark.png'): continue
    im = Image.open(p).convert('RGBA')
    for n, c in (('white', (255, 255, 255)), ('dark', (22, 25, 32))):
        if 'part_' in p and n == 'dark': continue
        bg = Image.new('RGBA', im.size, c + (255,)); bg.alpha_composite(im); bg.convert('RGB').save(p[:-4] + f'_{n}.png')
