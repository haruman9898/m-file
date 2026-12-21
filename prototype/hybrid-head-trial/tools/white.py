import numpy as np
from PIL import Image
im=np.array(Image.open('../cpp-head-trial/input/head_4view.png').convert('RGB')).astype(np.float32)
m=np.array(Image.open('work/mask_all.png'))>0
mx=im.max(2); mn=im.min(2)
w=(mn>150)&((mx-mn)<30)&m
# remove thin bg halo inside mask? bg is ~140 so >150 excludes
Image.fromarray((w*255).astype(np.uint8)).save('work/mask_white.png')
for name,(a,b) in dict(front=(127,603),right=(694,1331),back=(1423,1886),left=(1976,2615)).items():
    ww=w[:,a:b+1]; rows=np.where(ww.sum(1)>3)[0]; cols=np.where(ww.sum(0)>3)[0]
    print(name,'white rows',rows.min(),rows.max(),'cols',cols.min()+a,cols.max()+a)
