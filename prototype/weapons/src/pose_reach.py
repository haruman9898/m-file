"""R14 の腕長で届くか: 銃配置(胴ローカルの銃尻位置+銃のyaw/pitch)・胴yaw/lean を探索し、両手首の届き(2リンクの到達距離)を評価。numpy のみ。"""
import numpy as np, json, math, sys
def Rz(a): c,s=math.cos(a),math.sin(a); return np.array(((c,-s,0),(s,c,0),(0,0,1.)))
def Rx(a): c,s=math.cos(a),math.sin(a); return np.array(((1,0,0),(0,c,-s),(0,s,c)))
S0={'R':np.array((-0.29,0.09,1.69)),'L':np.array((0.29,0.09,1.69))}
E0={'R':np.array((-0.40,0.11,1.39)),'L':np.array((0.40,0.11,1.39))}
W0={'R':np.array((-0.50,0.04,1.15)),'L':np.array((0.50,0.04,1.15))}
L1=np.linalg.norm(E0['R']-S0['R']); L2=np.linalg.norm(W0['R']-E0['R']); print('L1,L2',L1,L2)
TP=np.array((0,0,1.28))
PA=json.load(open('/home/user/m-file/prototype/weapons/output/palm_axes_assault.json'))
BUTT=np.array((0,0.2213,0.078))
def hand_frame(side):
    d=PA[side]; return np.array(d['palm']),np.array([d['X'],d['Y'],d['Z']]).T   # columns X,Y,Z in gun frame
def evalp(x,ret=False):
    bx,by,bz,gyaw,gpit,tyaw,tlean=x
    Rt=Rz(tyaw)@Rx(tlean)
    bw=TP+Rt@(np.array((bx,by,bz))-TP)  # 胴ローカル -> world
    Rg=Rt@Rz(gyaw)@Rx(gpit)             # 銃は胴に対する相対角
    out={}; cost=0
    for side,key in (('R','R'),('L','L')):
        sh=TP+Rt@(S0[key]-TP)
        palm,Fh=hand_frame('Right' if side=='R' else 'Left')
        P=bw+Rg@(palm-BUTT); Fw=Rg@Fh
        W=P-0.05*Fw[:,1]-0.02*Fw[:,2]
        d=np.linalg.norm(W-sh); out[side]=(d,W,P)
        cost+=max(0,d-(L1+L2)*0.97)**2*1e3
    return (cost,out) if ret else cost
if __name__=='__main__':
    import os; GW=float(os.environ.get('GW','0.01')); TY=float(os.environ.get('TY','1.2')); rng=np.random.default_rng(1); lo=np.array((-0.40,-0.30,1.55,-0.9,-0.4,-TY,-0.3)); hi=np.array((-0.10,-0.18,1.78,0.9,0.4,TY,0.3))
    best=None
    for rs in range(40):
        x=rng.uniform(lo,hi); c=evalp(x)+abs(x[5]+x[3])*GW; s=0.1
        for it in range(3000):
            y=np.clip(x+rng.normal(0,s,7)*(hi-lo)*0.2,lo,hi); cy=evalp(y)+abs(y[5]+y[3])*GW
            if cy<c: x,c=y,cy
        if best is None or c<best[0]: best=(c,x)
    c,x=best; cost,o=evalp(x,True); print('cost',c,'x',np.round(x,3),'yaw deg',math.degrees(x[5]),'lean',math.degrees(x[6]),'gun yaw',math.degrees(x[3]),'gun pitch',math.degrees(x[4]))
    for k,v in o.items(): print(k,'dist',round(v[0],3),'max',round(L1+L2,3))
