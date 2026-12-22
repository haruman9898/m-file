"""画像を横に並べる: python sheet.py out.png a.png b.png ..."""
import sys
from PIL import Image
ims=[Image.open(p).convert('RGB') for p in sys.argv[2:]]
s=Image.new('RGB',(sum(i.width for i in ims),max(i.height for i in ims)));x=0
for i in ims: s.paste(i,(x,0));x+=i.width
s.save(sys.argv[1])
