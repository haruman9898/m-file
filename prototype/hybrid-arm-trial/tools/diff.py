import sys; sys.path.insert(0,'tools')
import cams, numpy as np
from PIL import Image
out=sys.argv[1]; tiles=[]
for v,box in (('front',(230,250,540,1440)),('right',(840,250,1260,1440)),('back',(1520,250,1830,1440)),('left',(2110,250,2500,1440))):
    cams.rast(v,'work/dbg_'+v); d=cams.load_ids('work/dbg_'+v); sil=d['m']>=0; ref=cams.MASK
    im=np.full(sil.shape+(3,),255,np.uint8); im[sil&ref]=(190,190,190); im[ref&~sil]=(230,60,60); im[sil&~ref]=(60,90,230)
    t=Image.fromarray(im).crop(box); t.thumbnail((400,800)); tiles.append(t)
W=sum(t.width for t in tiles); sh=Image.new('RGB',(W,800),(255,255,255)); x=0
for t in tiles: sh.paste(t,(x,0)); x+=t.width
sh.save(out)
