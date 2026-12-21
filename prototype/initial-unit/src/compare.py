"""master と モデルの比較画像(上=原画, 下=モデル, 同縮尺, 基準線: 足裏/頭頂/1.0m)。python3 compare.py <renders dir> <out png>"""
import sys, json
from PIL import Image, ImageDraw
sys.path.insert(0, '/home/user/m-file/prototype/initial-unit/src')
from common import *
RD, OUT = sys.argv[1], sys.argv[2]; BGC = (22, 25, 32, 255) if len(sys.argv) > 3 and sys.argv[3] == 'dark' else (255, 255, 255, 255); FR = json.load(open(f'{WORK}/frame.json')); P = FR['P']; GY = FR['GY']; K = FR['K']
mim = Image.open(f'{REF}/master_fullbody.jpg').convert('RGB'); tops = []; bots = []
for vi, (a, b) in enumerate(P):
    t = mim.crop((a, 90, b, 1350)); r = Image.open(f'{RD}/cmp_{vi}.png').convert('RGBA'); bg = Image.new('RGBA', r.size, BGC); bg.alpha_composite(r)
    tops.append(t); bots.append(bg.convert('RGB'))
W = sum(t.size[0] for t in tops); H = tops[0].size[1]; out = Image.new('RGB', (W, H * 2 + 6), (255, 255, 255)); x = 0
for t, bm in zip(tops, bots):
    out.paste(t, (x, 0)); out.paste(bm, (x, H + 6)); x += t.size[0]
d = ImageDraw.Draw(out)
for z, col in ((0.0, (0, 150, 0)), (1.0, (0, 0, 220)), (2.0, (0, 150, 0))):
    y = GY - z / K - 90
    for off in (0, H + 6): d.line([(0, y + off), (W, y + off)], fill=col, width=1)
out.save(OUT)
