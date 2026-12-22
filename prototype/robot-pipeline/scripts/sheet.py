"""画像を横に並べる: python sheet.py out.png a.png b.png ..."""
import sys
from PIL import Image
ims=[Image.open(p).convert('RGB') for p in sys.argv[2:]]
rows=[ims[i:i+6] for i in range(0,len(ims),6)]   # 6枚で折り返す
s=Image.new('RGB',(max(sum(i.width for i in r) for r in rows),sum(max(i.height for i in r) for r in rows)));y=0
for r in rows:
    x=0
    for i in r: s.paste(i,(x,y));x+=i.width
    y+=max(i.height for i in r)
s.save(sys.argv[1])
