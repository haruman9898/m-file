import numpy as np, math, itertools
L=.50
piv=np.array([0,0,1.21]); sh=lambda s:np.array([s*.3,.02,1.57])
def Rx(a): c,s=math.cos(a),math.sin(a); return np.array([[1,0,0],[0,c,-s],[0,s,c]])
def Rz(a): c,s=math.cos(a),math.sin(a); return np.array([[c,-s,0],[s,c,0],[0,0,1]])
GR=np.array([0,.231,-.087])
gl=np.array([[x,y,z] for x in (-.11,0,.11) for y in np.linspace(-.5,.5,11) for z in (-.15,0,.12)])  # gun volume samples (local, scale1)
best=[]
for lean in (0,8):
 for tw in (0,20,35):
  Rl=Rz(math.radians(tw))@Rx(math.radians(lean)); Ri=Rl.T
  S={s:piv+Rl@(sh(s)-piv) for s in(1,-1)}
  for gly in (-.159,-.05,.06):
   GL=np.array([0,gly,-.075])
   for gs in (.7,.8,.9,1.0):
    for yaw in (40,50,60,70):
     for pitch in (-20,-10,0,10):
      Rg=Rz(math.radians(yaw))@Rx(math.radians(pitch))
      for gx in np.arange(-.4,.41,.06):
       for gy in np.arange(-.9,-.1,.06):
        for gz in np.arange(1.2,1.62,.06):
          G=np.array([gx,gy,gz])
          wR=G+Rg@(GR*gs)+[0,.04,.11]; wL=G+Rg@(GL*gs)+[0,.12,-.02]
          oR=np.linalg.norm(wR-S[-1])-L; oL=np.linalg.norm(wL-S[1])-L
          if not(-.2<oR<-.015 and -.2<oL<-.015): continue
          P=G+(Rg@(gl*gs).T).T
          q=(Ri@(P-piv).T).T+piv   # torso-local
          inside=(((np.abs(q[:,0])<.34)&(q[:,1]>-.31)&(q[:,1]<.25)&(q[:,2]>1.15)&(q[:,2]<1.78))|((np.abs(q[:,0])<.36)&(q[:,1]>-.27)&(q[:,1]<.27)&(q[:,2]>.8)&(q[:,2]<=1.15))).mean()
          if inside>0.015: continue
          # 手首が胴の外
          best.append((round(gs-.004*lean-.002*abs(yaw)-.002*tw+.0*0,3),lean,tw,gly,gs,yaw,pitch,round(gx,2),round(gy,2),round(gz,2),round(oR,3),round(oL,3),round(inside,3)))
best.sort(key=lambda b:(-b[4]+.003*abs(b[5]-45)+.003*abs(b[6])+.004*b[1]+.002*b[2]))
for b in best[:15]: print(b)
