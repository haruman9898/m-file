import sys; sys.path.insert(0,'tools')
import numpy as np, cams, json
best=None
for phi in range(0,24,3):
  for ry in range(940,1060,10):
    cams.CAMS['front']=(365.0,ry,0,phi); cams.CAMS['back']=(1654.5,ry,180,phi)
    sc=[]
    for v in ('front','back'):
        cams.rast(v,'work/fp'); d=cams.load_ids('work/fp'); sc.append(cams.iou(d['m']>=0,v))
    t=sum(sc)
    if best is None or t>best[0]: best=(t,phi,ry,sc)
print(best)
