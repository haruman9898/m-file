import sys
from PIL import Image
ref=Image.open('input/head_4view.png').convert('RGB'); ref=ref.resize((2576,round(ref.height*2576/ref.width)),Image.LANCZOS)
ANCH={'front':355,'right':1190,'back':1595,'left':1985}; OFF={'front':400,'right':600,'back':400,'left':200}
TW,TH=800,830
def crop(v):
    x0=ANCH[v]-OFF[v]; t=Image.new('RGB',(TW,TH),(154,151,148)); t.paste(ref.crop((x0,300,x0+TW,300+TH)),(0,0)); return t
prefix=sys.argv[1]; out=sys.argv[2]
rows=[[crop(v) for v in ANCH]]
for bg in ('white','gray'):
    rows.append([Image.open(f'{prefix}_{bg}_{v}.png') for v in ANCH])
sc=0.5; w,h=int(TW*sc),int(TH*sc)
sheet=Image.new('RGB',(w*4,h*3),(255,255,255))
for r,row in enumerate(rows):
    for c,t in enumerate(row): sheet.paste(t.resize((w,h),Image.LANCZOS),(c*w,r*h))
sheet.save(out)
