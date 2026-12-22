# 全身の描画：全身図と同じ縮尺の4面（横並び＋重ね合わせ）と、斜め・拡大。
import sys, json, subprocess, os
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__)) + '/..'; os.chdir(HERE)
OUT = sys.argv[1] if len(sys.argv) > 1 else 'renders/eval'; os.makedirs(OUT, exist_ok=True)
fr = json.load(open('placement.json'))['frame']; k = fr['height_world']/fr['height_px']
W, H, Y0 = 620, 1300, 80   # 参照図の縦 80..1380 px を切り出す
cy = (fr['sole_y'] - (Y0 + H/2))*k; h = H*k
# 名前, yaw, 参照図でのこの視点の画面中心 x
VIEWS = [('front', 0, fr['x0']), ('right', -90, fr['z0']), ('back', 180, 1615), ('left', 90, 2247)]
jobs = []
for v, yaw, cx in VIEWS:
    jobs.append(dict(glb='hybrid-body-trial/output/body.glb', out=os.path.abspath(f'{OUT}/body_{v}.png'), yaw=yaw, w=W, hh=H, h=h, center=f'0,{cy},0', bg='white'))
for v, yaw in (('q_front34', -34), ('q_back34', 214)):
    jobs.append(dict(glb='hybrid-body-trial/output/body.glb', out=os.path.abspath(f'{OUT}/body_{v}.png'), yaw=yaw, pitch=10, w=700, hh=1300, h=2.0, center='0,0.9,0', bg='gray'))
for v, yaw, pit, c, hh in (('neck', -30, 5, '0,1.55,0', 0.55), ('shoulder', -40, 15, '-0.28,1.38,0', 0.6), ('waist', -30, 5, '0,1.0,0', 0.65),
                           ('neck_back', 205, 15, '0,1.55,0', 0.6), ('waist_back', 210, 5, '0,1.0,0', 0.65)):
    jobs.append(dict(glb='hybrid-body-trial/output/body.glb', out=os.path.abspath(f'{OUT}/close_{v}.png'), yaw=yaw, pitch=pit, w=600, hh=600, h=hh, center=c, bg='gray'))
json.dump(jobs, open('work/jobs.json', 'w'))
subprocess.run(['node', 'tools/three/shoot.mjs', 'work/jobs.json', f'{OUT}/three_result.json'], check=True)
ref = Image.open('input/body_4view.jpg').convert('RGB')
side = Image.new('RGB', (W*8, H), 'white'); over = Image.new('RGB', (W*4, H), 'white'); d = ImageDraw.Draw(side)
for i, (v, yaw, cx) in enumerate(VIEWS):
    r = ref.crop((cx - W//2, Y0, cx + W//2, Y0 + H)); m = Image.open(f'{OUT}/body_{v}.png').convert('RGB')
    side.paste(r, (i*2*W, 0)); side.paste(m, ((i*2+1)*W, 0)); over.paste(Image.blend(r, m, 0.5), (i*W, 0))
    d.text((i*2*W+6, 6), f'ref {v}', fill=(255, 0, 0)); d.text(((i*2+1)*W+6, 6), 'model', fill=(255, 0, 0))
side.save(f'{OUT}/compare.png'); over.save(f'{OUT}/overlay.png')
q = Image.new('RGB', (1400, 1300)); [q.paste(Image.open(f'{OUT}/body_{v}.png'), (i*700, 0)) for i, v in enumerate(('q_front34', 'q_back34'))]; q.save(f'{OUT}/quarter.png')
c = Image.new('RGB', (1800, 1200), (154, 151, 148))
for i, v in enumerate(('neck', 'shoulder', 'waist', 'neck_back', 'waist_back')):
    c.paste(Image.open(f'{OUT}/close_{v}.png'), ((i % 3)*600, (i//3)*600))
c.save(f'{OUT}/closeups.png')
