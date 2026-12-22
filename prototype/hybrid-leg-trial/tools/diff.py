import sys; sys.path.insert(0,'tools')
import cams, numpy as np
from PIL import Image
out=sys.argv[1]; tiles=[]
for v,box in (('front',(175,550,655,1435)),('right',(895,550,1200,1435)),('back',(1450,550,1920,1435)),('left',(2180,550,2490,1435))):
    cams.rast(v,'work/dbg_'+v); d=cams.load_ids('work/dbg_'+v); sil=d['m']>=0; ref=cams.MASK
    im=np.full(sil.shape+(3,),255,np.uint8); im[sil&ref]=(190,190,190); im[ref&~sil]=(230,60,60); im[sil&~ref]=(60,90,230)
    tiles.append(Image.fromarray(im).crop(box))
W=sum(t.width for t in tiles); sh=Image.new('RGB',(W,885),(255,255,255)); x=0
for t in tiles: sh.paste(t,(x,0)); x+=t.width
sh.save(out)
