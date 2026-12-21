"""Coordinate-descent fit of the torso parameters (work/params.txt) to the 4-view silhouette IoU (step 2 of the quality plan).
Left/right shoulder + back-shell params are separate, so the model can follow the asymmetry of the reference."""
import sys, subprocess, time, os
sys.path.insert(0,'tools')
import cams
NAMES=[]  # (name, step)
for sd in 'RL':
    for k,st in (('pcx',.012),('pcy',.012),('pcz',.012),('prx',.010),('pry',.010),('prz',.010),('bcx',.012),('bcy',.012),('bcz',.015),('brx',.012),('bry',.012),('brz',.012)): NAMES.append((k+sd,st))
for pre in ('dhw','dzf','dzb'):
    for i in range(4): NAMES.append((pre+str(i),.012))
DEF={'pcxR':.365,'pcyR':.685,'pczR':-.01,'prxR':.128,'pryR':.170,'przR':.150,'bcxR':.185,'bcyR':.800,'bczR':-.235,'brxR':.150,'bryR':.120,'brzR':.105}
for k,v in list(DEF.items()): DEF[k[:-1]+'L']=v
def load():
    P=dict(DEF)
    for k,_ in NAMES: P.setdefault(k,0.0)
    if os.path.exists('work/params.txt'):
        for l in open('work/params.txt'):
            a=l.split()
            if len(a)==2: P[a[0]]=float(a[1])
    return P
def save(P): open('work/params.txt','w').write(''.join(f'{k} {v:.4f}\n' for k,v in P.items()))
def score(P):
    save(P); subprocess.run(['./torsogen','output/untextured.glb'],check=True,stdout=subprocess.DEVNULL)
    r=cams.eval_all('work/af'); return sum(r.values())/4, r
if __name__=='__main__':
    sweeps=int(sys.argv[1]) if len(sys.argv)>1 else 2
    P=load(); best,r=score(P); print('start',round(best,4),{k:round(v,3) for k,v in r.items()},flush=True); t0=time.time()
    for sw in range(sweeps):
        scale=1.0 if sw==0 else 0.5
        for k,st in NAMES:
            for d in (+1,-1):
                Q=dict(P); Q[k]=P[k]+d*st*scale; s,_=score(Q)
                if s>best+1e-4: best=s; P=Q; print(f'  {k} -> {P[k]:.3f}  mean {best:.4f}',flush=True); break
        print('sweep',sw,round(best,4),'t=%ds'%(time.time()-t0),flush=True)
    score(P); save(P); print('final',round(best,4),cams.eval_all('work/af'))
