import subprocess, os, json, random, sys, re, shutil
P='/tmp/claude-0/s/581856396414/scratchpad'; B='/home/user/m-file/bpyenv/bin/python'; D='/home/user/m-file/prototype/player'
GUN=P+'/prpack/player-robot-rigging-pack/machine-gun.glb'; STAGE=P+'/pb4/stageB_rigged.blend'; TAG=os.environ.get('TAG','x'); LEN=float(os.environ.get('LEN','1.12')); ELB=float(os.environ.get('ELB','1')); ETH=float(os.environ.get('ETH','.3')); DRP=float(os.environ.get('DRP','.12')); HLC=int(os.environ.get('HLC','60'))
base=dict(STX=-.14,GS=.62,PROT=12,PALMF=.13,PALMN=.09,HEADR=-11,LPX=.6,LPY=.5,LPZ=-.6,GLY=-.2,LGZ=-.02,RGX=-.035,RGZ=-.11,STG=.012,STZ=.06,HEADP=18,RPX=-1,RPY=.2,RPZ=.5,LMODE=1,LFY=.1,LSX=.12,HEADY=0,TW=-35,LEAN=10)
for k in ('PROT','PALMF','PALMN','STG','STZ','HEADP','STX'): pass
base['STG']=.03; base['LMODE']=int(os.environ.get('LM','1')); base['LGZ']=-.02 if base['LMODE']==1 else -.07; base['HEADR']=-10; base['HEADY']=0; base['HEADP']=10
steps=dict(STX=.02,GS=.03,PROT=6,PALMF=.02,PALMN=.02,HEADR=4,LPX=.4,LPY=.3,LPZ=.4,GLY=.02,LGZ=.015,RGX=.015,RGZ=.02,STG=.015,STZ=.03,HEADP=5,RPX=.4,RPY=.3,RPZ=.4,HEADY=4,TW=5,LEAN=3,LFY=.3,LSX=.01)
def run(tag,p):
    d=f'{P}/opt/{tag}'; shutil.rmtree(d,ignore_errors=True); os.makedirs(d)
    env=dict(os.environ); env.update({k:str(v) for k,v in p.items()}); env['JTS']='.7'; env['EXT']=str(round(LEN/p['GS']-1,4)); env.update(HG='1',FG='1',SCOPE='1.8',MAGS='1.8',BARR='1.8',HGL='.5',HGW='.08',HGH='.07')
    subprocess.run([B,D+'/aim_pose2.py','--',STAGE,GUN,d,'0'],env=env,stdout=open(d+'/log','w'),stderr=subprocess.STDOUT)
    r=subprocess.run([B,D+'/gun_overlap.py','--',d+'/stageC_aim.blend'],capture_output=True,text=True).stdout
    m=re.search(r'OVERLAP (.*)',r)
    if not m: return 1e9,{}
    ov=json.loads(m.group(1)); rep=json.load(open(d+'/aim_report.json'))
    s=lambda k: sum(ov.get(k,{}).values()) if isinstance(ov.get(k),dict) else 0
    over=max(rep['Left_reach_over'],rep['Right_reach_over'])
    hl,hr=s('hand_L'),s('hand_R'); sc=300*(max(0,(ov.get('_mind_hand_L') or 9)-.008)+max(0,(ov.get('_mind_hand_R') or 9)-.008))+3*(max(0,5-hl)+max(0,5-hr))+2*(max(0,hl-(HLC if base['LMODE']==0 else 60))+max(0,hr-60))+4*(s('forearm_L')+s('forearm_R'))+4*s('head')+2*s('torso')+2*(s('jt_wrist_L')+s('jt_wrist_R'))+600*max(0,over+.015)+20000*max(0,abs(ov.get('_sight_lateral') or .2)-.035)
    ts=s('torso'); hd=s('head'); sc+=8*max(0,12-p['LEAN'])*0+6*max(0,p['LEAN']-10)-800*(p['GS']-.6)+3*ov.get('hand_R',{}).get('receiver_ammo',0)+3*ov.get('hand_L',{}).get('receiver_ammo',0)+5*max(0,3-hd)+2*max(0,hd-40)+800*max(0,abs(ov.get('_sight_dz') or .2)-.03); sc+=5*max(0,1-ts)+3*max(0,ts-30)+1500*max(0,p['STG']-.03)+60*max(0,8-p['HEADP'])/8+1500*max(0,over+.0)
    sc+=20*max(0,rep['Left_palm_to_gun_surface_m']-.015)*100+20*max(0,rep['Right_palm_to_gun_surface_m']-.015)*100
    import math
    sc+=14*max(0,14-ov.get('hand_R',{}).get('pistolgrip',0))+8*max(0,10-ov.get('hand_L',{}).get('handguard_barrel',0))
    eo=max(math.hypot(rep[g+'_elbow'][0]-rep[g+'_spine_xy'][0],rep[g+'_elbow'][1]-rep[g+'_spine_xy'][1]) for g in ('Left','Right'))
    dr=min(rep[g+'_shoulder_z']-rep[g+'_elbow'][2] for g in ('Left','Right')); sc+=900*max(0,DRP-dr)
    sc+=ELB*400*max(0,eo-ETH)
    return sc,dict(eo=eo,drop=dr,ov=ov,over=over,palm=[rep['Left_palm_to_gun_surface_m'],rep['Right_palm_to_gun_surface_m']])
if os.environ.get('CONT'): base.update(json.load(open(P+'/opt_best_'+TAG+'.json'))['p'])
best_s,best_i=run('base',base); print('BASE',best_s,best_i,flush=True); best=dict(base)
from concurrent.futures import ThreadPoolExecutor
random.seed(int(sys.argv[2]) if len(sys.argv)>2 else 1)
for rnd in range(int(sys.argv[1])):
    cands=[]
    for i in range(4):
        p=dict(best)
        for k in random.sample(list(steps),3): p[k]=round(p[k]+random.choice([-1,1])*steps[k]*random.uniform(.5,1.5),4)
        p['GS']=min(max(p['GS'],.6),.8); p['STG']=max(p['STG'],-.01); p['HEADP']=min(max(p['HEADP'],0),30); p['HEADY']=min(max(p['HEADY'],-6),6); p['TW']=min(max(p['TW'],-55),-15); p['LEAN']=min(max(p['LEAN'],0),12); p['PROT']=min(max(p['PROT'],0),15); p['GLY']=min(max(p['GLY'],-.36),-.22); p['LGZ']=min(max(p['LGZ'],-.14),-.07) if p['LMODE']==1 else min(max(p['LGZ'],-.085),-.055); p['LSX']=min(max(p['LSX'],-.01),.04); p['HEADR']=min(max(p['HEADR'],-14),0); p['PALMF']=min(max(p['PALMF'],.08),.18); p['PALMN']=min(max(p['PALMN'],.03),.1); cands.append(p)
    with ThreadPoolExecutor(4) as ex: res=list(ex.map(lambda a: run(f'r{rnd}_{a[0]}',a[1]),enumerate(cands)))
    for p,(s_,i_) in zip(cands,res):
        if s_<best_s: best_s,best,best_i=s_,p,i_
    print('ROUND',rnd,'best',round(best_s,1),flush=True)
    json.dump(dict(score=best_s,p=best,info=best_i),open(P+'/opt_best_'+TAG+'.json','w'))
print('DONE',best_s,json.dumps(best),json.dumps(best_i)); open(P+'/opt_done_'+TAG,'w').write('1')
